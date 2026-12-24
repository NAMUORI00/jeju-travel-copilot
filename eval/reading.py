"""말 읽기 평가. 규칙만 쓸 때와, 규칙이 읽지 못한 취향을 모델에 물어 보탤 때를 같은 문장으로 견준다.

실행: uv run python eval/reading.py [--split dev|probe|held|all] [--show]
모델의 답은 .cache/reading-*.json에 남겨 두고 지시문이나 모델이 바뀔 때만 다시 묻는다.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import understand  # noqa: E402
from app.clock import to_min  # noqa: E402
from app.config import CACHE, LLM_MODEL, OLLAMA_URL  # noqa: E402
from app.llm import LLMError, Ollama  # noqa: E402
from app.models import Conditions  # noqa: E402
from app.revise import default_end  # noqa: E402
from app.store import Store  # noqa: E402

TODAY, NOW = date(2026, 12, 22), 760
EXAMPLE = [("aqua-planet-jeju", 780, 870, "place"), ("r-cheonghaewon", 880, 925, "meal"), ("jeju-haenyeo-museum", 950, 1000, "place")]
LISTS = ("regions", "interests", "avoid", "food", "food_avoid")


def example(store: Store) -> tuple[Conditions, dict]:
    """시험 문장이 전제하는 화면의 일정."""
    cond = Conditions(today=TODAY, day=TODAY, now=NOW, start=NOW, end=1020, start_place="seongsan", finish="seongsan", regions=["east"])
    stops = [{"id": i, "kind": k, "meal": "lunch" if k == "meal" else None, "status": "todo", "start": a, "end": b} for i, a, b, k in EXAMPLE]
    return cond, {"start": {"t": NOW, "id": "seongsan"}, "stops": stops, "excluded": []}


def gold(store: Store, label: dict, end: int | None) -> set[tuple]:
    """정답 표를 (항목, 값)의 모음으로. 지명은 id로, 연장은 끝나는 시각으로 바꾼다."""
    out = set()
    for k, v in label.items():
        if k in LISTS:
            out |= {(k, x) for x in v}
        elif k == "day":
            d = {"today": TODAY, "tomorrow": TODAY + timedelta(1), "day-after-tomorrow": TODAY + timedelta(2)}.get(v) or date.fromisoformat(v)
            out.add((k, d.isoformat()))
        elif k in ("now", "start", "end"):
            out.add((k, to_min(v)))
        elif k == "extend_minutes":
            out.add(("end", (end or default_end(NOW)) + v))
        elif k == "budget_won":
            out.add(("budget", v))
        elif k in ("start_place", "finish"):
            out.add((k, v if v == "start" else find(store, v)))
        elif k == "edits":
            out |= {("edit", e["op"], find(store, e["name"]), find(store, e["to"]) if e.get("to") else None) for e in v}
        else:
            out.add((k, v))
    return out


def find(store: Store, name: str) -> str:
    if "해물뚝배기" in name:
        return "r-cheonghaewon"
    return store.closest(name) or f"?{name}"


UNLABELLED = ("stay", "order", "meal_at")  # 정답 표에 칸이 없어 재지 않는 값: 머물 시간, 차례, 끼니 시각


def ours(p: understand.Parsed, end: int | None) -> set[tuple]:
    if p.intent in ("ask", "chat"):
        return set()  # 질문과 인사는 조건을 바꾸지 않는다
    out = set()
    for k, v in p.fields.items():
        if k in LISTS:
            out |= {(k, x) for x in v}
        elif k == "food_at":  # 끼니를 밝힌 음식도 정답 표에서는 음식이다
            out |= {("food", x) for foods in v.values() for x in foods}
        elif k not in UNLABELLED and v not in (None, False, "auto", "normal"):
            out.add((k, v.isoformat() if isinstance(v, date) else v))
    if p.extend:
        out.add(("end", (end or default_end(NOW)) + p.extend))
    here = {i for i, *_ in EXAMPLE} if end else set()  # 이미 있는 곳을 넣어 달라는 말은 지켜 달라는 뜻이라 일정을 바꾸지 않는다
    return out | {("edit", e["op"], e["id"], e.get("to")) for e in p.edits if not (e["op"] == "add" and e["id"] in here)}


class Kept:
    """한 번 물은 것은 저장해 두고 다시 묻지 않는 모델."""

    def __init__(self, url: str, model: str) -> None:
        self.llm, self.path = Ollama(url), CACHE / f"reading-{hashlib.sha256(model.encode()).hexdigest()[:8]}.json"
        self.saved = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.asked = 0

    async def chat_json(self, model: str, messages: list[dict], schema: dict) -> dict:
        key = hashlib.sha256(json.dumps([messages, schema], ensure_ascii=False).encode()).hexdigest()[:20]
        self.asked += 1
        if key not in self.saved:
            self.saved[key] = await self.llm.chat_json(model, messages, schema)
        return self.saved[key]

    async def close(self) -> None:
        CACHE.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self.saved, ensure_ascii=False), encoding="utf-8")
        await self.llm.close()


async def run(items: list[dict], store: Store, llm: Kept, model: str, show: bool) -> None:
    ways = ("규칙만", "규칙과 모델")
    total = {w: Counter() for w in ways}
    for it in items:
        cond, plan = example(store) if it["context"] == "plan" else (Conditions(today=TODAY, day=TODAY, now=NOW), None)
        end = cond.end if plan else None
        want, allow = gold(store, it["expect"], end), gold(store, it["allow"], end)
        for way in ways:
            p = understand.by_rules(it["text"], store, cond, plan, it["lang"])
            try:
                raw = await understand.by_model(p, llm, model) if way == ways[1] else None
            except LLMError as e:
                if e.code == "offline":
                    sys.exit("모델에 연결할 수 없습니다. Ollama를 켜고 다시 실행하세요.")
                raw = None
            p = understand.merge(p, raw, store, cond, plan)
            got, t = ours(p, end), total[way]
            missed, invented, meant = want - got, got - want - allow, p.intent == it["intent"]
            t.update(hit=len(want & got), want=len(want), right=len(got - invented), said=len(got), intent=meant, exact=meant and not missed and not invented)
            if show and way == ways[1] and (missed or invented or not meant):
                print(f"\n[{it['id']}] {it['text']}")
                for name, rows in (("의도", [] if meant else [f"{it['intent']} → {p.intent}"]), ("놓침", sorted(map(str, missed))), ("지어냄", sorted(map(str, invented)))):
                    if rows:
                        print(f"   {name} {', '.join(rows)}")
    n = len(items)
    print(f"\n문장 {n}개, 모델에 물은 문장 {llm.asked}개")
    for way, t in total.items():
        print(f"{way}: 재현율 {t['hit'] / t['want']:.3f} ({t['hit']}/{t['want']}), 정밀도 {t['right'] / max(1, t['said']):.3f} ({t['right']}/{t['said']}), 의도 {t['intent']}/{n}, 다 맞은 문장 {t['exact']}/{n}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "probe", "held", "fresh", "all"], default="all")
    ap.add_argument("--lang", choices=["ko", "en", "zh"])
    ap.add_argument("--show", action="store_true", help="틀린 문장을 보여 준다")
    ap.add_argument("--ollama", default=OLLAMA_URL)
    ap.add_argument("--model", default=LLM_MODEL)
    a = ap.parse_args()
    store = Store()
    items = [r for r in json.loads((ROOT / "eval" / "utterances.json").read_text(encoding="utf-8")) if (a.split == "all" or r["split"] == a.split) and (not a.lang or r["lang"] == a.lang)]
    llm = Kept(a.ollama, a.model)
    await run(items, store, llm, a.model, a.show)
    await llm.close()


if __name__ == "__main__":
    asyncio.run(main())
