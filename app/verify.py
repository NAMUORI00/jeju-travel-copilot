"""일정 검산.

일정을 짠 코드와 따로, 완성된 일정표의 시각과 금액을 원래 자료에 다시 대 본다.
계산기의 창(window)이나 점수는 쓰지 않는다. 언어 모델이 혼자 짠 일정도 같은 함수로 잴 수 있다.
"""

from __future__ import annotations

from datetime import date

from .clock import sun_times, to_min
from .models import Conditions
from .store import Store


def check(store: Store, cond: Conditions, plan: dict) -> list[dict]:
    day = date.fromisoformat(plan["day"])
    stops = plan["stops"]
    rows = [
        _hours(store, day, stops),
        _travel(store, plan),
        _finish(store, cond, plan),
        _weather(store, cond, stops),
        _cost(store, cond, plan),
        _repeat(stops),
    ]
    return rows + [_walking(store, cond, stops)] if cond.easy_walk else rows


def _row(code: str, bad: list[dict], note: list[dict] | None = None, **params) -> dict:
    """bad는 어긋난 것, note는 여행자가 알고 부탁한 것이라 어긋남으로 치지 않되 알려 둘 것."""
    return {"code": code, "ok": not bad, "bad": bad, "note": note or [], "params": params}


def _hours(store: Store, day: date, stops: list[dict]) -> dict:
    """모든 방문이 그날 운영시간 안에 있고, 마지막 입장 전에 도착하는가."""
    bad, tight = [], None
    for s in stops:
        n = store.node(s["id"])
        why = store.closed_reason(n, day)
        if why:
            bad.append({"id": s["id"], "why": why})
            continue
        if s["id"] in store.restaurants:
            o, c, last = *(x := [to_min(t) for t in n.get("hours_on", {}).get(str(day.isoweekday()), (n["open"], n["close"]))]), min(x[1], to_min(n.get("last_order") or n["close"]))
            if n["break"] and day.isoweekday() not in n.get("break_off", []) and s["start"] < to_min(n["break"][1]) and s["end"] > to_min(n["break"][0]):
                bad.append({"id": s["id"], "why": "break"})
                continue
        else:
            h = store.season(n, day)
            if h is None:
                bad.append({"id": s["id"], "why": "season"})
                continue
            o, c = to_min(h["open"]), to_min(h["close"])
            last = to_min(h["last_entry"]) if h["last_entry"] else c
            if n["daylight_only"]:
                rise, sset = sun_times(day, n["lat"], n["lng"])
                o, c, last = max(o, rise), min(c, sset), min(last, sset)
        if s["start"] < o or s["end"] > c or s["start"] > last:
            bad.append({"id": s["id"], "why": "outside", "open": o, "close": c, "last": last})
            continue
        room = min(last - s["start"], c - s["end"])
        if c - o < 1440 and (tight is None or room < tight["room"]):
            tight = {"id": s["id"], "room": room, "last": last, "close": c}
    return _row("hours", bad, n=len(stops), tight=tight)


def _travel(store: Store, plan: dict) -> dict:
    """앞 일정이 끝나고 다음 일정이 시작할 때까지의 틈이 도로 이동시간보다 긴가."""
    bad, total, node, t = [], 0, plan["start"]["id"], plan["start"]["t"]
    legs = 0
    for s in plan["stops"]:
        need = store.minutes(node, s["id"])
        total += need
        legs += need > 0
        if s["start"] - t < need:
            bad.append({"id": s["id"], "gap": s["start"] - t, "need": need})
        node, t = s["id"], s["end"]
    if plan["finish"]["id"]:
        need = store.minutes(node, plan["finish"]["id"])
        total += need
        legs += need > 0
        if plan["finish"]["t"] - t < need:
            bad.append({"id": plan["finish"]["id"], "gap": plan["finish"]["t"] - t, "need": need})
    return _row("travel", bad, legs=legs, total=total)


def _finish(store: Store, cond: Conditions, plan: dict) -> dict:
    """끝나는 시각(돌아갈 곳이 있으면 도착 시각)이 약속한 시각을 넘지 않는가."""
    end = plan["finish"]["t"]
    bad = [{"over": end - cond.end}] if end > cond.end else []
    return _row("finish", bad, at=end, deadline=cond.end, place=plan["finish"]["id"], room=cond.end - end)


def _ahead(stops: list[dict]) -> list[dict]:
    """아직 들르지 않은 방문. 다녀왔거나 지금 있는 곳은 조건이 바뀌어도 고칠 수 없으므로 따지지 않는다."""
    return [s for s in stops if s.get("status", "todo") == "todo"]


def _weather(store: Store, cond: Conditions, stops: list[dict]) -> dict:
    """비나 강풍이 있는 시간에 그 날씨로 가기 어려운 곳이 없는가."""
    stops = _ahead(stops)
    bad, note, wet = [], [], 0
    for s in stops:
        w = store.sky(cond.weather, cond.day, store.region_of(s["id"]))
        hours = range(s["start"] // 60, (s["end"] - 1) // 60 + 1)
        rain = any(w["rain"][h] >= store.rain_mm for h in hours if h < 24)
        wind = any(w["wind"][h] >= store.wind_ms for h in hours if h < 24)
        p = store.places.get(s["id"])
        if p and wind and p["wind_sensitive"]:
            bad.append({"id": s["id"], "why": "wind"})
        elif p and rain and p["rain"] == "bad":
            (note if s["id"] in cond.must else bad).append({"id": s["id"], "why": "rain"})
        else:
            wet += rain
    return _row("weather", bad, note, weather=cond.weather, n=len(stops), wet=wet)


def _cost(store: Store, cond: Conditions, plan: dict) -> dict:
    """입장료와 식비를 다시 더해 일정표의 합계, 예산과 맞춰 본다."""
    total = sum(store.cost(s["id"], cond.adults, cond.children, date.fromisoformat(plan["day"])) for s in plan["stops"])
    bad = []
    if total != plan["totals"]["cost"]:
        bad.append({"why": "sum", "again": total, "shown": plan["totals"]["cost"]})
    if cond.budget is not None and total > cond.budget:
        bad.append({"why": "over", "over": total - cond.budget})
    return _row("cost", bad, total=total, budget=cond.budget, adults=cond.adults, children=cond.children)


def _walking(store: Store, cond: Conditions, stops: list[dict]) -> dict:
    """많이 걷기 어렵다고 했을 때, 계단이나 비탈이 많은 곳이 없는가."""
    hard = [{"id": s["id"], "why": "steps"} for s in _ahead(stops) if s["id"] in store.places and store.places[s["id"]]["walking"] == "hard"]
    return _row("walking", [b for b in hard if b["id"] not in cond.must], [b for b in hard if b["id"] in cond.must])


def _repeat(stops: list[dict]) -> dict:
    ids = [s["id"] for s in stops]
    twice = sorted({i for i in ids if ids.count(i) > 1})
    return _row("repeat", [{"id": i} for i in twice], n=len(ids))
