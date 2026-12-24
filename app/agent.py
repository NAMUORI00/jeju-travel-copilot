"""대화 한 번의 흐름: 말 읽기 → 자료 찾기 → 일정 계산 → 검산 → 답 쓰기."""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass, field, replace
from datetime import date

from . import answers, changes, facts as fact, guard, hints, narrate, roles, rules, understand
from .config import EMBED_MODEL, LLM_MODEL, MAX_SESSIONS, RETRY_WITHIN, SESSION_HOURS
from .llm import LLMError, Ollama
from .models import AVOIDS, FOODS, INTERESTS, ChatIn, Conditions
from .revise import Revision, fresh, revise
from .search import LABELS, Search
from .sky import mood, report
from .store import REGIONS, Store
from .trip import BUFFER, Outcome, make_plan, meal_options, misfit, place_value, spoiled, why_not
from .understand import Parsed
from .verify import check
from .wording import josa, left_out, pick, region_text

PREFERRED = ["qwen3.5:4b", "qwen3:4b-instruct", "qwen3:4b", "qwen3:8b", "gemma4:e2b", "gemma4:e4b"]
EMBEDDERS = ("embed", "bge", "e5", "minilm")
TRY_KIND = 8  # 어떤 종류를 한 곳 더 가겠다고 할 때 실제로 짜 보는 후보의 수
Event = tuple[str, dict]


@dataclass
class Session:
    cond: Conditions
    plan: dict | None = None
    was: dict | None = None  # 바로 앞에 보이던 일정. '뭐가 바뀌었어?'에 답할 때 견준다
    history: list[tuple[Conditions, dict]] = field(default_factory=list)  # 되돌리기용. 앞서 보인 일정과 그때의 조건
    shown: set[str] = field(default_factory=set)  # '다른 코스'에서 피할 곳
    topic: list[str] = field(default_factory=list)  # 바로 앞에서 이야기한 장소
    gone: list[str] = field(default_factory=list)  # 바로 앞 차례에 일정에서 빠진 곳
    rel: dict[str, float] = field(default_factory=dict)  # 마지막 검색의 점수. 추천할 말을 고를 때 다시 쓴다
    ready: bool = False  # 바로 앞 차례에 모델이 있었는가
    wish: str = ""  # 여행을 부탁한 말. '비가 그쳤어'처럼 고치는 말 대신 이것으로 자료를 찾는다
    touched: float = field(default_factory=time.time)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    turn: asyncio.Task | None = None  # 지금 하고 있는 차례

    async def halt(self) -> None:
        """하던 차례가 남아 있으면 그만둔다. 멈춤을 눌렀거나 창을 다시 열었을 때, 듣는 이가 없는 답을 기다리지 않게 한다."""
        if self.turn and not self.turn.done():
            self.turn.cancel()
            await asyncio.wait({self.turn})


def remade(plan: dict) -> bool:
    """앞 일정에서 남은 방문이 하나도 없는가. 그러면 바뀐 것을 하나하나 대지 않고 새 일정으로 소개한다."""
    d = plan["diff"]
    return bool(d) and not d["same"] and not d["moved"] and len(d["added"]) > 2


def ms(since: float) -> int:
    return round((time.perf_counter() - since) * 1000)


class Agent:
    def __init__(self, store: Store, llm: Ollama) -> None:
        self.store, self.llm = store, llm
        self.search = Search(store, llm)
        self.sessions: dict[str, Session] = {}
        self.samples: dict[tuple[str, date], dict | None] = {}  # 첫 화면의 견본. 언어와 날짜마다 한 번만 짠다

    # 상태 ----------------------------------------------------------------
    def session(self, sid: str, today: date, now: int = 760, lang: str = "ko") -> Session:
        if sid not in self.sessions:
            self._tidy()
            self.sessions[sid] = Session(fresh(today, now, lang))
        s = self.sessions[sid]
        s.touched = time.time()
        return s

    def _tidy(self) -> None:
        """오래 말이 없던 대화를 지우고, 그래도 많으면 가장 오래된 것부터 지운다."""
        old = time.time() - SESSION_HOURS * 3600
        for k in [k for k, s in self.sessions.items() if s.touched < old]:
            del self.sessions[k]
        while len(self.sessions) >= MAX_SESSIONS:
            del self.sessions[min(self.sessions, key=lambda k: self.sessions[k].touched)]

    async def runtime(self, wanted: str | None = None, again: bool = False) -> dict:
        """지금 쓸 수 있는 모델. Ollama가 꺼져 있으면 규칙과 정해 둔 문장으로만 답한다."""
        try:
            models = await self.llm.models(again)
        except LLMError:
            return {"ready": False, "why": "offline", "model": None, "embed": None, "models": []}
        chat = [m for m in models if not any(k in m["name"].lower() for k in EMBEDDERS)]
        names = [m["name"] for m in chat]
        pick = next((n for n in [wanted, LLM_MODEL, *PREFERRED] if n and n in names), names[0] if names else None)
        embed = next((m["name"] for m in models if m["name"].removesuffix(":latest") == EMBED_MODEL.removesuffix(":latest")), None)
        return {"ready": bool(pick), "why": None if pick else "no_model", "model": pick, "embed": embed, "models": chat}

    async def sample(self, lang: str, today: date) -> dict | None:
        """첫째 예시로 짠 일정. 눌렀을 때와 똑같이 짜고, 답은 쓰지 않는다."""
        key = (lang, today)
        if key not in self.samples:
            async with aclosing(self.handle(Session(fresh(today, 760, lang)), ChatIn(session="first-screen", message=self.store.examples[lang][0][1], lang=lang))) as events:
                async for name, data in events:
                    if name == "plan":
                        self.samples[key] = data["plan"]
                        break
        return self.samples.get(key)

    # 흐름 ----------------------------------------------------------------
    async def handle(self, sess: Session, inp: ChatIn) -> AsyncIterator[Event]:
        """한 차례의 사건을 흘려보낸다.

        도중에 잘못되거나 일정이 나오기 전에 멈추면 앞 상태로 되돌려, 조건과 일정이 어긋난 채 남지 않게 한다.
        """
        async with sess.lock:
            sess.touched = time.time()
            before = {k: getattr(sess, k) for k in ("cond", "plan", "was", "history", "topic", "gone", "rel", "wish")} | {"shown": set(sess.shown)}
            settled = False
            try:
                async with aclosing(self._handle(sess, inp)) as steps:
                    async for event in steps:
                        settled = settled or event[0] == "plan"
                        yield event
            except BaseException as e:  # 멈춤 단추나 끊긴 연결도 여기로 온다
                if not settled or isinstance(e, Exception):
                    for k, v in before.items():
                        setattr(sess, k, v)
                raise

    async def _handle(self, sess: Session, inp: ChatIn) -> AsyncIterator[Event]:
        t0 = time.perf_counter()
        store, old_cond, old_plan = self.store, sess.cond, sess.plan

        # 1. 말 읽기
        t = time.perf_counter()
        yield "step", {"name": "read", "state": "start"}
        rt = await self.runtime()
        p, model, how = await self._read(sess, inp, rt["model"])
        lang, sess.ready = p.lang, model is not None
        yield "step", {"name": "read", "state": "done", "ms": ms(t), "with": how, "ready": sess.ready, "intent": p.intent, "fixes": p.fixes, "raw": p.raw}

        if p.undo and (old_plan or sess.history or not inp.message):
            for ev in self._undo(sess, lang):
                yield ev
            yield "done", self._done(sess, t0, lang, "edit")
            return
        beyond = answers.beyond(inp.message, lang)
        if beyond and not (p.edits or p.extend or p.fields):  # 예약처럼 할 수 없는 일만 부탁했다
            p.intent = "chat"
        plain = not (p.fields or p.edits or p.extend)
        if old_plan and (p.again and plain or p.intent == "ask" and not p.about and re.search(rules.WHY_THESE, inp.message, re.I)):
            async for ev in self._explain(sess, lang, model):
                yield ev
            yield "done", self._done(sess, t0, lang, "ask")
            return
        if p.intent in ("ask", "chat"):
            async for ev in self._answer(sess, inp, p, rt, model, lang):
                yield ev
            yield "done", self._done(sess, t0, lang, p.intent)
            return

        # 2. 조건 고치기
        if p.more and old_plan:
            await self._one_more(sess, p)
        rev = revise(store, old_cond, old_plan, [x for _, x in sess.history], p)
        if rev.same:
            for ev in self._stay(sess, p, rev, lang):
                yield ev
            yield "done", self._done(sess, t0, lang, p.intent)
            return
        if old_plan:
            sess.history = [*sess.history[-19:], (old_cond, old_plan)]
        cond = sess.cond = rev.cond
        yield "conditions", {**self.view(cond), "source": p.source}

        # 3. 자료 찾기
        t = time.perf_counter()
        yield "step", {"name": "search", "state": "start"}
        if rev.renew or p.focus or not old_plan or not sess.wish:
            sess.wish = self._wished(p, inp.message)
        elif p.fields.keys() & {"interests", "regions"} and inp.message:
            sess.wish = f"{sess.wish} {self._wished(p, inp.message)}"[-400:]
        query = " ".join([sess.wish, *self._query_words(cond)]).strip()
        ranked, how = await self.search.rank(query, rt["embed"] if model else None)
        rel = {r["id"]: r["score"] for r in ranked}
        if p.other:
            sess.shown |= {s["id"] for s in old_plan["stops"]} if old_plan else set()
            rel |= {pid: -1.2 for pid in sess.shown}
        elif rev.renew:
            sess.shown.clear()
        inside = [r for r in ranked if not cond.regions or store.region_of(r["id"]) in cond.regions]
        yield "step", {"name": "search", "state": "done", "ms": ms(t), "how": how, "query": query, "total": len(inside), "top": inside[:8]}

        # 4. 일정 계산
        t = time.perf_counter()
        yield "step", {"name": "plan", "state": "start"}
        out, kept = self._plan(rev, rel, old_plan)
        plan, cond = out.plan, rev.cond
        if plan and plan["no_order"]:
            cond = cond.model_copy(update={"order": []})  # 지킬 수 없는 차례는 다음부터 따지지 않는다
        sess.cond, sess.rel = cond, rel
        yield "step", {"name": "plan", "state": "done", "ms": ms(t), "options": len(out.problem.options) if out.problem else 0}
        notes = [*beyond, *changes.note_lines(store, cond, p, old_plan, plan, lang)]
        if not plan:
            begin, gone = max(cond.now if cond.day == cond.today else 0, cond.start), cond.day == cond.today and cond.end <= cond.now
            code = "none" if cond.end > begin else "past" if gone else "order"
            sess.plan, sess.was, sess.gone = None, None, []
            yield "plan", {"plan": None, "code": code}
            missed = [left_out(store.name(u["id"], lang), u["code"], lang, "wanted", cond.day == cond.today) for u in out.unmet] if code == "none" else []
            for line in [*notes, *missed, *narrate.template_failed(cond, code, lang)]:
                yield "say", {"text": line, "by": "code"}
            yield "done", self._done(sess, t0, lang, p.intent)
            return

        # 5. 검산
        t = time.perf_counter()
        plan["checks"], plan["opened"] = check(store, cond, plan), hints.opened(old_plan, plan, old_cond, cond)
        if remade(plan):
            plan |= {"diff": None, "stops": [{**s, "change": None} for s in plan["stops"]]}
        now_in = {s["id"] for s in plan["stops"]}
        sess.plan, sess.was, sess.gone = plan, None if rev.renew else old_plan, [s["id"] for s in old_plan["stops"] if s["id"] not in now_in] if old_plan else []
        sess.topic = [s["id"] for s in plan["stops"] if (s.get("change") or {}).get("kind") == "new"][:1]
        yield "step", {"name": "check", "state": "done", "ms": ms(t), "total": len(plan["checks"]), "failed": [c["code"] for c in plan["checks"] if not c["ok"]]}
        yield "plan", {"plan": self.decorate(plan)}

        # 6. 답 쓰기
        before = old_plan if rev.change.keep else None
        told = [
            *notes, *changes.fixed_lines(store, rev.fixed, lang), *narrate.request_lines(store, cond, plan, lang, before, set(rev.asked)),
            *changes.kept_lines(store, kept, lang), *changes.limit_lines(store, cond, plan, lang, before, p.fields),
        ]
        care, where = narrate.care_lines(store, cond, plan, lang)
        heads_up = narrate.notice_lines(store, cond, plan, lang)
        if plan["diff"]:
            kind, facts, backup = "change", fact.change_facts(store, cond, plan, lang), []
            first = changes.tell(store, old_cond, cond, plan, p, rev, lang, bool(told)) + narrate.asked_lines(store, cond, plan, lang)
            last = heads_up + care
            if not plan["diff"]["added"]:
                model = None  # 새로 넣은 곳이 없으면 더 풀어 줄 말도 없다
        else:
            kind, facts, backup = "plan", fact.plan_facts(store, cond, plan, lang), narrate.template_plan(store, cond, plan, lang)
            first = (changes.other_lines(store, old_plan, plan, lang) if p.other and old_plan else []) + narrate.headline(store, cond, plan, lang, "tomorrow" not in p.notes) + narrate.asked_lines(store, cond, plan, lang)
            last = (heads_up or narrate.tip_lines(store, cond, plan, lang, skip=where)) + care
        async for ev in self._speak(kind, facts, inp.message, lang, model, backup, changes.once(told + first, lang), last):
            yield ev
        yield "done", self._done(sess, t0, lang, p.intent)

    async def _one_more(self, sess: Session, p: Parsed) -> None:
        """'폭포 하나 더'에 맞는 곳을 고른다. 지금 일정을 가장 덜 흔들고 가까운 곳을, 실제로 짜 보고 정한다. 고른 곳은 이름을 대고 부탁한 것과 같다."""
        store, plan, had = self.store, sess.plan, {s["id"] for s in sess.plan["stops"]}
        away = {*sess.cond.away, *p.away}
        spots = [i for i in store.of_kind(p.more) if i not in had and i not in sess.cond.exclude and i not in p.refused and store.places[i]["status"] == "open" and store.region_of(i) not in away]
        if not spots:
            p.notes.append(f"kind:{p.more}")
            return
        regions = set(sess.cond.regions) or {store.region_of(i) for i in had}
        spots.sort(key=lambda i: (store.region_of(i) not in regions, -sess.rel.get(i, 0) - store.places[i]["popularity"]))
        free = next((e for e in p.edits if e["op"] == "swap" and not e.get("to")), None)  # '수족관을 폭포로 바꿔 줘'
        leaving, alike, best = {e["id"] for e in p.edits if e["op"] in ("swap", "remove")}, {*store.of_kind(p.more)}, None
        for i in spots[:TRY_KIND]:
            edits = [e | {"to": i} if e is free else e for e in p.edits] + [{"op": "add", "id": i}] * (not free)
            rev = revise(store, sess.cond, plan, [x for _, x in sess.history], replace(p, edits=edits, notes=[]))
            out, _ = self._plan(rev, sess.rel, plan)
            now_in = {s["id"] for s in out.plan["stops"]} if out.plan else set()
            lost = had - now_in - leaving
            cost = (i not in now_in, 40 * len(lost) + 60 * len(lost & alike) + 30 * (store.region_of(i) not in regions) + (out.plan["totals"]["travel"] if out.plan else 999))
            if best is None or cost < best[0]:
                best = cost, edits
            await asyncio.sleep(0)  # 여러 번 짜는 동안 다른 사람의 차례를 막지 않는다
        p.edits = best[1]

    def _plan(self, rev: Revision, rel: dict[str, float], old_plan: dict | None) -> tuple[Outcome, list[str]]:
        """일정을 짠다. 바꿔 넣어 달라고 한 곳을 넣을 수 없으면 그 자리에 있던 곳을 되살린다. (결과, 되살린 곳)"""
        cond, change = rev.cond, rev.change
        had = {s["id"] for s in old_plan["stops"]} if old_plan else set()
        out = make_plan(self.store, cond, rel, change)
        missed = {u["id"] for u in out.unmet}
        lost = {new: was for new, was in change.swaps.items() if was in had and new in cond.must and (not out.plan or new in missed)}
        if not lost:
            return out, []
        back = cond.model_copy(update={"must": [m for m in cond.must if m not in lost], "exclude": [x for x in cond.exclude if x not in lost.values()]})
        again = make_plan(self.store, back, rel, replace(change, swaps={}, swap_only=False))
        if not again.plan:
            return out, []
        again.plan["unmet"] += [u for u in out.unmet if u["id"] in lost]
        rev.cond, now_in = back, {s["id"] for s in again.plan["stops"]}
        return again, [was for was in lost.values() if was in now_in]

    def _stay(self, sess: Session, p: Parsed, rev: Revision, lang: str) -> list[Event]:
        """조건이 앞과 같아 다시 짤 것이 없을 때. 일정은 그대로 두고 들은 것에만 답한다. 되돌릴 것도 남기지 않는다."""
        store, cond = self.store, rev.cond
        stops = [{**s, "change": None, "why": ["asked", *(c for c in s["why"] if c != "asked")][:3] if s["id"] in cond.must else s["why"]} for s in sess.plan["stops"]]
        plan = {**sess.plan, "diff": None, "opened": [], "stops": stops}
        sess.cond, sess.plan = cond, plan
        lines = [
            *changes.note_lines(store, cond, p, plan, plan, lang), *changes.fixed_lines(store, rev.fixed, lang), *narrate.request_lines(store, cond, plan, lang, plan, set(rev.asked)),
            *changes.limit_lines(store, cond, plan, lang, plan, p.fields), *changes.meal_lines(store, cond, plan, p, plan, lang)[0],
            *changes.order_lines(store, plan, p, lang), *changes.keep_lines(store, plan, rev.asked, lang),
        ]
        lines = changes.once(lines, lang) or [changes.already_line(p, lang) if p.fields or p.edits or p.extend else answers.ask_back(lang)]
        return [("conditions", {**self.view(cond), "source": p.source}), ("plan", {"plan": self.decorate(plan)}), *(("say", {"text": x, "by": "code"}) for x in lines)]

    async def _read(self, sess: Session, inp: ChatIn, model: str | None) -> tuple[Parsed, str | None, str]:
        """말이나 화면 조작을 조건 변경으로 바꾼다."""
        store, plan = self.store, sess.plan
        if not inp.message:
            p = Parsed(lang=inp.lang, intent="edit" if plan else "plan")
            p.fields = from_screen(inp.patch or {}, store)
            p.source = {k: "screen" for k in p.fields}
            if (inp.action or {}).get("op") == "undo":
                p.undo = True
            elif inp.action:
                p.edits = [from_button(inp.action, store)]
            return p, model, "screen"
        p = understand.by_rules(inp.message, store, sess.cond, plan, inp.lang, sess.topic, sess.gone)
        raw = None
        if model:
            try:
                raw = await understand.by_model(p, self.llm, model)
            except LLMError as e:
                if e.code == "offline":
                    model = None
        return understand.merge(p, raw, store, sess.cond, plan), model, "rule" if raw is None else "model"

    async def _speak(self, kind: str, facts: fact.Facts, message: str, lang: str, model: str | None, backup: list[str], first: list[str] = [], last: list[str] = []) -> AsyncIterator[Event]:
        """first를 먼저 내보내고, 모델의 문장을 대조해 이은 뒤 last로 맺는다. 모델의 문장이 하나도 남지 않으면 backup으로 채운다."""
        t = time.perf_counter()
        yield "step", {"name": "say", "state": "start"}
        for s in first:
            yield "say", {"text": s, "by": "code"}
        dropped: list[dict] = []
        count = 0
        for again in (False, True) if model else ():
            if count or again and (kind != "plan" or time.perf_counter() - t > RETRY_WITHIN):
                break  # 고른 까닭을 한 문장도 건지지 못했을 때만 한 번 더 쓰게 한다
            try:
                async for s in guard.speak(self.store, self.llm, model, kind, facts, message, lang, dropped, first):
                    count += 1
                    yield "say", {"text": s, "by": "model"}
            except LLMError as e:
                dropped.append({"text": "", "why": e.code})
                break
        for s in ([] if count else backup) + last:
            yield "say", {"text": s, "by": "code"}
        yield "step", {"name": "say", "state": "done", "ms": ms(t), "dropped": dropped, "facts": facts.text, "model": model}

    async def _explain(self, sess: Session, lang: str, model: str | None) -> AsyncIterator[Event]:
        """지금 일정을 다시 소개한다. 다른 언어로 말해 달라거나 왜 이렇게 짰느냐고 물었을 때 쓴다."""
        store, cond, plan = self.store, sess.cond, sess.plan
        ask = pick(("이곳들을 고른 까닭을 말해 줘.", "Tell me why you chose these places.", "请说说为什么选这些地方。"), lang)
        first = narrate.headline(store, cond, plan, lang) + narrate.asked_lines(store, cond, plan, lang, every=True)
        async for ev in self._speak("plan", fact.plan_facts(store, cond, plan, lang), ask, lang, model, answers.why_lines(store, plan, lang), first, narrate.tip_lines(store, cond, plan, lang)):
            yield ev

    async def _answer(self, sess: Session, inp: ChatIn, p: Parsed, rt: dict, model: str | None, lang: str) -> AsyncIterator[Event]:
        """질문과 인사. 일정은 건드리지 않는다."""
        store, cond, plan, message = self.store, sess.cond, sess.plan, inp.message
        if p.intent == "chat":
            own = None if answers.beyond(message, lang) or answers.courtesy(message) else model  # 하지 못하는 일과 인사는 정해 둔 말로 답한다
            async for ev in self._speak("chat", fact.Facts().finish(), message, lang, own, answers.template_chat(message, lang, plan)):
                yield ev
            return
        about = list(dict.fromkeys(p.about))
        if not about and not p.missing and re.search(answers.FACILITY["boat"][0], message, re.I):
            about = [i for i, q in store.places.items() if q.get("ferry")]  # 배편을 물었는데 이름이 없으면 배로 가는 곳을 말한 것이다
        extra = self._why_absent(cond, plan, about, lang) if plan else []
        if plan and not p.missing:
            told, ids = answers.plan_answer(store, cond, plan, message, about, lang, extra, sess.was)
            if not about and re.search(answers.IF_RAIN, message, re.I):
                told, ids = hints.if_rain(store, cond, plan, sess.rel, lang), []
            if told:
                sess.topic = ids[:1] or sess.topic
                for line in told:
                    yield "say", {"text": line, "by": "code"}
                return
        t = time.perf_counter()
        yield "step", {"name": "search", "state": "start"}
        ranked, how = await self.search.rank(message, rt["embed"] if model else None)
        found = {"name": "search", "state": "done", "how": how, "query": message, "total": len(ranked), "top": ranked[:8]}
        if p.missing and not about:  # 자료에 없는 곳은 없다고 밝히고 비슷한 곳을 권한다
            likes = p.missing[0]["like"]
            sess.topic = likes[:1]
            yield "step", {**found, "ms": ms(t)}
            for line in changes.absent_lines(store, p, lang):
                yield "say", {"text": line, "by": "code"}
            yield "sources", {"items": [self._source(i) for i in likes]}
            return
        view = cond.model_copy(update={k: v for k, v in p.fields.items() if k in ("day", "weather", "children", "interests", "regions", "food", "food_at", "food_avoid", "indoor_only", "easy_walk", "avoid")})
        food = bool(p.fields.keys() & {"food", "food_at"}) or "yes" in (p.fields.get("lunch"), p.fields.get("dinner")) or bool(re.search(rules.EAT_ASK, message, re.I))
        ids = about or ([] if food else self._look(view, p, ranked, message))
        if food:
            base = (cond.finish or cond.start_place) if not plan or re.search(roles.INN, message, re.I) else plan["stops"][-1]["id"]  # '숙소 근처 맛집'
            meals = meal_options(store, view.model_copy(update={"lunch": "yes", "dinner": "yes"}), base, set(), {"lunch", "dinner"})
            ids = [*ids, *[i for i in dict.fromkeys(o.id.split("#")[0] for o in sorted(meals, key=lambda o: -o.value)) if i not in ids][:3]]
        sess.topic = ids[:1]
        yield "step", {**found, "ms": ms(t)}
        if not ids or about and answers.place_answer(store, view, plan, message, about, extra, lang):
            model = None  # 자료에 답이 그대로 적혀 있거나 아예 없는 물음은 모델에 맡기지 않는다
        async for ev in self._speak("ask", fact.ask_facts(store, view, plan, ids, extra, lang), message, lang, model, answers.template_ask(store, view, message, about, ids, extra, lang, plan)):
            yield ev
        if ids:
            yield "sources", {"items": [self._source(i) for i in ids[:3]]}

    def _look(self, view: Conditions, p: Parsed, ranked: list[dict], message: str) -> list[str]:
        """이름을 대지 않은 물음에 답할 장소. 갈 곳을 찾는 말도 아니고 맞는 글도 없으면 비워 둔다."""
        store, region = self.store, set(p.fields.get("regions") or [])
        known = len({r["score"] for r in ranked}) > 1  # 물음의 말이 나오는 곳이 있다
        if not known and not re.search(answers.FIND, message, re.I):
            return []
        fits = lambda q: (not region or q["region"] in region) and not misfit(view, q) and not ("weather" in p.fields and spoiled(store, view.weather, view.day, q)) and not store.closed_reason(q, view.day)  # noqa: E731
        rows = [(r["score"] if known else place_value(view, store.places[r["id"]], 0.5), r["id"]) for r in ranked if fits(store.places[r["id"]])]
        return [i for _, i in sorted(rows, key=lambda x: (-x[0], x[1]))[:3]]

    def _why_absent(self, cond: Conditions, plan: dict, about: list[str], lang: str) -> list[str]:
        """물어본 곳이 일정에 없으면 그 까닭."""
        store, out = self.store, []
        rest = {x["id"]: x["code"] for x in plan["excluded"]}
        for pid in about:
            if any(s["id"] == pid for s in plan["stops"]):
                continue
            if pid in store.restaurants:
                n = store.name(pid, lang)
                out.append(pick((f"{josa(n, '은', '는')} 지금 일정에 없습니다.", f"{n} is not in the itinerary.", f"{n}不在当前行程中。"), lang))
            else:
                reason = why_not(store, cond, pid, plan["start"]["id"], plan["start"]["t"], cond.end)
                outside = cond.regions and store.region_of(pid) not in cond.regions
                out.append(left_out(store.name(pid, lang), reason[0] if reason else rest.get(pid) or ("region" if outside else "less_fit"), lang, "absent", cond.day == cond.today))
        return out

    def _undo(self, sess: Session, lang: str) -> list[Event]:
        """직전 일정으로 되돌린다."""
        if not sess.history:
            return [("say", {"text": pick(("되돌릴 일정이 없습니다.", "There is nothing to undo.", "没有可以撤销的行程。"), lang), "by": "code"})]
        sess.was = sess.plan
        *sess.history, (cond, plan) = sess.history
        # 그 일정이 처음 나올 때 붙인 '새로 넣음' 같은 표시는 지운다
        sess.plan = {**plan, "diff": None, "opened": [], "stops": [{**s, "change": None} for s in plan["stops"]]}
        sess.cond, sess.gone, sess.topic = cond.model_copy(update={"lang": lang}), [], []
        return [
            ("conditions", {**self.view(sess.cond), "source": {}}), ("plan", {"plan": self.decorate(sess.plan)}),
            ("say", {"text": pick(("직전 일정으로 되돌렸습니다.", "I restored the previous itinerary.", "已恢复到上一个行程。"), lang), "by": "code"}),
        ]

    # 화면에 줄 모양 --------------------------------------------------------
    def _done(self, sess: Session, t0: float, lang: str, intent: str) -> dict:
        return {"ms": ms(t0), "lang": lang, "intent": intent, "ready": sess.ready, "undo": self.can_undo(sess), "next": hints.suggestions(self.store, sess.cond, sess.plan, sess.rel, lang)}

    @staticmethod
    def can_undo(sess: Session) -> bool:
        return bool(sess.history)

    def view(self, cond: Conditions) -> dict:
        return {**cond.model_dump(mode="json"), "sky": report(self.store, cond), "region_text": {lang: region_text(cond.regions, lang) for lang in ("ko", "en", "zh")}}

    def decorate(self, plan: dict) -> dict:
        """지도에 그릴 경로선을 붙이고, 빠진 곳은 앞의 몇 곳만 남긴다."""
        lines, node = [], plan["start"]["id"]
        for s in plan["stops"]:
            lines.append(self.store.leg_line(node, s["id"]))
            node = s["id"]
        lines.append(self.store.leg_line(node, plan["finish"]["id"]) if plan["finish"]["id"] else None)
        return {**plan, "excluded": plan["excluded"][:7], "lines": lines, "buffer": BUFFER}

    def _source(self, pid: str) -> dict:
        n = self.store.node(pid)
        return {"id": pid, "url": None if pid in self.store.restaurants else n.get("website") or n["sources"][0]["url"]}

    @staticmethod
    def _wished(p: Parsed, message: str) -> str:
        """찾는 말에서 싫다고 한 곳을 뺀다. '수족관 말고 다른 곳'으로 수족관과 비슷한 곳이 앞서지 않게 한다."""
        for m in p.mentions:
            if m.role in ("remove", "replace", "skip", "avoid"):
                message = message.replace(m.text, " " * len(m.text), 1)
        return message

    def _query_words(self, cond: Conditions) -> list[str]:
        """말에는 없지만 조건에 남아 있는 것을 검색어에 보탠다."""
        words = [LABELS[i].split()[0] for i in cond.interests if i in LABELS]
        words += ["실내"] * (cond.indoor_only or mood(self.store, cond) == "rain") + ["아이"] * bool(cond.children)
        return list(dict.fromkeys(words))


SCREEN_FIELDS = {"day", "now", "start", "end", "start_place", "finish", "regions", "adults", "children", "budget", "weather", "interests", "avoid", "pace", "lunch", "dinner", "food", "food_avoid", "indoor_only", "easy_walk", "thrifty"}


def from_screen(patch: dict, store: Store) -> dict:
    """화면의 조건 줄에서 바꾼 값. 모양은 Conditions가 보고, 여기서는 자료에 있는 값인지 본다."""
    out = {k: v for k, v in patch.items() if k in SCREEN_FIELDS}
    if isinstance(out.get("day"), str):
        out["day"] = date.fromisoformat(out["day"])
    allowed = {"weather": store.weather, "start_place": store.nodes, "finish": {None, *store.nodes}, "regions": REGIONS, "interests": INTERESTS, "avoid": AVOIDS, "food": FOODS, "food_avoid": FOODS}
    for k, known in allowed.items():
        if k in out and any(v not in known for v in (out[k] if isinstance(out[k], list) else [out[k]])):
            raise ValueError(f"unknown {k}")
    for k in ("now", "start", "end"):
        if k in out and not (isinstance(out[k], int) and 0 <= out[k] < 1440):
            raise ValueError(f"bad {k}")
    return out


def from_button(action: dict, store: Store) -> dict:
    """일정표 단추. 모르는 장소나 동작이면 ValueError."""
    known = lambda i: isinstance(i, str) and (i in store.places or i in store.restaurants)  # noqa: E731
    op, pid, to = action.get("op"), action.get("id"), action.get("to")
    if op not in ("add", "remove", "swap") or not known(pid) or (to is not None and not known(to)):
        raise ValueError("unknown action")
    return {"op": op, "id": pid, "to": to}
