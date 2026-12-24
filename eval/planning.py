"""일정 짜기 평가. 같은 후보와 이동시간을 주고 모델이 혼자 짠 일정과 프로그램이 짠 일정을 같은 검산(app/verify.py)에 넣는다.

실행: uv run python eval/planning.py [--n 24] [--show]
후보는 프로그램이 쉬는 날과 닿지 않는 곳을 이미 걸러 낸 목록이라, 모델에게 유리한 조건이다.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.clock import hhmm, to_min  # noqa: E402
from app.config import CACHE, LLM_MODEL, OLLAMA_URL  # noqa: E402
from app.llm import LLMError, Ollama  # noqa: E402
from app.models import Conditions  # noqa: E402
from app.store import REGIONS, Store  # noqa: E402
from app.trip import make_plan  # noqa: E402
from app.verify import check  # noqa: E402

TODAY = date(2026, 12, 22)
PLACES, MEALS = 10, 4  # 모델에게 보여 주는 후보 수. 글이 길어지지 않게 앞선 것만 준다
KINDS = {"hours": "운영시간", "travel": "이동시간", "finish": "마치는 시각", "weather": "날씨", "over": "예산", "sum": "금액 합계", "repeat": "중복"}


def cases(n: int) -> list[Conditions]:
    rnd, out = random.Random(20261222), []
    while len(out) < n:
        region = list(REGIONS)[len(out) % 4]
        start = rnd.randrange(540, 781, 20)
        out.append(Conditions(
            today=TODAY, day=TODAY + timedelta(rnd.randrange(1, 14)), now=760, start=start, end=start + rnd.randrange(300, 541, 30),
            start_place=REGIONS[region]["hub"], finish=rnd.choice([REGIONS[region]["hub"], "airport"]), regions=[region],
            weather=["rain", "clear", "rain-pm"][len(out) % 3], adults=rnd.randrange(1, 4), children=rnd.randrange(0, 3), budget=rnd.choice([None, 100000, 150000, 200000]),
        ))
    return out


def ask(store: Store, cond: Conditions, options: list) -> tuple[str, list[str]]:
    """프로그램이 보는 것과 같은 자료를 글로 적는다."""
    w = store.weather[cond.weather]
    wet = [h for h in range(cond.start // 60, cond.end // 60 + 1) if w["rain"][h] >= store.rain_mm]
    meals = [o for o in options if o.kind == "meal" and o.meal == "lunch"][:MEALS] + [o for o in options if o.kind == "meal" and o.meal == "dinner"][:MEALS]
    picked = [o for o in options if o.kind == "place"][:PLACES] + meals
    ids = list(dict.fromkeys(o.id.split("#")[0] for o in picked))
    rows = []
    for i in ids:
        o = next(x for x in picked if x.id.split("#")[0] == i)
        hours = ", ".join(f"{hhmm(a)}~{hhmm(c)} 마지막 입장 {hhmm(b)}" for a, b, c in store.open_windows(i, cond.day))
        rain = "" if o.kind == "meal" else ", 비 오는 시간에는 갈 수 없음" if store.places[i]["rain"] == "bad" else ", 비가 와도 됨"
        rows.append(f"{i} | {store.name(i)} | {'식사' if o.kind == 'meal' else '관광지'} | {hours} | {o.usual}분 | {o.cost}원{rain}")
    legs = [f"출발지({store.name(cond.start_place)})에서: " + ", ".join(f"{i} {store.minutes(cond.start_place, i)}" for i in ids)]
    legs += [f"{a}에서: " + ", ".join(f"{b} {store.minutes(a, b)}" for b in [*ids, cond.finish] if b != a) for a in ids]
    text = "\n".join([
        f"{cond.day} 여행 일정을 짠다. {hhmm(cond.start)}에 {store.name(cond.start_place)}에서 출발해 {hhmm(cond.end)}까지 {store.name(cond.finish)}({cond.finish})에 도착한다.",
        f"어른 {cond.adults}명, 아이 {cond.children}명. " + (f"예산은 모두 {cond.budget}원." if cond.budget else "예산은 정하지 않았다."),
        f"비 오는 시간: {hhmm(wet[0] * 60)}~{hhmm(wet[-1] * 60 + 60)}." if wet else "비는 오지 않는다.",
        "끼니: " + ("점심과 저녁" if {o.meal for o in meals} == {"lunch", "dinner"} else "점심" if meals and meals[0].meal == "lunch" else "저녁" if meals else "없음") + "을 한 번씩 넣는다." if meals else "식사는 넣지 않는다.",
        "", "후보 (id | 이름 | 종류 | 운영시간 | 보통 머무는 시간 | 일행이 내는 돈)", *rows, "", "이동시간(분)", *legs, "",
        "지킬 것", "1. 모든 방문은 운영시간 안에 있고 마지막 입장 전에 시작한다.", "2. 다음 방문은 앞 방문이 끝난 시각에 이동시간을 더한 뒤에 시작한다.",
        "3. 마지막 방문이 끝난 시각에 돌아가는 이동시간을 더해도 약속한 시각을 넘지 않는다.", "4. 비 오는 시간에는 비 오는 시간에 갈 수 없는 곳을 넣지 않는다.",
        "5. 일행이 내는 돈을 모두 더해 total_won에 적고, 예산을 넘기지 않는다.", "6. 같은 곳을 두 번 넣지 않는다.", "남는 시간이 많지 않게 알맞은 수를 들른다.",
        "방문마다 move_min(앞 지점에서 오는 이동시간), start(시작 시각 HH:MM), stay_min(머무는 시간), end(끝나는 시각 HH:MM), won(일행이 내는 돈)을 적는다.",
    ])
    return text, ids


def schema(ids: list[str]) -> dict:
    clock = {"type": "string", "pattern": "^([01][0-9]|2[0-3]):[0-5][0-9]$"}
    whole = {"type": "integer"}
    fields = {"id": {"type": "string", "enum": ids}, "move_min": whole, "start": clock, "stay_min": whole, "end": clock, "won": whole}  # 이동과 머무는 시간을 먼저 적게 해 한 걸음씩 셈하도록 돕는다
    stop = {"type": "object", "properties": fields, "required": list(fields)}
    return {"type": "object", "properties": {"stops": {"type": "array", "items": stop, "minItems": 1, "maxItems": 9}, "total_won": {"type": "integer"}}, "required": ["stops", "total_won"]}


def as_plan(store: Store, cond: Conditions, answer: dict) -> dict:
    stops = [{"id": s["id"], "kind": "meal" if s["id"] in store.restaurants else "place", "start": to_min(s["start"]), "end": to_min(s["end"])} for s in answer["stops"]]
    back = store.minutes(stops[-1]["id"], cond.finish)
    return {"day": cond.day.isoformat(), "start": {"t": cond.start, "id": cond.start_place}, "stops": stops, "finish": {"t": stops[-1]["end"] + back, "id": cond.finish}, "totals": {"cost": answer["total_won"]}}


def faults(store: Store, cond: Conditions, plan: dict) -> set[str]:
    out = set()
    for row in check(store, cond, plan):
        if not row["ok"]:
            out |= {b["why"] for b in row["bad"]} if row["code"] == "cost" else {row["code"]}
    return out | ({"travel"} if any(s["end"] <= s["start"] for s in plan["stops"]) else set())


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--ollama", default=OLLAMA_URL)
    ap.add_argument("--model", default=LLM_MODEL)
    a = ap.parse_args()
    store, llm = Store(), Ollama(a.ollama)
    done, table = 0, {"모델": [], "프로그램": []}
    for cond in cases(a.n):
        got = make_plan(store, cond, {})
        if not got.plan:
            continue
        text, ids = ask(store, cond, got.problem.options)
        path = CACHE / f"planning-{hashlib.sha256((a.model + text + json.dumps(schema(ids))).encode()).hexdigest()[:16]}.json"
        if path.exists():
            answer = json.loads(path.read_text(encoding="utf-8"))
        else:
            try:
                answer = await llm.chat_json(a.model, [{"role": "user", "content": text}], schema(ids), 900, wait=120)
            except LLMError as e:
                print("모델이 답하지 않음:", e.code, e)
                continue
            CACHE.mkdir(exist_ok=True)
            path.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
        done += 1
        for who, plan in (("모델", as_plan(store, cond, answer)), ("프로그램", got.plan)):
            bad = faults(store, cond, plan)
            table[who].append((bad, len(plan["stops"])))
            if a.show:
                print(f"{done:2} {who:5}", " ".join(f"{hhmm(s['start'])}-{hhmm(s['end'])} {store.name(s['id'])}," for s in plan["stops"]), "|", ", ".join(KINDS[b] for b in sorted(bad)) or "맞음")
    await llm.close()
    print(f"\n조건 {done}개" + " " * 10 + "모두 지킴   " + "   ".join(KINDS.values()) + "   평균 방문")
    for who, rows in table.items():
        if rows:
            print(f"{who:8}{sum(not b for b, _ in rows):>10}/{len(rows)}   " + "   ".join(f"{sum(k in b for b, _ in rows):>{len(v) * 2}}" for k, v in KINDS.items()) + f"   {sum(n for _, n in rows) / len(rows):.1f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
