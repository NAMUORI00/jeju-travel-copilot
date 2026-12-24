"""조건을 계산 문제로 옮기고, 계산 결과를 화면에 줄 일정으로 바꾼다."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from itertools import product

from .clock import sun_times
from .models import Conditions
from .planner import DINNER, LUNCH, Option, Problem, Stop, affordable, alternates, fit, in_order, must_cost, simulate, solve, why_left
from .sky import main_region
from .store import Store

BUFFER = 5  # 주차하고 걷는 시간
LEAVE = 10  # 문 닫기 전에 나올 여유
LINGER = 15  # 첫 장소 앞에서 이보다 오래 기다리게 되면 그만큼 늦게 나선다
POOL = 16  # 계산에 넣는 관광지 수
FORCED = ("rain", "indoor_only", "partly", "steps", "avoid", "kids")  # 권하지는 않지만 꼭 가겠다고 하면 넣는 까닭
CULTURE = {"museum", "gallery", "media-art"}
ROOM = 120  # 두 시간이나 비면 뒤로 미뤄 둔 곳이라도 넣는다
GREEN_WALK = {"oreum", "forest", "coast"}


@dataclass
class Outcome:
    plan: dict | None
    problem: Problem | None
    unmet: list[dict]


@dataclass
class Change:
    """앞 일정에서 무엇을 어떻게 바꾸는가."""

    old: dict | None = None  # 앞 일정. 이미 다녀온 곳은 그대로 둔다
    keep: bool = False  # 남은 방문도 되도록 덜 바꾼다
    new_wants: set[str] = field(default_factory=set)  # 이번에 새로 말한 취향
    here: str | None = None  # 지금 들러 있다고 밝힌 방문. 예정보다 오래 머물고 있으면 거기서부터 다시 짠다
    swaps: dict[str, str] = field(default_factory=dict)  # {새로 넣을 곳: 그 자리에 있던 곳}
    swap_only: bool = False  # 한 곳을 바꿔 달라는 말뿐이면 나머지 방문은 차례와 길이까지 그대로 둔다
    eating_only: bool = False  # 음식과 끼니만 말했으면, 지금 일정이 이미 거기에 맞는 한 그대로 둔다
    clock_only: bool = False  # 시계만 돌렸으면, 남은 방문을 그대로 다닐 수 있는 한 그대로 둔다
    visited: set[str] = field(default_factory=set)  # 일정표에는 없지만 이미 다녀온 곳


# 날씨 ----------------------------------------------------------------------


def blocked_hours(store: Store, cond: Conditions, place: dict) -> dict[int, str]:
    """이 장소를 찾기 어려운 시간대와 그 까닭."""
    w = store.sky(cond.weather, cond.day, place["region"])
    out = {}
    for h in range(24):
        if place["wind_sensitive"] and w["wind"][h] >= store.wind_ms:
            out[h] = "wind"
        elif place["rain"] == "bad" and w["rain"][h] >= store.rain_mm:
            out[h] = "rain"
    return out


def spoiled(store: Store, wid: str, day: date, place: dict) -> bool:
    """낮 동안 이 날씨가 이 장소를 찾기 어렵게 하는가."""
    w = store.sky(wid, day, place["region"])
    return (place["rain"] == "bad" and any(mm >= store.rain_mm for mm in w["rain"][9:19])) or (place["wind_sensitive"] and any(ms >= store.wind_ms for ms in w["wind"][9:19]))


def subtract(windows, hours) -> tuple:
    """열린 시간에서 막힌 시간대를 덜어 낸다."""
    out = []
    for o, last, c in windows:
        cur = o
        for h in sorted(hours):
            a, b = h * 60, h * 60 + 60
            if b <= cur or a >= c:
                continue
            if a > cur:
                out.append((cur, min(last, a), a))
            cur = max(cur, b)
        if cur < c:
            out.append((cur, last, c))
    return tuple(w for w in out if w[1] >= w[0])


def span_weather(store: Store, cond: Conditions, a: int, b: int, pid: str) -> dict:
    w = store.sky(cond.weather, cond.day, store.region_of(pid))
    hours = range(a // 60, min(23, max(a, b - 1) // 60) + 1)
    return {"rain": max(w["rain"][h] for h in hours), "wind": max(w["wind"][h] for h in hours), "temp": round(sum(w["temp"][h] for h in hours) / len(hours)) if w["temp"] else None}


# 후보 ----------------------------------------------------------------------


def place_value(cond: Conditions, p: dict, rel: float) -> float:
    want = set(cond.interests) - {"food"}
    tags = set(p["interests"])
    interest = min(1.0, len(want & tags) / min(2, len(want))) if want else 0.0
    pop = p["popularity"] / 5
    if cond.children:
        v = 0.25 * rel + 0.20 * interest + 0.40 * p["kids_fit"] / 3 + 0.15 * pop
    elif want:
        v = 0.40 * rel + 0.33 * interest + 0.27 * pop
    else:
        v = 0.35 * rel + 0.65 * pop  # 취향을 말하지 않았으면 많이 찾는 곳부터
    if want - {"kids"} and not want & tags:
        v *= 0.7  # 바란 것과 겹치는 데가 없는 곳
    if not cond.children and p["interests"][0] == "kids" and p["popularity"] < 4 and not want & tags:
        v *= 0.5  # 어른끼리 가면 아이를 먼저 생각하고 만든 곳은 뒤로 미룬다. 어른도 많이 찾는 곳은 그대로 둔다
    if cond.easy_walk and p["walking"] != "easy":
        v *= 0.6
    return v


def avoided(cond: Conditions, p: dict) -> bool:
    """싫다고 한 종류의 장소인가."""
    a, cat, tags = set(cond.avoid), p["category"], set(p["interests"])
    return (
        ("museum" in a and cat in CULTURE)
        or ("outdoor" in a and p["setting"] == "outdoor")
        or ("walk" in a and (cat in GREEN_WALK or p["walking"] == "hard"))
        or (bool(a & {"walk", "hiking"}) and (cat == "oreum" or "hiking" in tags))
        or ("sea" in a and cat in {"beach", "coast", "island"})
        or ("shopping" in a and cat == "market")
        or ("activity" in a and cat == "theme-park" and "activity" in tags)
    )


def misfit(cond: Conditions, p: dict) -> str | None:
    """시간과 날씨가 맞아도 이 여행자에게는 권하지 않는 까닭."""
    if cond.indoor_only and p["setting"] == "outdoor":
        return "indoor_only"
    if cond.indoor_only and p["setting"] == "mixed" and p["rain"] != "fine":
        return "partly"
    if cond.easy_walk and p["walking"] == "hard":
        return "steps"
    if avoided(cond, p):
        return "avoid"
    return "kids" if cond.children and p["kids_fit"] == 0 else None


def second_best(cond: Conditions, p: dict) -> int:
    """이름을 대지 않았다면 뒤로 미룰 곳. 1은 걷기 불편한 사람에게 걷기 힘든 구간이 있는 곳, 2는 당장 오늘내일인데 예약해야 들어가는 곳이다."""
    return 2 if p["reservation"] == "required" and (cond.day - cond.today).days <= 1 else int(cond.easy_walk and p["walking"] != "easy")


def show_of(p: dict) -> tuple[int, int] | None:
    """정각에 상영이나 해설을 시작하는 곳이면 (몇 분마다, 몇 분 먼저 들어가는지)."""
    return (p["show"]["every"], p["show"]["early"]) if p.get("show") else None


def why_not(store: Store, cond: Conditions, pid: str, node: str, t0: int, t1: int) -> tuple[str, dict] | None:
    """이 장소를 지금 조건으로 넣을 수 없다면 (까닭 부호, 값)을 돌려준다."""
    p = store.node(pid)
    closed = store.closed_reason(p, cond.day)
    if closed:
        return closed, {}
    if pid in cond.exclude:
        return "user", {}
    leg, home = store.minutes(node, pid), store.minutes(pid, cond.finish) if cond.finish else 0
    arrive, short = t0 + leg + (BUFFER if leg else 0), (min(p["minutes"][0], cond.stay.get(pid, 1440)) if pid in store.places else p["minutes"])
    probe = Option(pid, "place", 0, (short,), short, (), 0, show=show_of(p))
    first = lambda windows: fit(replace(probe, windows=tuple(windows)), arrive, short, 1440)  # noqa: E731
    windows = store.open_windows(pid, cond.day)
    s = first(windows)
    if s is None:
        dark = pid in store.places and first(store.open_windows(pid, cond.day, lit=False)) is not None
        return "dark" if dark else "hours", {}
    if s + short + home > t1:
        shut = arrive < windows[0][0] and arrive + short + home <= t1  # 문만 열려 있었으면 볼 수 있었다
        return "hours" if shut else "time", {}
    if pid in store.places:
        hours = blocked_hours(store, cond, p)
        s = first(subtract(windows, hours))
        if s is None or s + short + home > t1:
            kinds = {hours[h] for h in range(arrive // 60, min(24, t1 // 60 + 1)) if h in hours} or set(hours.values())
            return "wind" if "wind" in kinds else "rain", {}
        code = misfit(cond, p)
        if code:
            return code, {}
    cost = store.cost(pid, cond.adults, cond.children, cond.day)
    return ("budget", {"cost": cost}) if cond.budget is not None and cost > cond.budget else None


# 끼니 ----------------------------------------------------------------------


def wished(cond: Conditions, meal: str) -> list[str]:
    """그 끼니에 먹고 싶다고 한 음식. 끼니를 밝혀 말한 것이 먼저다. 흑돼지는 음식점 자료에 따로 적혀 있다."""
    return ["black-pork" if meal in cond.black_pork and x == "pork" else x for x in cond.food_at.get(meal) or cond.food]


def meals_needed(store: Store, cond: Conditions, t0: int, t1: int, done: list[dict], ahead: list[dict] = []) -> set[str]:
    """넣어야 할 끼니. ahead는 앞 일정에서 아직 들르지 않은 방문이다. 시계가 식사 때를 지나도 거기 있던 끼니는 지킨다."""
    had = {s.get("meal") for s in done}
    need = {s["meal"] for s in ahead if s["kind"] == "meal" and getattr(cond, s["meal"]) != "no"}
    if cond.lunch == "yes" or (cond.lunch == "auto" and t0 <= 810 and min(t1, LUNCH[1]) - max(t0, LUNCH[0]) >= 45):
        need.add("lunch")
    if cond.dinner == "yes" or (cond.dinner == "auto" and t1 >= 1140 and t0 <= 1140):
        need.add("dinner")
    need -= had
    for rid in cond.must:  # 가고 싶다고 한 음식점은 끼니때가 아니어도 자리를 만든다
        if rid in store.restaurants and (cond.seat.get(rid) or not need):
            need |= {cond.seat.get(rid) or ("lunch" if t0 <= 900 and "lunch" not in had else "dinner")} - had
    return need


def meal_hours(cond: Conditions, meal: str, asked: bool, sharp: bool = False) -> tuple[int, int]:
    """그 끼니를 시작할 수 있는 시간대. 먹겠다고 분명히 말했으면 넓게, 시각까지 말했으면 그 둘레로 잡는다. sharp면 말한 시각에 맞춘다."""
    if meal in cond.meal_at:
        return cond.meal_at[meal] - (0 if sharp else 15), cond.meal_at[meal] + (10 if sharp else 20)
    if asked or getattr(cond, meal) == "yes":
        return (630, 960) if meal == "lunch" else (990, 1230)
    return LUNCH if meal == "lunch" else DINNER


def edible(store: Store, cond: Conditions, rid: str, meal: str) -> bool:
    """못 먹거나 싫다고 한 음식을 내는 곳이 아닌가."""
    if cond.adults + cond.children < store.restaurants[rid].get("min_people", 1):
        return False  # 두 사람부터 주문할 수 있는 곳
    tags = set(store.restaurants[rid]["tags"])
    return not ("vegetarian" in wished(cond, meal) and "vegetarian" not in tags) and not set(cond.food_avoid) & tags


def make_options(store: Store, cond: Conditions, rel: dict[str, float], node: str, t0: int, t1: int, stay: dict[str, int], meals: set[str], sharp: bool) -> tuple[list[Option], dict[str, tuple[str, dict]], list[dict]]:
    """계산에 넣을 후보, 뺀 곳과 그 까닭, 부탁했지만 넣지 못하는 곳. stay는 앞 일정에 있던 곳과 거기서 머물던 시간이다."""
    excluded: dict[str, tuple[str, dict]] = {}
    unmet: list[dict] = []
    ranked: list[tuple[float, Option]] = []
    regions = set(cond.regions)
    rainy = [h for h in range(t0 // 60, min(24, t1 // 60 + 1)) if store.sky(cond.weather, cond.day, main_region(store, cond))["rain"][h] >= store.rain_mm]
    half_rain = len(rainy) * 2 >= max(1, t1 // 60 - t0 // 60)
    for pid, p in store.places.items():
        asked = pid in cond.must
        if (regions and p["region"] not in regions and pid not in stay or p["region"] in cond.away) and not asked:
            continue
        reason = why_not(store, cond, pid, node, t0, t1)
        forced = asked and reason and reason[0] in FORCED
        if reason and not forced:
            excluded[pid] = reason
            if asked:
                unmet.append({"id": pid, "code": reason[0], "params": reason[1]})
            continue
        value = place_value(cond, p, rel.get(pid, 0.0))
        if p["rain"] == "partial" and half_rain:
            value *= 0.65
        elif p["rain"] == "fine" and half_rain:
            value = min(1.0, value + 0.06)
        windows = tuple(store.open_windows(pid, cond.day))
        if not forced:
            windows = subtract(windows, blocked_hours(store, cond, p))
        if not asked:
            windows = tuple((o, last, c - LEAVE if c < 1440 else c) for o, last, c in windows)
        short, usual, long = p["minutes"]
        middle = (short + usual) // 2 // 5 * 5
        durations = [*{"relaxed": (min(long, usual + 20), usual, middle), "normal": (usual, middle, short), "packed": (short, middle, usual)}[cond.pace]]
        durations += [short] * asked + ([stay[pid]] if pid in stay else [])  # 앞 일정과 똑같은 일정도 후보에 들게 한다
        want = cond.stay.get(pid, 0)
        if want:  # 머물 시간을 말했으면 그만큼. 다 넣지 못할 때만 줄인다
            durations, long = [want, *(d for d in durations if d < want)], want
        opt = Option(pid, "place", value, tuple(dict.fromkeys(durations)), long, windows, store.cost(pid, cond.adults, cond.children, cond.day), usual, p["category"], "", asked, frozenset(p["interests"]), show_of(p), want, 0 if asked or pid in stay else second_best(cond, p))
        near = 0 if regions else store.minutes(node, pid) * 0.006
        ranked.append((value - near + (2 if asked or pid in stay else 0), opt))
    ranked.sort(key=lambda x: -x[0])
    options = [o for _, o in ranked[:POOL]]
    for _, o in ranked[POOL:]:
        excluded[o.id] = ("less_fit", {})
    return options + meal_options(store, cond, node, set(stay), meals, sharp), excluded, unmet


def meal_options(store: Store, cond: Conditions, node: str, keep: set[str], meals: set[str], sharp: bool = False) -> list[Option]:
    """끼니마다 갈 만한 음식점. 출발하는 곳이나 돌아갈 곳에서 가까우면 지역이 달라도 넣는다."""
    regions = set(cond.regions)
    rows = []
    for rid, r in store.restaurants.items():
        asked = rid in cond.must
        away = min(store.minutes(node, rid), store.minutes(rid, cond.finish) if cond.finish else 999)
        if rid in cond.exclude or not asked and (r["region"] in cond.away or rid not in keep and regions and r["region"] not in regions and away > 25):
            continue
        tags, base = set(r["tags"]), store.open_windows(rid, cond.day)
        kids = r["kids_fit"] / 3 if cond.children else 0.6
        cheap = 1 - min(1.0, max(0, r["adult"] - 9000) / 20000)
        for meal in meals:
            if cond.seat.get(rid, meal) != meal or not asked and not edible(store, cond, rid, meal):
                continue
            wish = set(wished(cond, meal))
            value = 0.55 * (1.0 if wish & tags else 0.4 if "black-pork" in wish and "pork" in tags else 0.15 if wish else 0.6) + 0.25 * kids + 0.20 * cheap
            a, b = meal_hours(cond, meal, asked, sharp)
            windows = tuple((max(a, o), min(b, last), c) for o, last, c in base if max(a, o) <= min(b, last))
            if windows:
                rows.append((value - away * 0.004 + 2 * (asked or rid in keep), Option(f"{rid}#{meal}", "meal", value, (r["minutes"],), r["minutes"], windows, store.cost(rid, cond.adults, cond.children, cond.day), r["minutes"], "", meal, asked)))
    rows.sort(key=lambda x: -x[0])
    return [o for meal in sorted(meals) for o in [o for _, o in rows if o.meal == meal][:9]]


# 일정 ----------------------------------------------------------------------


def _outdated(cond: Conditions, store: Store, stop: dict) -> bool:
    """먹고 싶은 음식을 새로 말했는데 앞서 고른 음식점이 맞지 않으면, 그 자리를 지킬 까닭이 없다."""
    wish = set(wished(cond, stop["meal"])) if stop["kind"] == "meal" else set()
    return bool(wish) and not wish & set(store.restaurants[stop["id"]]["tags"])


def _fed(store: Store, cond: Conditions, ahead: list[dict], meals: set[str]) -> bool:
    """남은 방문의 끼니가 지금 조건에 이미 맞는가."""
    eat = {s["meal"]: s for s in ahead if s["kind"] == "meal"}
    fine = lambda s: (s["id"] in cond.must or edible(store, cond, s["id"], s["meal"])) and s["id"] not in cond.exclude and abs(s["start"] - cond.meal_at.get(s["meal"], s["start"])) <= 5  # noqa: E731
    return eat.keys() == meals and all(map(fine, eat.values()))


def _walked(store: Store, cond: Conditions, old: dict, clock: int, here: str | None) -> list[dict]:
    """이미 다녀온 방문과 지금 있는 방문. 돌아갈 시각이 당겨졌으면 지금 있는 곳에서 그만큼 일찍 나선다."""
    done = [dict(s, status="done" if s["end"] <= clock else "now") for s in old["stops"] if s["start"] <= clock]
    ids = [s["id"] for s in done]
    if here in ids:
        done = done[: ids.index(here) + 1]
        done[-1] |= {"status": "now", "end": max(done[-1]["end"], clock)}
    if done and done[-1]["status"] == "now":
        last = done[-1]
        if last["id"] in cond.stay:  # '여기서 한 시간만 더'. 문 닫는 시각은 넘기지 않는다
            shut = max((c for _, _, c in store.open_windows(last["id"], cond.day)), default=1440)
            last["end"] = max(clock, min(last["start"] + cond.stay[last["id"]], shut))
        home = store.minutes(last["id"], cond.finish) if cond.finish else 0
        if last["end"] + home > cond.end:
            last["end"] = max(clock, (cond.end - home) // 5 * 5)
    return done


def _on_the_way(store: Store, cond: Conditions, old: dict, done: list[dict], clock: int) -> dict | None:
    """이미 길을 나섰을 다음 방문. 지금 조건에서도 갈 수 있으면 바꾸지 않고 그대로 둔다."""
    s = next((s for s in old["stops"] if s["start"] > clock), None)
    if not s or done and done[-1]["end"] > clock or clock <= s["start"] - s["leg"]["min"] - s["leg"]["buffer"]:
        return None  # 아직 앞 장소에 있거나, 지금 나서도 제때 닿는다
    home = store.minutes(s["id"], cond.finish) if cond.finish else 0
    end = min(s["start"] + cond.stay.get(s["id"], s["end"] - s["start"]), (cond.end - home) // 5 * 5)
    if s["kind"] == "meal":
        fine = getattr(cond, s["meal"]) != "no" and not _outdated(cond, store, s) and (s["id"] in cond.must or edible(store, cond, s["id"], s["meal"]))
        fine = fine and end == s["end"]
    else:
        p = store.places[s["id"]]
        bad = blocked_hours(store, cond, p).keys() & set(range(s["start"] // 60, (s["end"] - 1) // 60 + 1))
        fine = (s["id"] in cond.must or not bad and not misfit(cond, p)) and end - s["start"] >= min(p["minutes"][0], s["end"] - s["start"])
    cost = store.cost(s["id"], cond.adults, cond.children, cond.day)
    spent = sum(store.cost(d["id"], cond.adults, cond.children, cond.day) for d in done)
    poor = cond.budget is not None and cost and spent + cost > cond.budget and s["id"] not in cond.must
    return {**s, "end": end} if fine and not poor and s["id"] not in cond.exclude else None


def _in_place(store: Store, pb: Problem, ahead: list[dict], swaps: dict[str, str]) -> list[Stop] | None:
    """부탁한 곳만 바꾸고 나머지 방문은 차례를 그대로 둔 일정. 시간이 조금 모자라면 다른 한 곳에서 20분까지만 덜 머문다. 어긋나면 None."""
    options = {(o.node, o.meal): o for o in pb.options}
    new = {was: i for i, was in swaps.items()}
    rows = []
    for s in ahead:
        o = options.get((new.get(s["id"], s["id"]), s["meal"] or ""))
        if not o:
            return None
        rows.append((o, o.durations if s["id"] in new else (s["end"] - s["start"],), s["id"] not in new and s["kind"] == "place"))
    cuts = [(None, 0)] + [(k, c) for c in (5, 10, 15, 20) for k, (o, (d, *_), free) in enumerate(rows) if free and d - c >= min(store.places[o.id]["minutes"][0], d)]
    for k, c in cuts:
        for seq in product(*([(o, d - c * (i == k)) for d in ds] for i, (o, ds, _) in enumerate(rows))):
            stops = simulate(pb, list(seq))
            if stops and affordable(pb, stops):
                return stops
    return None


def _by_order(pb: Problem, order: list[tuple[str, str]], done: list[dict]) -> tuple[list[Stop], bool]:
    """부탁한 차례를 지켜 풀고, 그렇게는 다 넣을 수 없으면 차례를 풀고 다시 푼다. (일정, 차례를 지켰는지)"""
    past = {n for s in done for n in (s["id"], s["meal"]) if n}
    known = {n for o in pb.options for n in (o.node, o.meal) if n}
    ask = [(a, b) for a, b in order if a not in past and {a, b} <= known | past | {"*"}]
    late = any(b in past for _, b in ask)  # 나중에 가자고 한 곳을 이미 들렀다
    if ask and not late:
        pb.order = ask
        stops = solve(pb) or []
        got = {n for s in stops for n in (s.opt.node, s.opt.meal) if n}
        if stops and all({a, b} <= got | {"*"} for a, b in ask):
            return stops, True
        pb.order = []
    return solve(pb) or [], not ask


def _choose(pb: Problem, order: list[tuple[str, str]], done: list[dict]) -> tuple[list[Stop], bool]:
    """뒤로 미뤄 둔 곳 없이 먼저 풀고, 그러면 한 곳 더 들를 만큼 시간이 비거나 끼니를 놓칠 때만 그런 곳까지 넣어 다시 푼다."""
    every, best, bare, full = pb.options, None, set(), False
    for step in sorted({0, *(o.second for o in every)}):
        pb.options = [o for o in every if o.second <= step and (not full or not o.second or bare & o.tags)]  # 시간이 다 찼으면 채우지 못한 취향에 맞는 곳만 더 본다
        stops, kept = _by_order(pb, order, done)
        last = stops[-1] if stops else None
        spare = pb.end - last.end - (pb.store.minutes(last.opt.node, pb.finish) if pb.finish else 0) if last else pb.end - pb.start
        full = bool(stops) and kept and spare < ROOM and pb.meals <= {s.opt.meal for s in stops}
        bare = {t for t in pb.cover if not any(t in o.tags for o in pb.options)}  # 보고 싶다고 했는데 지금 후보로는 채울 수 없는 취향
        if best is None or len(bare) < len(best[4]) or bare == best[4] and not best[5] and spare < best[0]:
            best = spare, stops, kept, pb.order, bare, full
        if full and not any(o.second > step and bare & o.tags for o in every):
            break  # 무릎이 안 좋아도 바다가 보고 싶다면, 바다는 걷기 힘든 구간이 조금 있는 곳에서라도 보여 준다
    pb.options, pb.order = every, best[3]
    return best[1], best[2]


def make_plan(store: Store, cond: Conditions, rel: dict[str, float], ch: Change | None = None) -> Outcome:
    """조건에 맞는 일정을 만든다. ch가 있으면 앞 일정에서 이미 다녀온 곳은 그대로 두고, 남은 방문도 되도록 덜 바꾼다.

    먹고 싶다고 한 시각은 그대로 지켜 보고, 그러면 그 끼니나 꼭 갈 곳을 넣을 수 없을 때만 조금 앞뒤로 늘려 다시 짠다.
    """
    ch = ch or Change()
    out = _served(store, cond, rel, ch, bool(cond.meal_at))
    if cond.meal_at and (not out.plan or out.plan["no_meal"] or any(u["code"] == "clash" for u in out.unmet)):
        loose = _served(store, cond, rel, ch, False)
        score = lambda o: (len(o.plan["no_meal"]) + len(o.unmet)) if o.plan else 99  # noqa: E731
        return loose if score(loose) < score(out) else out
    return out


def _served(store: Store, cond: Conditions, rel: dict[str, float], ch: Change, sharp: bool) -> Outcome:
    """먹고 싶다는 음식을 내는 곳을 넣을 수 없으면, 까닭 없이 다른 음식점으로 바꾸지 않고 앞서 고른 음식점을 지킨다."""
    out = _make(store, cond, rel, ch, sharp)
    if not (ch.old and ch.keep and out.plan):
        return out
    eat = {s["meal"]: s["id"] for s in out.plan["stops"] if s["meal"] and s["status"] == "todo"}
    other = {m for m, i in eat.items() if wished(cond, m) and i not in cond.must and not {*wished(cond, m)} & {*store.restaurants[i]["tags"]}}
    if not other & {s["meal"] for s in ch.old["stops"] if s["id"] not in eat.values()}:
        return out
    return _make(store, cond.model_copy(update={"food": [], "food_at": {m: cond.food_at.get(m) or cond.food for m in ("lunch", "dinner") if m not in other}}), rel, ch, sharp)


def _make(store: Store, cond: Conditions, rel: dict[str, float], ch: Change, sharp: bool) -> Outcome:
    old, keep = ch.old, ch.keep
    clock = cond.now if cond.day == cond.today else 0  # 여행하는 날이 오늘이 아니면 시계는 뜻이 없다
    done: list[dict] = []
    if old and old["day"] == cond.day.isoformat() and clock > old["start"]["t"]:
        done = _walked(store, cond, old, clock, ch.here)
        going = _on_the_way(store, cond, old, done, clock) if keep and not ch.here else None
        done += [going] if going else []
    if done:
        t0, node, start = max(clock, done[-1]["end"]), done[-1]["id"], old["start"]
    else:
        t0, node, start = max(cond.start, clock), cond.start_place, {"t": max(cond.start, clock), "id": cond.start_place}
    t1, seen = cond.end, {s["id"] for s in done}
    left = [s for s in old["stops"] if s["id"] not in seen] if old and keep else []
    far = lambda i, kind: store.region_of(i) in cond.away or kind == "place" and cond.regions and store.region_of(i) not in cond.regions  # noqa: E731
    ahead = [s for s in left if not _outdated(cond, store, s) and (s["id"] in cond.must or not far(s["id"], s["kind"]))]
    prior = {s["id"]: s["start"] for s in ahead}
    prior |= {new: s["start"] for new, was in ch.swaps.items() for s in (old or {"stops": []})["stops"] if s["id"] == was}

    spent = sum(store.cost(i, cond.adults, cond.children, cond.day) for i in seen)
    purse = None if cond.budget is None else max(0, cond.budget - spent)
    todo = cond.model_copy(update={"exclude": [*cond.exclude, *seen, *ch.visited], "must": [m for m in cond.must if m not in seen], "budget": purse})
    meals = meals_needed(store, todo, t0, t1, done, ahead)
    options, excluded, unmet = make_options(store, todo, rel, node, t0, t1, {s["id"]: s["end"] - s["start"] for s in ahead}, meals, sharp)
    had = {t for s in done if s["kind"] == "place" for t in store.places[s["id"]]["interests"]}
    cover = {t: 55.0 if t in ch.new_wants else 22.0 for t in cond.interests if t not in ("kids", "food") and t not in had}
    limit = None if purse is None else max(purse, must_cost(options))
    pb = Problem(store, todo, t0, t1, node, cond.finish, options, meals, BUFFER + (5 if cond.pace == "relaxed" else 0), limit, bool(done), prior, cover, cond.meal_at)
    stops, kept = [], True
    if t1 > t0:
        still = ch.swap_only or ahead == left and (ch.clock_only or ch.eating_only and _fed(store, cond, left, meals))
        stops = (_in_place(store, pb, left, ch.swaps) if still and left else None) or []
        kept = bool(stops) and in_order(cond.order, [s.opt for s in stops])
        if not kept:
            stops, kept = _choose(pb, cond.order, done)
    placed = lambda: {s.opt.node for s in stops}  # noqa: E731
    lost = {m for m in todo.must if m not in placed()}
    if limit is not None and lost & {o.node for o in options}:
        # 끝내 넣지 못한 곳의 몫으로 떼어 둔 돈을 풀고 다시 고른다
        pb.options = [o for o in options if o.node not in lost]
        pb.limit = max(purse, must_cost(pb.options))
        stops, kept = _choose(pb, cond.order, done)
    if not stops and not done:
        return Outcome(None, pb, unmet)
    unmet += [{"id": m, "code": "clash", "params": {}} for m in todo.must if m not in placed() | {u["id"] for u in unmet}]
    if not done and stops[0].wait >= LINGER:
        start = {**start, "t": start["t"] + stops[0].wait // 5 * 5, "since": start["t"]}
        stops[0] = replace(stops[0], wait=stops[0].wait % 5)
    plan = to_json(store, cond, pb, done, stops, start, old if keep else None)
    plan["excluded"] = excluded_rows(store, rel, excluded, pb, stops, plan)
    plan["unmet"], plan["no_meal"], plan["no_order"] = unmet, missed_meals(store, pb, stops), not kept
    plan["short"] = [{"id": s.opt.node, "want": s.opt.want, "got": s.end - s.start} for s in stops if s.opt.want and s.end - s.start < s.opt.want]
    return Outcome(plan, pb, unmet)


def missed_meals(store: Store, pb: Problem, stops: list[Stop]) -> list[dict]:
    """먹을 때가 되었거나 먹겠다고 했는데 넣지 못한 끼니와 그 까닭."""
    rows = []
    for meal in sorted(pb.meals - {s.opt.meal for s in stops}, reverse=True):
        choices = [o for o in pb.options if o.meal == meal]
        if choices:
            code = "budget" if "budget" in {why_left(pb, stops, o) for o in choices} else "time"
        else:
            plain = pb.cond.model_copy(update={"food": [], "food_at": {}, "food_avoid": []})
            code = "food" if meal_options(store, plain, pb.node, set(), {meal}) else "time"
        rows.append({"meal": meal, "code": code, "at": pb.table.get(meal)})
    return rows


def reasons(store: Store, cond: Conditions, stop: Stop, a: int, b: int) -> list[str]:
    pid = stop.opt.node
    out = []
    if pid in cond.must:
        out.append("asked")
    if stop.opt.kind == "meal":
        r = store.restaurants[pid]
        if set(wished(cond, stop.opt.meal)) & set(r["tags"]):
            out.append("food")
        if cond.children and r["kids_fit"] == 3:
            out.append("kids_food")
        return out + ["near"] * (0 < stop.leg <= 12)
    p = store.places[pid]
    w = span_weather(store, cond, a, b, pid)
    if w["rain"] >= store.rain_mm and p["rain"] == "fine":
        out.append("rain_ok")
    elif w["wind"] >= store.wind_ms and not p["wind_sensitive"]:
        out.append("wind_ok")
    elif p["setting"] == "outdoor" and store.sky(cond.weather, cond.day, p["region"])["rain"][min(23, b // 60 + 1)] >= store.rain_mm > w["rain"]:
        out.append("before_rain")
    if cond.easy_walk and p["walking"] == "easy":
        out.append("easy_walk")
    if cond.children and p["kids_fit"] >= 2:
        out.append("kids")
    out += [f"interest:{t}" for t in cond.interests if t in p["interests"] and t != "kids"][:2]
    if stop.leg and stop.leg <= 12:
        out.append("near")
    if len(out) < 2 and p["popularity"] >= 5:
        out.append("popular")
    return out[:3]


def to_json(store: Store, cond: Conditions, pb: Problem, done: list[dict], stops: list[Stop], start: dict, old: dict | None) -> dict:
    rows = [refresh(store, cond, s) for s in done]
    alts = alternates(pb, stops) if stops else {}
    node = pb.node
    for s in stops:
        pid = s.opt.node
        rows.append({
            "id": pid, "kind": s.opt.kind, "meal": s.opt.meal or None, "status": "todo",
            "start": s.start, "end": s.end, "cost": s.opt.cost,
            "leg": {"from": node, "min": s.leg, "km": store.km(node, pid), "buffer": pb.buffer if s.leg else 0, "wait": s.wait},
            "weather": span_weather(store, cond, s.start, s.end, pid), "why": reasons(store, cond, s, s.start, s.end), "alts": alts.get(pid, []),
        })
        node = pid
    used = {r["id"] for r in rows}
    for r in rows:
        r["alts"] = [a for a in r["alts"] if a["id"] not in used]
    last = rows[-1]
    home = store.minutes(last["id"], cond.finish) if cond.finish else 0
    finish_t = last["end"] + home
    travel = sum(r["leg"]["min"] for r in rows) + home
    km = sum(r["leg"]["km"] for r in rows) + (store.km(last["id"], cond.finish) if cond.finish else 0)
    plan = {
        "day": cond.day.isoformat(), "start": start, "stops": rows,
        "finish": {"t": finish_t, "id": cond.finish, "min": home, "km": store.km(last["id"], cond.finish) if cond.finish else 0},
        "deadline": cond.end,
        "totals": {
            "travel": travel, "km": round(km, 1), "visit": sum(r["end"] - r["start"] for r in rows),
            "tickets": sum(r["cost"] for r in rows if r["kind"] == "place"), "meals": sum(r["cost"] for r in rows if r["kind"] == "meal"),
            "slack": cond.end - finish_t,
        },
        "sunset": sun_times(cond.day)[1], "weather": cond.weather, "late": max(0, finish_t - cond.end),
    }
    plan["totals"]["cost"] = plan["totals"]["tickets"] + plan["totals"]["meals"]
    plan["over"] = max(0, plan["totals"]["cost"] - cond.budget) if cond.budget is not None else 0
    plan["diff"] = compare(old, plan) if old else None
    if plan["diff"]:
        for r in rows:
            r["change"] = plan["diff"]["by_id"].get(r["id"])
    return plan


def refresh(store: Store, cond: Conditions, stop: dict) -> dict:
    """앞 일정에서 가져온 방문의 날씨와 비용을 지금 조건으로 다시 셈한다. 날씨가 바뀌었으면 날씨 때문에 골랐다는 까닭은 지운다."""
    w = span_weather(store, cond, stop["start"], stop["end"], stop["id"])
    stale = {"before_rain"} | (set() if w["rain"] >= store.rain_mm else {"rain_ok"}) | (set() if w["wind"] >= store.wind_ms else {"wind_ok"})
    why = [c for c in stop["why"] if c not in stale]
    if stop["id"] in cond.must and "asked" not in why:
        why = ["asked", *why][:3]
    return {**stop, "weather": w, "why": why, "cost": store.cost(stop["id"], cond.adults, cond.children, cond.day)}


def touched(plan: dict) -> bool:
    """앞 일정과 달라진 것이 있는가."""
    d = plan["diff"]
    return bool(d["added"] or d["removed"] or d["moved"])


def compare(old: dict, new: dict) -> dict:
    """앞 일정과 견주어 그대로 둔 곳, 시각만 바뀐 곳, 새로 넣은 곳, 뺀 곳을 가린다."""
    before = {s["id"]: s for s in old["stops"]}
    after = {s["id"]: s for s in new["stops"]}
    removed = [s for i, s in before.items() if i not in after]
    by_id: dict[str, dict] = {}
    pool = list(removed)
    for i, s in after.items():
        if i in before:
            o = before[i]
            same = o["start"] == s["start"] and o["end"] == s["end"]
            by_id[i] = {"kind": "same"} if same else {"kind": "moved", "from": [o["start"], o["end"]]}
        else:
            twin = min((r for r in pool if r["kind"] == s["kind"]), key=lambda r: abs(r["start"] - s["start"]), default=None)
            if twin:
                pool.remove(twin)
            by_id[i] = {"kind": "new", "instead_of": twin["id"] if twin else None}
    return {
        "by_id": by_id, "removed": [r["id"] for r in removed],
        "added": [i for i, d in by_id.items() if d["kind"] == "new"], "moved": [i for i, d in by_id.items() if d["kind"] == "moved"],
        "same": [i for i, d in by_id.items() if d["kind"] == "same"],
    }


def excluded_rows(store: Store, rel: dict, excluded: dict, pb: Problem, stops: list[Stop], plan: dict) -> list[dict]:
    """빠진 곳과 그 까닭. 떠올리기 쉬운 곳, 그 가운데서도 못 가는 까닭이 있는 곳을 앞에 둔다."""
    used = {s["id"] for s in plan["stops"]}
    rows = []
    for pid, (code, params) in excluded.items():
        if pid in used or pid not in store.places or code == "user":
            continue
        p = store.places[pid]
        weight = p["popularity"] + 3 * rel.get(pid, 0) + (0 if code == "less_fit" else 2)
        rows.append((weight, {"id": pid, "code": code, "params": params}))
    for o in pb.options:
        if o.kind == "place" and o.id not in used:
            rows.append((store.places[o.id]["popularity"] + 3 * rel.get(o.id, 0) - 1, {"id": o.id, "code": why_left(pb, stops, o), "params": {}}))
    rows.sort(key=lambda x: -x[0])
    return [r for _, r in rows]
