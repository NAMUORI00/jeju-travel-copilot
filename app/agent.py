"""대화 한 번의 흐름: 말 읽기 → 자료 찾기 → 일정 계산 → 검산 → 답 쓰기."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import AsyncIterator, Callable
from contextlib import aclosing
from dataclasses import dataclass, field, replace
from datetime import date

from . import answers, changes, facts as fact, guard, hints, narrate, roles, rules, understand
from .clock import GRID
from .config import EMBED_MODEL, LLM_MODEL, MAX_SESSIONS, RETRY_WITHIN, SESSION_HOURS
from .llm import LLMError, Ollama
from .models import AVOIDS, FOODS, INTERESTS, ChatIn, Conditions
from .revise import Revision, fresh, revise
from .search import LABELS, Search
from .sky import mood, report
from .store import REGIONS, Store
from .trip import BUFFER, FORCED, Outcome, edible, make_plan, meal_options, misfit, place_value, spoiled, why_not, wished
from .understand import Parsed
from .verify import check
from .wording import josa, left_out, pick, region_text

log = logging.getLogger("uvicorn.error")
PREFERRED = ["qwen3.5:4b", "qwen3:4b-instruct", "qwen3:4b", "qwen3:8b", "gemma4:e2b", "gemma4:e4b"]
EMBEDDERS = ("embed", "bge", "e5", "minilm")
NO_UNDO = "되돌릴 일정이 없습니다.", "There is nothing to undo.", "没有可以撤销的行程。"
AFTERNOON = 840  # 이 뒤에는 첫째 예시를 내일 일정으로 바꿔 보인다
SAMPLES = 8  # 지니고 있을 견본의 수. 세 언어의 지금 것과 5분 뒤의 것이면 여섯이다
WATCHED = 1800  # 첫 화면을 연 사람이 이만큼(초) 없으면 견본을 미리 짜 두지 않는다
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
    idle: bool = False  # 바로 앞에 고쳐 달라고 한 말로 일정이 바뀌지 않았는가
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
        self.samples: dict[tuple, asyncio.Task[list[dict | None]]] = {}  # 첫 화면의 예시로 미리 짠 일정
        self.watched: dict[str, float] = dict.fromkeys(store.examples, time.monotonic())  # 언어마다 첫 화면을 마지막으로 연 때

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

    def examples(self, lang: str, now: int) -> list[list[str]]:
        """첫 화면의 예시 (이름, 눌렀을 때 하는 말)."""
        return [[name, more[0] if more and now >= AFTERNOON else text] for name, text, *more in self.store.examples[lang]]

    async def sample(self, lang: str, today: date, now: int) -> list[dict | None]:
        """예시마다 짠 일정. 지금 눌렀을 때와 똑같이 짜고, 답은 쓰지 않는다."""
        self.watched[lang] = time.monotonic()
        return await self._sample(lang, today, now)

    async def _sample(self, lang: str, today: date, now: int) -> list[dict | None]:
        """결과를 바꾸는 것(나서는 시각, 예보, 검색 자료)이 같으면 한 번만 짠다. 짜는 중에 또 물으면 함께 기다린다."""
        cond, texts = fresh(today, now, lang), [text for _, text in self.examples(lang, now)]
        key = (lang, *texts, cond.day, cond.start, self.store.forecast_at, len(self.search.vectors))
        if key not in self.samples:
            async def plan() -> list[dict | None]:
                return [await self._try(text, lang, today, now) for text in texts]

            made = self.samples[key] = asyncio.create_task(plan())

            def settle(t: asyncio.Task) -> None:
                """짜다가 잘못된 것은 남기지 않는다. 기다리던 사람이 모두 떠난 뒤에 잘못될 수도 있어 일이 끝나는 자리에서 지운다."""
                if (t.cancelled() or t.exception()) and self.samples.get(key) is t:
                    del self.samples[key]

            made.add_done_callback(settle)
            while len(self.samples) > SAMPLES:
                del self.samples[next(iter(self.samples))]
        return await asyncio.shield(self.samples[key])  # 기다리던 사람이 창을 닫아도 함께 기다리는 사람의 것은 마저 짠다

    async def keep_samples(self, clock: Callable[[], tuple[date, int]]) -> None:
        """첫 화면을 연 사람이 기다리지 않게 지금 것과 5분 뒤의 견본을 미리 짜 둔다."""
        while True:
            today, now = clock()
            for lang in [x for x, t in self.watched.items() if time.monotonic() - t < WATCHED]:
                for t in (now, min(now + GRID, 1439)):
                    try:
                        await self._sample(lang, today, t)
                    except Exception as e:
                        log.warning("견본을 짜지 못했습니다: %s", e)
            await asyncio.sleep(5)  # 바뀐 것이 없으면 하는 일이 없다

    async def _try(self, text: str, lang: str, today: date, now: int) -> dict | None:
        async with aclosing(self.handle(Session(fresh(today, now, lang)), ChatIn(session="first-screen", message=text, lang=lang))) as events:
            async for name, data in events:
                if name == "plan":
                    return data["plan"]
        return None

    # 흐름 ----------------------------------------------------------------
    async def handle(self, sess: Session, inp: ChatIn) -> AsyncIterator[Event]:
        """한 차례의 사건을 흘려보낸다.

        도중에 잘못되거나 일정이 나오기 전에 멈추면 앞 상태로 되돌려, 조건과 일정이 어긋난 채 남지 않게 한다.
        """
        async with sess.lock:
            sess.touched = time.time()
            before = {k: getattr(sess, k) for k in ("cond", "plan", "was", "history", "topic", "gone", "rel", "wish", "idle")} | {"shown": set(sess.shown)}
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
        beyond = answers.beyond(inp.message, lang, bool(old_plan))
        told_who = not p.edits and not p.extend and not {*p.fields} - {"adults", "children"}
        plain = not (p.fields or p.edits or p.extend) or bool(beyond) and told_who  # 'share this itinerary with my mom'의 엄마는 함께 가는 사람이 아니다
        no_car = p.intent == "plan" and not old_plan and re.search(rules.NO_CAR, inp.message, re.I)  # 차가 없다고 알려 준 것이니 일정은 짜 준다
        if beyond and (plain and not no_car or p.intent == "ask"):  # 예약처럼 할 수 없는 일만 부탁했거나 버스로 얼마나 걸리는지 물었다
            p.intent = "ask" if old_plan and answers.leads(inp.message) in ("cost", "end") else "chat"  # '버스 타고 돌아갈 건데 몇 시에 끝나?'에는 끝나는 시각도 답한다
        elif p.intent == "chat" and plain and not p.again and answers.service(inp.message) and answers.asking(inp.message):
            p.intent = "ask"  # '식당 직원이 영어 할 줄 알아?'는 이 서비스에 거는 말이 아니다
        elif p.intent == "plan" and not old_plan and "stroller_rental" in answers.service(inp.message) and answers.asking(inp.message) and answers.where_kind(inp.message, None) and not re.search(rules.TRIP, inp.message, re.I):
            p.intent = "ask"  # 'Where can I rent a stroller?'는 일정을 짜 달라는 말이 아니다
        if old_plan and (p.again and plain or p.intent == "ask" and not p.about and re.search(rules.WHY_THESE, inp.message, re.I)):
            async for ev in self._explain(sess, lang, model):
                yield ev
            yield "done", self._done(sess, t0, lang, "ask")
            return
        if p.intent in ("ask", "chat"):
            for line in beyond if p.intent == "ask" else []:
                yield "say", {"text": line, "by": "code"}
            async for ev in self._answer(sess, inp, p, rt, model, lang):
                yield ev
            yield "done", self._done(sess, t0, lang, p.intent)
            return

        # 2. 조건 고치기
        if old_plan and not p.more and p.intent == "edit":
            self._rather(sess, p)
        if p.more and old_plan:
            await self._one_more(sess, p)
        if old_plan and p.fields.get("thrifty") and p.intent == "edit":
            await self._cheap_meal(sess, p)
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
        if out.plan and old_plan and rev.change.keep and (p.fields.get("pace") == "relaxed" and not p.extend and "end" not in p.fields or p.fields.keys() == {"stay"} and not p.edits):
            out = self._no_more(rev, rel, old_plan, out)
        cheaper = bool(old_plan) and rev.change.keep and p.fields.keys() == {"thrifty"} and rev.cond.thrifty and not p.edits
        if cheaper and not (out := self._cheaper(rev, rel, old_plan, out)):
            yield "step", {"name": "plan", "state": "done", "ms": ms(t), "options": 0}
            sess.history.pop()
            rev.cond = old_cond
            for ev in self._stay(sess, p, rev, lang, changes.no_cheaper_lines(old_plan, lang)):
                yield ev
            yield "done", self._done(sess, t0, lang, p.intent)
            return
        shift = next((x[6:] for x in p.notes if x.startswith("shift:")), None)
        if shift and old_plan and not (out.plan and any(s["meal"] == shift for s in out.plan["stops"])):
            yield "step", {"name": "plan", "state": "done", "ms": ms(t), "options": 0}
            sess.history.pop()
            rev.cond = old_cond
            for ev in self._stay(sess, p, rev, lang, [changes.no_shift_line(shift, p.fields["meal_at"][shift], lang)]):  # 끼니를 거르면서까지 옮기지는 않는다
                yield ev
            yield "done", self._done(sess, t0, lang, p.intent)
            return
        if old_plan and rev.change.keep and p.missing and not p.fields and not p.edits and not p.extend:
            yield "step", {"name": "plan", "state": "done", "ms": ms(t), "options": 0}
            sess.history.pop()
            for ev in self._stay(sess, p, rev, lang):  # 자료에 없는 곳만 부탁했으면 일정은 그대로 둔다
                yield ev
            yield "done", self._done(sess, t0, lang, p.intent)
            return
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
        sess.idle = bool(old_plan) and changes.same_day(old_plan, plan, old_cond, cond)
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
            first = changes.tell(store, old_cond, cond, plan, p, rev, lang, bool(told)) + narrate.asked_lines(store, cond, plan, lang) + narrate.uneven_lines(store, cond, plan, lang)
            last = heads_up + care
            if cheaper or "cheap_meal" in p.notes and plan["totals"]["cost"] < old_plan["totals"]["cost"]:
                first += changes.saved_lines(old_plan, plan, lang)
            if not plan["diff"]["added"]:
                model = None  # 새로 넣은 곳이 없으면 더 풀어 줄 말도 없다
        else:
            kind, facts, backup = "plan", fact.plan_facts(store, cond, plan, lang), narrate.template_plan(store, cond, plan, lang)
            first = (changes.other_lines(store, old_plan, plan, lang) if p.other and old_plan else []) + narrate.headline(store, cond, plan, lang, "tomorrow" not in p.notes) + narrate.asked_lines(store, cond, plan, lang) + narrate.uneven_lines(store, cond, plan, lang)
            last = (heads_up or narrate.tip_lines(store, cond, plan, lang, skip=where)) + care
        async for ev in self._speak(kind, facts, inp.message, lang, model, backup, changes.once(told + first, lang), last):
            yield ev
        yield "done", self._done(sess, t0, lang, p.intent)

    async def _one_more(self, sess: Session, p: Parsed) -> None:
        """'폭포 하나 더'에 맞는 곳을 고른다. 지금 일정을 가장 덜 흔들고 가까운 곳을, 실제로 짜 보고 정한다. 고른 곳은 이름을 대고 부탁한 것과 같다."""
        store, plan, had = self.store, sess.plan, {s["id"] for s in sess.plan["stops"]}
        away = {*sess.cond.away, *p.away}
        free = next((e for e in p.edits if e["op"] == "swap" and not e.get("to")), None)  # '수족관을 폭포로 바꿔 줘'
        cond = sess.cond.model_copy(update={k: v for k, v in p.fields.items() if k in ("day", "weather", "children", "indoor_only", "easy_walk", "avoid", "end")})
        begin = max(plan["start"]["t"], cond.now) if cond.day == cond.today else plan["start"]["t"]

        def unfit(i: str) -> bool:
            """콕 집어 말한 곳이 아니니 비를 맞거나 걷기 힘들거나 쉬는 곳은 고르지 않는다."""
            reason = why_not(store, cond, i, plan["start"]["id"], begin, cond.end)
            return bool(reason) and (reason[0] in FORCED or reason[0] == "wind" or reason[0].startswith("closed"))

        spots = [i for i in store.of_kind(p.more) if i not in had and i not in sess.cond.exclude and i not in p.refused and store.places[i]["status"] == "open" and store.region_of(i) not in away and not unfit(i)]
        if not spots:
            p.edits = [e for e in p.edits if e is not free]  # 바꿔 넣을 곳이 없으면 있던 곳을 그대로 둔다
            p.notes.append(f"kind:{p.more}")
            return
        regions = set(sess.cond.regions) or {store.region_of(i) for i in had}
        spots.sort(key=lambda i: (store.region_of(i) not in regions, -sess.rel.get(i, 0) - store.places[i]["popularity"]))
        eats = lambda out: {s["meal"] for s in out["stops"] if s["meal"]}  # noqa: E731
        leaving, alike, best = {e["id"] for e in p.edits if e["op"] in ("swap", "remove")}, {*store.of_kind(p.more)}, None
        for i in spots[:TRY_KIND]:
            edits = [e | {"to": i} if e is free else e for e in p.edits] + [{"op": "add", "id": i}] * (not free)
            rev = revise(store, sess.cond, plan, [x for _, x in sess.history], replace(p, edits=edits, notes=[]))
            out, _ = self._plan(rev, sess.rel, plan)
            now_in = {s["id"] for s in out.plan["stops"]} if out.plan else set()
            lost = had - now_in - leaving
            cost = (i not in now_in, p.more == "cafe" and bool(lost), 40 * len(lost) + 60 * len(lost & alike) + 30 * (store.region_of(i) not in regions) + (out.plan["totals"]["travel"] if out.plan else 999))
            if best is None or cost < best[0]:
                kept = bool(out.plan) and len(lost) * 2 < len(had - leaving) and eats(plan) <= eats(out.plan)  # 거의 다 버리거나 끼니를 거르면서까지 권하지는 않는다
                best = cost, edits, i, [s["id"] for s in plan["stops"] if s["id"] in lost] if kept else None
            await asyncio.sleep(0)  # 여러 번 짜는 동안 다른 사람의 차례를 막지 않는다
        (out_of_plan, costly, _), edits, found, lost = best
        if p.more == "cafe" and (out_of_plan or costly):  # 잠깐 쉬어 갈 카페 때문에 가려던 곳을 빼지는 않는다. 그래도 가겠다면 이름을 대면 된다
            p.edits = [e for e in p.edits if e is not free]
            p.notes.append(f"kind:{p.more if out_of_plan or not lost else ' '.join([found, *lost])}")
        else:
            p.edits = edits

    def _rather(self, sess: Session, p: Parsed) -> None:
        """'노을 말고 숲이 좋겠어'인데 일정에 숲이 없으면, 가장 맞지 않는 한 곳을 숲과 바꾸자는 말로 본다."""
        store, plan = self.store, sess.plan
        if p.edits or p.other or p.fields.keys() - {"interests", "avoid"} or not re.search(rules.RATHER, p.text, re.I):
            return
        want = [m for m in p.mentions if m.kind == "taste" and m.role == "want"]
        kind = next((k for m in want for k, rx in rules.KIND.items() if re.fullmatch(rx, m.text, re.I)), None)
        todo = [s["id"] for s in plan["stops"] if s["kind"] == "place" and s["status"] == "todo" and s["id"] not in sess.cond.must]
        if not kind or not todo or {s["id"] for s in plan["stops"]} & {*store.of_kind(kind)}:
            return
        tastes = lambda i: {*store.places[i]["interests"]}  # noqa: E731
        worst = min(todo, key=lambda i: (not tastes(i) & {*p.unwanted}, bool(tastes(i) & {m.value for m in want}), place_value(sess.cond, store.places[i], sess.rel.get(i, 0))))
        p.more, p.edits = kind, [{"op": "swap", "id": worst, "to": None}]
        p.fields.pop("interests", None)

    async def _cheap_meal(self, sess: Session, p: Parsed) -> None:
        """'더 싼 식당으로 바꿔 줘'에 지금보다 저렴한 음식점을 고른다. 실제로 짜 보고, 다른 곳을 빼지 않아도 되는 것만 권한다. 끼니를 말하지 않았으면 손대지 않는다."""
        store, plan = self.store, sess.plan
        todo = [s for s in plan["stops"] if s["kind"] == "meal" and s["status"] == "todo"]
        free = {e["id"] for e in p.edits if e["op"] == "swap" and not e.get("to")}
        named = {m.value for m in p.mentions if m.kind == "meal"}
        if not (free & {s["id"] for s in todo} or named or re.search(rules.EATERY, p.text, re.I)):
            return
        mine = [s for s in todo if s["id"] in free or s["meal"] in named] or ([] if named else todo)
        if not mine:  # 일정에 없는 저녁을 저렴하게 먹고 싶다고 했다. 다른 끼니를 바꾸지 않는다
            return
        p.edits = [e for e in p.edits if e["id"] not in {s["id"] for s in mine}]
        for k in ("thrifty", "lunch", "dinner"):
            p.fields.pop(k, None)
        had, found = {s["id"] for s in plan["stops"]}, []
        regions = {*sess.cond.regions} or {store.region_of(i) for i in had}
        for s in mine:
            wish = {*(p.fields.get("food_at", {}).get(s["meal"]) or p.fields.get("food", []))}
            cost = lambda i: store.cost(i, sess.cond.adults, sess.cond.children, sess.cond.day)  # noqa: E731
            rows = [i for i, r in store.restaurants.items() if i not in had and i not in sess.cond.exclude and r["region"] in regions and cost(i) < s["cost"] and edible(store, sess.cond, i, s["meal"]) and (not wish or wish & {*r["tags"]})]
            for i in sorted(rows, key=lambda i: store.minutes(s["id"], i))[:TRY_KIND]:
                edits = [*p.edits, *found, {"op": "swap", "id": s["id"], "to": i}]
                out, _ = self._plan(revise(store, sess.cond, plan, [x for _, x in sess.history], replace(p, edits=edits, notes=[])), sess.rel, plan)
                await asyncio.sleep(0)
                if out.plan and had - {e["id"] for e in edits} | {i} <= {x["id"] for x in out.plan["stops"]}:
                    found.append(edits[-1])
                    break
        p.edits += found
        p.notes.append("cheap_meal" if found else "no_cheap_meal")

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

    def _no_more(self, rev: Revision, rel: dict[str, float], old_plan: dict, out: Outcome) -> Outcome:
        """천천히 다니자고 했는데 들를 곳이 늘었으면, 있던 곳만으로 다시 짠다."""
        places = lambda x: {s["id"] for s in x["stops"] if s["kind"] == "place"}  # noqa: E731
        had = places(old_plan)
        if len(places(out.plan)) <= len(had):
            return out
        cond = rev.cond.model_copy(update={"exclude": [*rev.cond.exclude, *(i for i in self.store.places if i not in had and i not in rev.cond.must and i not in rev.cond.exclude)]})
        again = make_plan(self.store, cond, rel, rev.change)
        if not again.plan:
            return out
        now_in = places(again.plan)
        again.plan["excluded"] = [x for x in out.plan["excluded"] if x["id"] not in now_in]
        return again

    def _cheaper(self, rev: Revision, rel: dict[str, float], old_plan: dict, out: Outcome) -> Outcome | None:
        """더 저렴하게 해 달라고 했으면 정말 싸진 일정만 내놓는다. 그대로면 돈이 많이 드는 곳부터 하나씩 빼고 다시 짜 본다."""
        was, cost = old_plan["totals"]["cost"], lambda x: x.plan["totals"]["cost"]
        if out.plan and cost(out) < was:
            return out
        dear = sorted((s for s in old_plan["stops"] if s["status"] == "todo" and s["cost"] and s["id"] not in rev.cond.must), key=lambda s: -s["cost"])[:TRY_KIND]
        found = []
        for s in dear:
            cond = rev.cond.model_copy(update={"exclude": [*rev.cond.exclude, s["id"]]})
            again = make_plan(self.store, cond, rel, rev.change)
            if again.plan and cost(again) < was:
                found.append((max(0, len(old_plan["stops"]) - len(again.plan["stops"])), cost(again), len(found), again, cond))
        if not found:
            return None
        *_, best, rev.cond = min(found, key=lambda x: x[:3])
        return best

    def _stay(self, sess: Session, p: Parsed, rev: Revision, lang: str, told: list[str] = []) -> list[Event]:
        """조건이 앞과 같아 다시 짤 것이 없을 때. 일정은 그대로 두고 들은 것에만 답한다. 되돌릴 것도 남기지 않는다."""
        store, cond = self.store, rev.cond
        stops = [{**s, "change": None, "why": ["asked", *(c for c in s["why"] if c != "asked")][:3] if s["id"] in cond.must else s["why"]} for s in sess.plan["stops"]]
        plan = {**sess.plan, "diff": None, "opened": [], "stops": stops}
        sess.cond, sess.plan, sess.idle = cond, plan, True
        lines = told or [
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
        p = understand.by_rules(inp.message, store, sess.cond, plan, inp.lang, sess.topic, sess.gone, sess.wish)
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
            own = None if answers.beyond(message, lang, bool(plan)) or answers.courtesy(message) or answers.about_me(message) else model  # 하지 못하는 일과 인사는 정해 둔 말로 답한다
            async for ev in self._speak("chat", fact.Facts().finish(), message, lang, own, answers.template_chat(message, lang, plan)):
                yield ev
            return
        about = list(dict.fromkeys(p.about))
        if not about and not p.missing and re.search(answers.FACILITY["boat"][0], message, re.I):
            about = [i for i, q in store.places.items() if q.get("ferry")]  # 배편을 물었는데 이름이 없으면 배로 가는 곳을 말한 것이다
        meals = [s["id"] for s in plan["stops"] if s["kind"] == "meal"] if plan else []
        asks = set(answers.service(message))
        named = any(m["id"] in {*store.places, *store.restaurants} for m in store.find_names(message))
        eatery = not named and bool(asks) and "halal" not in asks and bool(re.search(answers.SEEK_EATERY, message, re.I))
        if not named and ("halal" in asks or eatery):
            about = []  # '할랄 식당 있어?', '강아지 데려가도 되는 식당 있어?'는 일정에 있는 식당을 두고 하는 말이 아니다
        dishes = {"meat": ["pork", "beef"]}
        kinds = [] if about or p.missing else list(dict.fromkeys(x for m in p.mentions if m.kind == "food" and m.role != "avoid" for x in dishes.get(m.value, [m.value])))  # '흑돼지집 어디 있어?'
        if meals and not eatery and not about and not p.missing and not p.fields and re.search(answers.EATERY, message, re.I) and "halal" not in asks and not re.search(rules.EAT_ASK if not asks else r"추천|recommend|suggest|推荐", message, re.I):
            about = meals  # '식당에 주차할 수 있어?'의 식당은 일정에 있는 곳이다
        if not about and not p.missing and not kinds and (answers.leads(message) in ("", "cost") and not re.search(answers.WHOLE, message, re.I)) and re.search(f"{answers.ASPECT['fee']}|{answers.ASPECT['hours']}|{answers.FACILITY['parking'][0]}", message, re.I):
            about = self._like_its_town(p)
            if not about and not asks and re.search(answers.AROUND_TOWN, message, re.I) and not re.search(answers.FIND, message, re.I) and any(m.kind == "town" for m in p.mentions):
                yield "say", {"text": answers.unknown_line(lang), "by": "code"}  # '성산까지 택시비 얼마야?'에 다른 관광지를 대면 엉뚱하다
                return
        extra = self._why_absent(cond, plan, about, lang) if plan else []
        lead = answers.leads(message) if plan and not about and not p.missing else ""
        if not about and not p.missing and not lead:
            told, ids = answers.pick_answer(store, cond, plan, message, lang, p)
            if not told and (sun := answers.sun_answer(message, p.fields.get("day", cond.day), lang)):
                told = sun
            if not told and re.search(rules.NIGHT_VIEW, message, re.I):
                told = [changes.night_line(store, cond, plan, lang)]
            seeks, day = re.search(answers.FIND, message, re.I), p.fields.get("day") or next((m.value for m in reversed(p.mentions) if m.kind == "day" and m.value >= cond.today), None) or (cond.today if re.search(answers.RIGHT_NOW, message, re.I) else cond.day)
            windy, wet = bool(re.search(rules.ASK_WIND, message, re.I)), bool(re.search(answers.RAIN_ASK, message, re.I))
            if not told and (windy or wet or re.search(answers.SKY, message, re.I) and (not plan or day != cond.day) and "weather" not in p.fields):  # 'How windy will it be?'의 windy는 날씨를 알려 준 말이 아니다
                on = cond if day == cond.day else cond.model_copy(update={"day": day, "weather": "forecast"})
                told = [answers.sky_line(store, on, lang), *(answers.wind_line(store, on, lang) if windy else [])]
                if seeks:  # '今天风大吗？去哪里好？'는 갈 곳도 물었다
                    for line in told:
                        yield "say", {"text": line, "by": "code"}
                    told = []
            if told:
                sess.topic = ids[:1] or sess.topic
                for line in told:
                    yield "say", {"text": line, "by": "code"}
                return
        if not about and not p.missing and not (asks and (eatery or kinds)):
            told, ids = ([], []) if lead == "end" or lead == "cost" and "parking" not in asks else answers.service_answer(store, plan, message, lang)
            if not lead and not told:
                told, ids = answers.cafe_answer(store, cond, plan, message, lang)
            if told and lead == "cost":  # '주차비 포함해서 전부 얼마야?'
                told = [*answers.plan_answer(store, cond, plan, message, [], lang)[0], pick(("이 금액에 주차비는 들어 있지 않습니다.", "This does not include parking.", "这个金额不包括停车费。"), lang), *told]
            elif told and lead:  # '비 오면 유모차 괜찮아?'
                told = [*hints.if_rain(store, cond, plan, sess.rel, lang), *told]
            if told:
                for line in told:
                    yield "say", {"text": line, "by": "code"}
                if ids:
                    yield "sources", {"items": [self._source(i) for i in ids[:3]]}
                return
        if plan and not p.missing and (lead or not kinds or not re.search(answers.FIND, message, re.I)):
            told, ids = answers.plan_answer(store, cond, plan, message, about, lang, extra, sess.was)
            if lead == "rain":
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
            sess.idle = bool(plan)
            likes = p.missing[0]["like"]
            sess.topic = likes[:1]
            yield "step", {**found, "ms": ms(t)}
            for line in changes.absent_lines(store, p, lang):
                yield "say", {"text": line, "by": "code"}
            yield "sources", {"items": [self._source(i) for i in likes]}
            return
        view = cond.model_copy(update={k: v for k, v in p.fields.items() if k in ("day", "weather", "children", "interests", "regions", "food", "food_at", "food_avoid", "indoor_only", "easy_walk", "avoid")} | {"black_pork": ["lunch", "dinner"] if re.search(rules.BLACK_PORK, message, re.I) else []})
        if "food" in p.fields and "food_at" not in p.fields:  # 이번에 물은 음식이 앞서 정한 끼니별 음식보다 앞선다
            view = view.model_copy(update={"food_at": {}})
        if kinds and not p.fields.keys() & {"food", "food_at"}:
            view = view.model_copy(update={"food": kinds, "food_at": {}})
        food = about is not meals and not (about and asks) and bool(p.fields.keys() & {"food", "food_at"} or "yes" in (p.fields.get("lunch"), p.fields.get("dinner")) or kinds or eatery or re.search(rules.EAT_ASK, message, re.I))
        why = answers.where_kind(message, p.fields.get("weather"))
        ids = about or ([] if food else self._look(view, p, ranked, why, {s["id"] for s in plan["stops"]} if plan and why == "any" else set()))
        fixed = bool(why) and bool(ids) and not about and not (why == "any" and any(m.kind == "taste" for m in p.mentions))  # 프로그램이 까닭까지 대어 답한다
        first: list[str] = answers.where_lines(store, ids, why, lang) if fixed else []
        if food:
            base = (cond.finish or cond.start_place) if not plan or re.search(roles.INN, message, re.I) else plan["stops"][-1]["id"]  # '숙소 근처 맛집'
            meals = meal_options(store, view.model_copy(update={"lunch": "yes", "dinner": "yes"}), base, set(), {"lunch", "dinner"})
            fixed = eatery
            wish = list(dict.fromkeys(x for m in ("lunch", "dinner") for x in wished(view, m)))
            served = [o for o in meals if {*wish} & {*store.restaurants[o.node]["tags"]}]
            if wish and not served:
                first = [changes.no_food_line(store, view, wish, lang, plan)]
            meals = served if wish and not about else served or meals  # 흑돼지를 물었으면 고기국수집을 권하지 않는다
            ids = [*ids, *[i for i in dict.fromkeys(o.id.split("#")[0] for o in sorted(meals, key=lambda o: -o.value)) if i not in ids][:3]]
            if wish and not about:  # 음식을 대고 물었으면 어디서 얼마에 언제 먹을 수 있는지를 자료에서 읽어 답한다
                fixed, first = True, first or answers.eat_lines(store, ids, lang)
            elif eatery:
                first = answers.template_ask(store, view, message, [], ids, [], lang)
            first += [answers.eatery_facility_line(message, lang)] * eatery
        sess.topic = ids[:1]
        yield "step", {**found, "ms": ms(t)}
        if fixed or not ids or about and answers.place_answer(store, view, plan, message, about, extra, lang):
            model = None  # 자료에 답이 그대로 적혀 있거나 아예 없는 물음은 모델에 맡기지 않는다
        told, empty, called = False, False, [store.name(i, lang) for i in ids]
        async for ev in self._speak("ask", fact.ask_facts(store, view, plan, ids, extra, lang), message, lang, model, [] if fixed else answers.template_ask(store, view, message, about, ids, extra, lang, plan), first):
            if ev[0] == "say":
                if empty:
                    continue  # 답이 없다고 한 뒤에 덧붙인 말은 물음과 상관이 없다
                text = ev[1]["text"]
                empty = ev[1]["by"] == "model" and bool(re.search(answers.NO_ANSWER, text, re.I)) and not any(n in text for n in called)
                if empty and told:
                    continue
                if empty and food and ids and not first:  # '오늘 저녁에 뭐 먹지?'에 고를 만한 곳은 찾아 두었다
                    empty, ev = False, ("say", {"text": answers.template_ask(store, view, message, [], ids, [], lang)[0], "by": "code"})
                    yield ev
                    break
                if empty:
                    ev = "say", {"text": answers.unknown_line(lang), "by": "code"}
                told = told or not empty
            yield ev
        if ids and (told or about):  # 답하지 못했으면 상관없는 곳의 사진을 붙이지 않는다
            yield "sources", {"items": [self._source(i) for i in ids[:3]]}

    def _look(self, view: Conditions, p: Parsed, ranked: list[dict], why: str, seen: set[str]) -> list[str]:
        """이름을 대지 않은 물음에 답할 장소. 갈 곳을 찾는 말도 아니고 맞는 글도 없으면 비워 둔다. why는 answers.where_kind의 값, seen은 이미 일정에 있어 권하지 않을 곳이다."""
        store = self.store
        region = set(p.fields.get("regions") or [store.region_of(m.value) for m in p.mentions if m.kind == "town" and m.role in ("from", "other")])  # '西归浦有什么好玩的？'
        known = len({r["score"] for r in ranked}) > 1  # 물음의 말이 나오는 곳이 있다
        if not known and not why:
            return []
        bare = why and not any(m.kind == "taste" for m in p.mentions)  # 취향을 말하지 않았으면 '바람'이나 '좋아' 같은 말이 소개에 나오는 곳이 앞서지 않게 한다
        if why == "any" and not region and seen:
            region = {store.region_of(i) for i in seen}
        apt = {"rain": lambda q: q["rain"] == "fine", "wheelchair": answers.wheelchair_ok, "stroller_rental": lambda q: q.get("stroller_rental") in ("yes", "free")} | dict.fromkeys(("wind", "cold", "hot"), lambda q: q["setting"] == "indoor")
        fits = lambda q: (not region or q["region"] in region) and q["id"] not in seen and not misfit(view, q) and apt.get(why, bool)(q) and not ("weather" in p.fields and spoiled(store, view.weather, view.day, q)) and not store.closed_reason(q, view.day)  # noqa: E731
        rows = [(r["score"] if known and (not bare or why == "rain") else place_value(view, store.places[r["id"]], 0.5), r["id"]) for r in ranked if fits(store.places[r["id"]])]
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

    def _like_its_town(self, p: Parsed) -> list[str]:
        """'How much is Seongsan?'의 성산은 동네가 아니라 그 이름으로 시작하는 곳이다. 그런 곳이 하나일 때만 잇는다."""
        store, towns = self.store, {m.value for m in p.mentions if m.kind == "town"}
        if len(towns) != 1 or re.search(answers.AROUND_TOWN, p.text, re.I):
            return []
        hub = store.hubs[next(iter(towns))]
        hits = [i for i in store.places if any(store.name(i, k).lower().startswith(hub[k].lower()) for k in ("ko", "en", "zh"))]
        return hits if len(hits) == 1 else []

    def _undo(self, sess: Session, lang: str) -> list[Event]:
        """직전 일정으로 되돌린다."""
        if not sess.history:
            return [("say", {"text": pick(NO_UNDO, lang), "by": "code"})]
        while len(sess.history) > 1 and sess.plan and changes.same_day(sess.history[-1][1], sess.plan, sess.history[-1][0], sess.cond):
            sess.history.pop()  # 부탁을 들어주지 못해 일정이 그대로였던 차례는 되돌릴 것이 없다
            sess.idle = True
        sess.was, idle, sess.idle, late = sess.plan, sess.idle, False, sess.cond
        *sess.history, (cond, plan) = sess.history
        # 그 일정이 처음 나올 때 붙인 '새로 넣음' 같은 표시는 지운다
        sess.plan = {**plan, "diff": None, "opened": [], "stops": [{**s, "change": None} for s in plan["stops"]]}
        sess.cond, sess.gone, sess.topic = cond.model_copy(update={"lang": lang}), [], []
        none = sess.was and changes.same_day(plan, sess.was, cond, late)  # 조건만 바뀌고 일정은 그대로였다
        return [
            ("conditions", {**self.view(sess.cond), "source": {}}), ("plan", {"plan": self.decorate(sess.plan)}),
            *(("say", {"text": x, "by": "code"}) for x in ([pick(NO_UNDO, lang)] if none else changes.undone_lines(self.store, sess.was, sess.plan, idle, lang, late, cond))),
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
