"""읽은 것을 여행 조건에 반영한다.

understand.py가 말에서 읽은 변경을 지금 조건에 합쳐 새 조건을 만들고, 앞 일정 가운데 무엇을 지킬지 정한다. 문장은 쓰지 않는다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .clock import ceil_grid
from .models import Conditions
from .store import REGIONS, Store
from .trip import Change, spoiled
from .understand import AVOID_OF, Parsed

KEEP_IN_NEW_TRIP = ("adults", "children", "budget", "food_avoid")  # 새 여행을 시작해도 이어지는 조건
EATING = {"food", "food_at", "food_avoid", "lunch", "dinner", "meal_at"}
MOST = 30  # 한 번에 셈하는 어른과 아이의 가장 큰 수(Conditions와 같다)


@dataclass
class Revision:
    """한마디를 반영한 결과."""

    cond: Conditions
    renew: bool = False  # 앞 일정과 이어지지 않는 새 여행인가
    change: Change = field(default_factory=Change)  # 일정 계산에 줄 앞 일정과 그 쓰임
    asked: dict[str, str] = field(default_factory=dict)  # 이름을 대고 부탁한 곳과 그 일: add, keep, remove, swap, stay, order
    fixed: list[tuple[str, str]] = field(default_factory=list)  # 이미 다녀왔거나(done) 지금 들러 있어(now) 바꾸지 않은 곳
    same: bool = False  # 조건이 앞과 같아 다시 계산할 것이 없는가


def default_end(start: int) -> int:
    """끝나는 시각을 말하지 않았을 때 가정하는 값."""
    return 1080 if start < 900 else 1260


LATE = 1020  # 이 시각이 지나면 오늘보다 내일 일정을 짜는 것으로 본다


def fresh(today: date, now: int, lang: str = "ko", weather: str = "forecast") -> Conditions:
    """아무것도 말하지 않았을 때의 조건. 이른 아침이면 9시부터, 저녁이면 내일 하루로 잡는다."""
    if now >= LATE:
        return Conditions(lang=lang, today=today, day=today + timedelta(1), now=now, start=540, end=default_end(540), weather=weather)
    start = max(540, ceil_grid(now))
    if start != now:
        return Conditions(lang=lang, today=today, day=today, now=now, start=start, end=default_end(start), weather=weather)
    return Conditions(lang=lang, today=today, day=today, now=now, start=now, end=default_end(now), weather=weather)


def revise(store: Store, old: Conditions, plan: dict | None, past: list[dict], p: Parsed) -> Revision:
    """읽은 것을 조건에 반영한다. plan은 지금 일정, past는 앞서 보인 일정들이다."""
    renew = bool(plan) and (p.fresh or p.intent == "plan" and not p.replan)
    going = None if renew else plan
    _food_for_place(store, p, going)
    f = dict(p.fields)
    clock = f.get("now", old.now) if old.day == old.today else 0
    begun = bool(plan) and clock > plan["start"]["t"]
    walked = {s["id"]: "done" if s["end"] <= clock else "now" for s in plan["stops"] if s["start"] <= clock} if begun else {}
    stops = {s["id"]: s for s in going["stops"]} if going else {}

    here = early = None
    if f.get("start_place") in stops:
        if begun:  # '4시인데 아직 수족관이야'의 수족관은 새 출발지가 아니라 지금 들러 있는 곳이다
            here, ids = f.pop("start_place"), list(stops)
            walked = {i: "done" for i in ids[: ids.index(here)]} | {here: "now"}
        else:
            early = f["start_place"]
    elsewhere = begun and "start_place" in f  # 길을 나선 뒤에 일정에 없는 곳에 와 있다

    base = _base(old, p) if renew else old
    data, said = base.model_dump(), set(base.said)
    if f.get("start_place") not in (None, "airport", early) and "regions" not in f and (renew or not begun and "regions" not in said):
        f["regions"] = [store.region_of(f["start_place"])]  # 어디로 갈지 말하지 않았으면 떠나는 곳 둘레를 돈다
        p.guessed.add("regions")
    _tastes(data, f, p, bool(going))
    data.update({k: v for k, v in f.items() if k in Conditions.model_fields and k not in ("finish", "said", "order")})
    said |= (f.keys() & Conditions.model_fields.keys()) - p.guessed
    _settle_times(data, said, f, p, base, bool(going))
    _settle_places(store, data, said, f, p, base, bool(going))
    data["away"] = [r for r in dict.fromkeys([*data["away"], *p.away]) if "regions" not in f or f["regions"] and r not in f["regions"]]  # 다시 가겠다고 하면 푼다
    if data["day"] != old.day:
        _another_day(store, data, said, f, p, old)

    rev = Revision(old, renew)
    swaps = _edits(store, data, p, f, stops, walked if going else {}, past, rev)
    if early:
        _want(data, early)
        data["order"] = _reorder(data["order"], [(early, "*")])
    if data["weather"] != old.weather:
        # 맑을 때 부탁한 야외는 비가 오면 다시 정한다. 이번에 함께 부탁한 곳은 그대로 둔다
        data["must"] = [m for m in data["must"] if m in rev.asked or m not in store.places or not spoiled(store, data["weather"], data["day"], store.places[m])]
    data["said"], data["lang"] = sorted(said), p.lang
    cond = rev.cond = Conditions.model_validate(data)

    going_on = plan if plan and cond.day == old.day and not p.fresh and not elsewhere else None
    keep = bool(going and going_on) and not p.other and (set(cond.regions) == set(old.regions) or bool(p.away))
    rev.change = Change(
        old=going_on, keep=keep, here=here, swaps=swaps, visited=set() if going_on or p.fresh else set(walked),
        new_wants=set(cond.interests) - set(old.interests) if keep else set(),
        swap_only=bool(swaps) and len(p.edits) == 1 and not p.fields and not p.extend,
        eating_only=bool(p.fields) and p.fields.keys() <= EATING and not p.edits and not p.extend,
        clock_only=p.fields.keys() == {"now"} and not here and not p.edits and not p.extend,
    )
    rev.same = bool(going) and not p.other and not p.fields.get("thrifty") and not here and _gist(store, cond, stops) == _gist(store, old, stops)
    return rev


def _food_for_place(store: Store, p: Parsed, plan: dict | None) -> None:
    """식당을 바꿔 달라면서 음식도 말했으면 그 음식을 내는 곳을 찾는다. 아무 데로나 바꾸면 '흑돼지집으로 바꿔 줘'에 국숫집이 나온다."""
    stops = {s["id"]: s for s in plan["stops"] if s["kind"] == "meal"} if plan else {}
    for e in [e for e in p.edits if e["op"] == "swap" and not e.get("to") and e["id"] in stops]:
        meal = stops[e["id"]]["meal"]
        wish = p.fields.get("food_at", {}).get(meal) or p.fields.get("food", [])
        tags = {"black-pork" if x == "pork" and meal in p.black else x for x in wish}
        serves = lambda i: i in store.restaurants and bool(tags & {*store.restaurants[i]["tags"]})  # noqa: E731
        if tags and not (serves(e["id"]) and any(serves(a["id"]) for a in stops[e["id"]]["alts"])):  # 지금도 그 음식을 내는 곳이면 '다른 해산물집으로'라는 말이다
            p.edits.remove(e)
            p.fields.setdefault("food_at", {})[meal] = wish
            p.fields[meal] = "yes"


def _base(old: Conditions, p: Parsed) -> Conditions:
    """새 여행을 시작할 때의 조건. 함께 가는 사람과 예산과 못 먹는 음식은 이어 간다."""
    if p.fresh and p.fields:  # '동부로 바꿔서 처음부터 다시 짜 줘'는 그것만 바꾸고 다른 조건은 지키라는 말이다
        update = {"lang": p.lang, "must": [], "exclude": [], "order": [], "seat": {}, "stay": {}}
        if {"adults", "children"} & p.fields.keys():
            update["easy_walk"] = False
            if not p.fields.get("children"):  # '처음부터 다시 짜 줘, 내일 혼자'의 새 일행에는 아이가 없다
                update |= {"children": 0, "interests": [t for t in old.interests if t != "kids"]}
        base = old.model_copy(update=update)
        base.said = [k for k in old.said if k not in update]
        return base
    keep = [*KEEP_IN_NEW_TRIP] + ["easy_walk"] * (not {"adults", "children"} & p.fields.keys())
    base = fresh(old.today, old.now, p.lang, old.weather).model_copy(update={k: getattr(old, k) for k in keep})
    base.said = [k for k in old.said if k in (*keep, "weather", "now")]
    if p.fresh and "day" in old.said and old.day != base.day:  # 날짜까지 물리자는 말은 아니다
        base = base.model_copy(update={"day": old.day, "start": 540, "end": default_end(540)})
        base.said = [*base.said, "day"]
    return base


def _gist(store: Store, cond: Conditions, stops: dict) -> dict:
    """일정을 바꿀 만한 조건만. 이미 일정에 있는 곳을 꼭 가겠다거나, 들르지 않는 지역에 가지 않겠다는 말은 일정을 바꾸지 않는다."""
    same = {"must": set(cond.must) - stops.keys(), "exclude": set(cond.exclude), "regions": set(cond.regions), "away": set(cond.away) & {store.region_of(i) for i in stops}}
    return cond.model_dump(exclude={"lang", "said"}) | same


# 취향과 음식 ---------------------------------------------------------------


def _tastes(data: dict, f: dict, p: Parsed, going: bool) -> None:
    """이어 말한 취향과 못 먹는 음식은 앞의 것에 보태고, 새 말과 어긋나는 옛것은 지운다. f를 고쳐 둔다."""
    typed = {k for k in f if p.source.get(k) != "screen"}
    for k in {"adults", "children"} & typed:
        if f[k] > MOST:
            f[k] = MOST
            p.notes.append("crowd")
    likes, hates, wants, bans = f.get("interests", []), f.get("avoid", []), [*f.get("food", []), *(x for v in f.get("food_at", {}).values() for x in v)], f.get("food_avoid", [])
    told = {m for m, v in f.get("food_at", {}).items() if "pork" in v} | ({"lunch", "dinner"} if "pork" in f.get("food", []) else set())
    data["black_pork"] = [m for m in ("lunch", "dinner") if m in p.black or m in data["black_pork"] and m not in told]
    if going:
        for key in ("interests", "avoid", "food_avoid"):
            if key in typed and not (key == "interests" and (p.focus or p.replan)):
                f[key] = [*data[key], *(x for x in f[key] if x not in data[key])]
        if "interests" in typed and "kids" in data["interests"] and "kids" not in f["interests"] and f.get("children", data["children"]):
            f["interests"] = ["kids", *f["interests"]]
    f["interests"] = [i for i in f.get("interests", data["interests"]) if AVOID_OF.get(i) not in hates]
    f["avoid"] = [a for a in f.get("avoid", data["avoid"]) if a in hates or a not in {AVOID_OF.get(i) for i in likes}]
    f["food_avoid"] = [x for x in f.get("food_avoid", data["food_avoid"]) if x in bans or x not in wants]
    if "food" in f and "food_at" not in f:
        data["food_at"] = {}  # 끼니를 밝히지 않고 새로 말한 음식이 앞의 말을 대신한다
    f["food"] = [x for x in f.get("food", data["food"]) if x in wants or x not in bans]
    for key in ("food_at", "meal_at", "stay"):
        f[key] = data[key] | f.get(key, {})
    f["food_at"] = {m: v for m, v in ((m, [x for x in v if x in wants or x not in bans]) for m, v in f["food_at"].items()) if v and f.get(m) != "no"}
    f["meal_at"] = {m: t for m, t in f["meal_at"].items() if f.get(m) != "no"}
    if f.get("budget", 0) is None and "thrifty" not in f:
        f["thrifty"] = False
    for k in [k for k in ("interests", "avoid", "food_avoid", "food", "food_at", "meal_at", "stay") if k not in p.fields]:
        data[k] = f.pop(k)  # 이번에 말하지 않은 항목은 '직접 말한 것'으로 적지 않는다


# 시각과 장소 ---------------------------------------------------------------


def _settle_times(data: dict, said: set[str], f: dict, p: Parsed, base: Conditions, going: bool) -> None:
    """날짜, 시작, 끝이 서로 어긋나지 않게 맞춘다."""
    today = data["today"]
    if "now" in f and "start" not in f and not going:
        data["start"] = f["now"]
    if data["day"] != base.day and "start" not in f and not ("start" in said and today not in (data["day"], base.day)):
        data["start"] = 540 if data["day"] != today else data["now"]
    if data["day"] == today and "start" in f and data["start"] < data["now"] and not {"now", "day"} & f.keys():
        data["day"] = today + timedelta(1)  # 이미 지난 시각에 출발하자고 했으면 내일로 본다
        p.notes.append("tomorrow")
    if data["day"] == today and not going and "end" in f and data["end"] - max(data["start"], data["now"]) < 60 and data["end"] >= 600 and data["now"] >= 720 and not {"now", "day", "start"} & said:
        data["day"], data["start"] = today + timedelta(1), 540  # 마치는 시각이 이미 지났으면 내일로 본다
        p.notes.append("tomorrow")
    begin = max(data["start"], data["now"] if data["day"] == today else 0)
    if not going and "start" in f and "end" not in f and data["end"] <= begin:
        said.discard("end")  # 일정을 짜지 못한 앞의 말에 있던 끝 시각이다
    if p.extend:
        data["end"] = min(1430, max(begin, data["end"] + p.extend))
        said.add("end")
    elif "end" not in said:
        last = max(default_end(begin), data["meal_at"].get("dinner", 1140) + 90 if data["dinner"] == "yes" else 0)
        if not going or {"start", "day"} & f.keys() or data["end"] - begin < 60 or data["end"] < last and "dinner" in f:
            data["end"] = min(1410, last) if begin < 1230 else 1410


def _settle_places(store: Store, data: dict, said: set[str], f: dict, p: Parsed, base: Conditions, going: bool) -> None:
    """지역만 말했으면 그 지역 중심에서 출발하는 것으로 두고, 돌아갈 곳을 맞춘다."""
    named = any(m.role == "area" for m in p.mentions)  # 어느 지역으로 갈지 말했다. '서쪽만 빼고'라고만 했으면 떠나는 곳은 그대로다
    if f.get("regions") and "start_place" not in said and (named or not p.away):
        if not going or store.region_of(data["start_place"]) not in f["regions"]:
            data["start_place"] = REGIONS[f["regions"][0]]["hub"]
    if "finish" in f:
        data["finish"] = data["start_place"] if f["finish"] == "start" else f["finish"]
    elif base.finish and base.finish == base.start_place:
        data["finish"] = data["start_place"]


def _another_day(store: Store, data: dict, said: set[str], f: dict, p: Parsed, old: Conditions) -> None:
    """날이 바뀌면 그날의 날씨와, 들러 있던 곳에서 떠난다는 말은 이어지지 않는다."""
    if "weather" not in f and data["weather"] != "forecast" and p.source.get("day") != "screen":
        data["weather"] = "forecast"
        said.discard("weather")
        p.notes.append("sky")
    if "start_place" not in f and data["start_place"] in (store.places | store.restaurants):
        town = REGIONS[(data["regions"] or [store.region_of(data["start_place"])])[0]]["hub"]
        if data["finish"] == data["start_place"]:
            data["finish"] = town
        data["start_place"] = town
        said.discard("start_place")


# 들를 곳 --------------------------------------------------------------------


def _edits(store: Store, data: dict, p: Parsed, f: dict, stops: dict, walked: dict[str, str], past: list[dict], rev: Revision) -> dict[str, str]:
    """넣기, 빼기, 바꾸기, 머물 시간, 차례를 '꼭 갈 곳'과 '뺄 곳'으로 옮긴다. 바꿔 넣을 곳은 {새 곳: 있던 곳}으로 돌려준다."""
    asked, swaps = rev.asked, {}
    for e in p.edits:
        op, pid, to = e["op"], e["id"], e.get("to")
        if op != "add" and pid in walked:
            rev.fixed.append((pid, walked[pid]))  # 이미 지나온 방문은 고칠 수 없다. 바꿔 넣을 곳을 말했으면 그곳만 넣는다
            if not to:
                continue
            op, pid = "add", to
        stop = stops.get(pid)
        if op == "add":
            asked[pid] = "keep" if stop else "add"
            _want(data, pid)
            _seat(store, data, pid, e.get("meal"), past)
            continue
        if op == "swap" and not stop:  # 일정에 없는 곳을 다른 곳으로 바꿔 달라면, 그곳은 앞으로 넣지 않고 새 곳만 넣는다
            _drop(data, pid)
            asked[pid] = "remove"
            if to:
                asked[to] = "keep" if to in stops else "add"
                _want(data, to)
                _seat(store, data, to, e.get("meal"), past)
            continue
        asked[pid] = op
        _drop(data, pid)
        if op == "remove" and stop and stop["kind"] == "meal" and not e.get("town"):  # 동네를 빼 달라는 말이면 끼니는 다른 데서 먹는다
            data[stop["meal"]] = "no"
        for i in store.of_kind(e["unlike"]) if e.get("unlike") else []:
            if i not in stops:
                _drop(data, i)
        if op == "swap":
            free = [a["id"] for a in (stop or {"alts": []})["alts"] if a["id"] not in data["exclude"]]
            liked = {*data["food_at"].get(stop["meal"], data["food"])} if stop and stop["kind"] == "meal" else set()
            new = to or next((i for i in free if i in store.restaurants and liked & {*store.restaurants[i]["tags"]}), next(iter(free), None))
            if new:
                asked[new], swaps[new] = "swap", pid
            if to:
                _want(data, to)
                _seat(store, data, to, e.get("meal") or (stop["meal"] if stop and stop["kind"] == "meal" else None), past)
    wanted = {i for i, op in asked.items() if op in ("add", "keep")} | swaps.keys()
    for i in dict.fromkeys([*p.refused, *p.been]):
        if i in walked:
            rev.fixed.append((i, walked[i]))
        elif i not in wanted:
            _drop(data, i)
            asked.setdefault(i, "remove")
    order = f.get("order", [])
    data["order"] = _reorder(data["order"], order)
    for i in dict.fromkeys([*p.fields.get("stay", {}), *(x for pair in order for x in pair)]):
        if i in stops:
            if i not in walked:
                _want(data, i)
            if asked.get(i, "keep") == "keep":
                asked[i] = "stay" if i in p.fields.get("stay", {}) else "order"
    return swaps


def _drop(data: dict, pid: str) -> None:
    data["must"] = [m for m in data["must"] if m != pid]
    data["seat"], data["stay"] = ({k: v for k, v in data[key].items() if k != pid} for key in ("seat", "stay"))
    data["order"] = [pair for pair in data["order"] if pid not in pair]
    if pid not in data["exclude"]:
        data["exclude"] = [*data["exclude"], pid]


def _want(data: dict, pid: str) -> None:
    data["exclude"] = [x for x in data["exclude"] if x != pid]
    if pid not in data["must"]:
        data["must"] = [*data["must"], pid]


def _seat(store: Store, data: dict, pid: str, meal: str | None, past: list[dict]) -> None:
    """바꿔 넣거나 끼니를 밝혀 말한 음식점은 그 끼니에, 뺐던 음식점은 있던 끼니에 넣고 그 끼니를 되살린다."""
    if pid not in store.restaurants:
        return
    before = next((s["meal"] for x in reversed(past) for s in x["stops"] if s["id"] == pid), None)
    if meal:
        data["seat"] = data["seat"] | {pid: meal}
    data |= {m: "auto" for m in ("lunch", "dinner") if data[m] == "no" and (meal or before) in (m, None)}


def _reorder(old: list, new: list) -> list:
    """새로 부탁한 차례와 어긋나는 옛 차례를 지운다. 같은 곳이 들었거나, 둘 다 맨 앞이나 맨 끝을 두고 한 말이면 새것이 맞다."""
    clash = lambda a, b: bool(({*a} & {*b}) - {"*"}) or a[0] == b[0] == "*" or a[1] == b[1] == "*"  # noqa: E731
    return [tuple(x) for x in old if not any(clash(x, n) for n in new)] + [tuple(n) for n in new]
