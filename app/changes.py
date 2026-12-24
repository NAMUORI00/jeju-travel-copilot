"""고친 일정을 설명하는 문장. 무엇이 왜 바뀌었는지, 들어주지 못한 것은 무엇인지를 앞뒤 일정을 견준 결과 그대로 말한다."""

from __future__ import annotations

from .clock import hhmm
from .models import Conditions
from .narrate import cost_line, finish_line, start_line
from .revise import MOST, Revision
from .sky import mood
from .store import REGIONS, Store
from .trip import touched, wished
from .understand import Parsed
from .wording import FOOD, INTEREST, MEAL, at, josa, listing, pick, span, won

AS_ASKED = ("말씀하신 대로", "As you asked,", "按您的要求，")
WEATHER_TURNED = {
    "rain": ("비가 와서", "Because of the rain,", "因为下雨，"), "rain-pm": ("오후에 비가 와서", "Because it will rain in the afternoon,", "因为下午有雨，"),
    "wind": ("바람이 강해서", "Because of the strong wind,", "因为风大，"), "clear": ("날씨가 개어서", "Now that the sky has cleared,", "天气放晴，"), "cloudy": ("비가 그쳐서", "Now that the rain has stopped,", "雨停了，"),
}
TO_FIT = ("그에 맞춰", "To make that fit,", "为此，")
IN_ITS_PLACE = ("빈 시간에", "In the free time,", "空出的时间")
FREED = ("빈 시간에 맞춰", "To use the free time,", "利用空出的时间，")
CALMED = ("바람이 잦아들어", "Now that the wind has eased,", "风小了，")
PACE = {"relaxed": ("더 여유롭게 다니시도록", "For a slower pace,", "为了更轻松，"), "packed": ("더 많이 보시도록", "To fit in more,", "为了多看一些，"), "normal": ("보통 속도에 맞춰", "For a normal pace,", "按正常节奏，")}


def _names(store: Store, ids, lang: str) -> str:
    return listing((store.name(i, lang) for i in ids), lang)


def _front(head: str, text: str, lang: str) -> str:
    """까닭이나 '말씀하신 대로'를 문장 머리에 얹는다."""
    if not head:
        return text
    if lang == "en" and text.startswith(("You ", "Only ", "The ", "Both ")):
        text = text[0].lower() + text[1:]
    return head + ("" if lang == "zh" else " ") + text


def once(lines: list[str], lang: str) -> list[str]:
    """'말씀하신 대로'는 한 답에서 처음 한 번만 쓴다."""
    head, seen, out = pick(AS_ASKED, lang), False, []
    for x in lines:
        if x.startswith(head) and seen:
            x = x[len(head) :].strip()
            x = x[0].upper() + x[1:]
        seen = seen or x.startswith(head)
        out.append(x)
    return out


def tell(store: Store, a: Conditions, b: Conditions, plan: dict, p: Parsed, rev: Revision, lang: str, said: bool) -> list[str]:
    """조건이 a에서 b로 바뀌어 고친 일정을 말하는 문장. 부탁한 일에 대한 답이 먼저고, 그 때문에 따라 바뀐 것이 뒤에 온다.

    said는 들어주지 못한 것 따위를 앞에서 이미 말했다는 뜻이다.
    """
    moved, asked = touched(plan), rev.asked
    meals, told = meal_lines(store, b, plan, p, rev.change.old, lang)
    out, keep = [*meals, *order_lines(store, plan, p, lang)], keep_lines(store, plan, asked, lang)
    if not plan["no_order"]:  # 차례를 말하며 새로 넣은 곳은 그 문장에서 이미 말했다
        told |= {i for pair in p.fields.get("order", []) for i in pair} & {*plan["diff"]["added"]}
    if a.start_place != b.start_place and "start_place" in p.fields and plan["start"]["id"] == b.start_place:
        out.append(_front(pick(AS_ASKED, lang), start_line(store, plan, lang), lang))
    if a.now != b.now and (p.source.get("now") == "screen" or not moved):
        out += now_lines(store, plan, b, lang)
    crowd = (a.adults, a.children) != (b.adults, b.children)
    if moved:
        why, loose = reason(store, a, b, lang)
        if not why and asked:  # 장소만 말했으면, 따라 바뀐 것은 그 때문이다
            others = [i for i in plan["diff"]["removed"] if asked.get(i) != "remove"]
            why = pick(TO_FIT if others or {*asked.values()} - {"remove", "keep"} else IN_ITS_PLACE, lang)
        out += change_lines(store, plan, lang, why, loose, asked, told) + no_twin_lines(plan, asked, lang)
        if {"finish", "end"} & p.fields.keys() or p.extend:
            out.append(finish_line(store, plan, lang))
    elif not (said or out or keep):
        out = unchanged_lines(a, b, p, lang)
    if crowd:
        out.append(cost_line(b, plan, lang))
    return out + keep + opened_lines(store, plan, lang)


def meal_lines(store: Store, cond: Conditions, plan: dict, p: Parsed, old: dict | None, lang: str) -> tuple[list[str], set[str]]:
    """끼니를 넣거나 빼거나 시각을 바꿔 달라는 말에 대한 답과, 거기서 이미 말한 음식점."""
    now, was = ({s["meal"]: s for s in x["stops"] if s["meal"]} if x else {} for x in (plan, old))
    out, told, head = [], set(), pick(AS_ASKED, lang)
    for meal in ("lunch", "dinner"):
        ask, s, o, word = p.fields.get(meal), now.get(meal), was.get(meal), pick(MEAL[meal], lang)
        if ask == "no" and o and not s and o["status"] == "todo":
            told.add(o["id"])
            out.append(_front(head, pick((f"{word} 식사를 뺐습니다.", f"I took {word} out.", f"去掉了{word}。"), lang), lang))
        if ask == "no" or not s or s["status"] != "todo" or not ask and meal not in p.fields.get("meal_at", {}):
            continue
        wish = wished(cond, meal)
        if wish and not {*wish} & {*store.restaurants[s["id"]]["tags"]}:
            continue  # 드시고 싶은 음식이 아니라는 말은 limit_lines가 한다
        n, t = store.name(s["id"], lang), at(s["start"])
        told.add(s["id"])
        if o and (o["id"], o["start"]) == (s["id"], s["start"]):
            out.append(pick((f"{josa(word, '은', '는')} 이미 {t}에 {n}에서 먹는 일정입니다.", f"{word.capitalize()} is already planned at {n} at {t}.", f"{word}已经安排在{t}，地点是{n}。"), lang))
        elif o and o["id"] != s["id"]:
            told.add(o["id"])
            q = store.name(o["id"], lang)
            out.append(_front(head, pick((f"{josa(word, '은', '는')} {q} 대신 {n}에서 {t}에 먹습니다.", f"{word} is now at {n} at {t}, instead of {q}.", f"{word}改为{t}在{n}，不再去{q}。"), lang), lang))
        else:
            out.append(_front(head, pick((f"{josa(word, '은', '는')} {t}에 {n}에서 먹습니다.", f"{word} is at {n} at {t}.", f"{word}安排在{t}，地点是{n}。"), lang), lang))
    return out, told


# 바뀐 점 --------------------------------------------------------------------


def reason(store: Store, a: Conditions, b: Conditions, lang: str) -> tuple[str, bool]:
    """조건이 a에서 b로 바뀌어 일정이 달라진 까닭과, 시각만 바뀐 방문에도 그 까닭을 붙일 만한지."""
    row, loose = ("", "", ""), False
    if a.weather != b.weather:
        was, now = mood(store, a), mood(store, b)
        dry = now in ("clear", "cloudy")
        if not (dry and was in ("clear", "cloudy")):
            row = CALMED if dry and was == "wind" else WEATHER_TURNED.get(now, row)
    elif a.now != b.now:
        row, loose = ("지금 시각에 맞춰", "Given the time now,", "根据现在的时间，"), True
    elif a.end != b.end:
        row, loose = (("시간이 늘어나서", "With the extra time,", "时间更充裕，") if b.end > a.end else ("시간이 줄어서", "With less time,", "时间变短，")), True
    elif a.start != b.start:
        row, loose = ("출발 시각에 맞춰", "To fit the new start time,", "按新的出发时间，"), True
    elif (a.food, a.food_at, a.black_pork, a.food_avoid) != (b.food, b.food_at, b.black_pork, b.food_avoid):
        row = ("드시고 싶은 음식에 맞춰", "To match the food you want,", "按您想吃的菜，")
    elif a.start_place != b.start_place:
        row, loose = ("출발하는 곳에 맞춰", "To suit the new starting point,", "按新的出发地，"), True
    elif (a.lunch, a.dinner, a.meal_at) != (b.lunch, b.dinner, b.meal_at):
        fewer = any(x != "no" == y for x, y in ((a.lunch, b.lunch), (a.dinner, b.dinner)))
        row, loose = FREED if fewer else ("식사 시간에 맞춰", "To fit the meal,", "按用餐时间，"), True
    elif a.budget != b.budget or a.thrifty != b.thrifty:
        more = a.budget is not None and (b.budget is None or b.budget > a.budget) or a.thrifty and not b.thrifty
        row = ("예산에 여유가 생겨", "With more room in the budget,", "预算更宽裕，") if more else ("예산에 맞춰", "To suit your budget,", "为了符合预算，")
    elif a.pace != b.pace:
        row, loose = PACE[b.pace], True
    elif a.indoor_only != b.indoor_only and b.indoor_only:
        row = ("실내 위주로", "To keep you indoors,", "以室内为主，")
    elif (a.interests, a.avoid, a.easy_walk) != (b.interests, b.avoid, b.easy_walk):
        row = ("말씀하신 취향에 맞춰", "To match what you told me,", "按您的喜好，")
    elif (a.adults, a.children) != (b.adults, b.children):
        row = ("인원에 맞춰", "To suit your group,", "按人数，")
    return pick(row, lang), loose


def _changed(kind: str, n: str, lang: str, t: str = "") -> str:
    """바뀐 점 하나를 말하는 문장. n은 장소 이름, t는 시간 길이다."""
    return pick({
        "gone": (f"{josa(n, '을', '를')} 뺐습니다.", f"I removed {n}.", f"去掉了{n}。"),
        "new": (f"{josa(n, '을', '를')} 새로 넣었습니다.", f"I added {n}.", f"新增了{n}。"),
        "asked": (f"{josa(n, '을', '를')} 넣었습니다.", f"I added {n}.", f"加上了{n}。"),
        "longer": (f"{n}에서 {t} 더 머뭅니다.", f"You stay {t} longer at {n}.", f"{n}多停留{t}。"),
        "shorter": (f"{n}에서 머무는 시간을 {t} 줄였습니다.", f"You spend {t} less at {n}.", f"{n}少停留{t}。"),
        "both": (f"{josa(n, '은', '는')} 시각과 머무는 시간이 함께 바뀌었습니다.", f"Both the time and the length of stay changed for {n}.", f"{n}的时间和停留时长都有调整。"),
        "time": (f"{josa(n, '은', '는')} 시각만 바뀌었습니다.", f"Only the time changed for {n}.", f"{n}只调整了时间。"),
        "time_only": (f"{josa(n, '은', '는')} 시각만 바뀌고 나머지는 그대로입니다.", f"Only the time changed for {n}; the rest stays the same.", f"{n}只调整了时间，其余不变。"),
    }[kind], lang)


def change_lines(store: Store, plan: dict, lang: str, why: str = "", loose: bool = False, asked: dict[str, str] | None = None, told: set[str] = frozenset()) -> list[str]:
    """무엇이 바뀌었는지. why는 '비가 와서' 같은 까닭, asked는 이름을 대고 부탁한 곳과 그 일, told는 앞에서 이미 말한 곳이다.

    부탁한 것과 그 때문에 따라 바뀐 것을 한 문장에 섞으면 '말씀하신 대로'가 엉뚱한 곳에 붙으므로 문장을 나눈다.
    """
    whole, asked = plan["diff"], asked or {}
    d = {**whole, **{k: [i for i in whole[k] if i not in told] for k in ("removed", "added", "moved")}}
    mine = {i for i, op in asked.items() if op not in ("keep", "order")}
    # 빼 달라고 한 곳과 넣어 달라고 한 곳은 하나를 다른 하나로 바꾼 것이 아니다
    twin = {i: was for i in d["added"] if (was := d["by_id"][i]["instead_of"]) and asked.get(was) != "remove" and asked.get(i) != "add"}
    rows: list[tuple[set[str], str, str]] = []  # (문장에 나오는 곳, 종류, 문장)

    def put(kind: str, ids: list[str], t: str = "") -> None:
        for own in (True, False):
            some = [i for i in ids if (i in mine) == own]
            if some:
                rows.append((set(some), "time" if kind.startswith("time") else "set", _changed("asked" if own and kind == "new" else kind, _names(store, some, lang), lang, t)))

    for own in (True, False):
        pairs = [(store.name(was, lang), store.name(i, lang)) for i, was in twin.items() if bool(mine & {i, was}) == own]
        if pairs:
            text = pick((
                ", ".join(f"{a} 대신 {josa(b, '을', '를')}" for a, b in pairs) + " 넣었습니다.",
                "I replaced " + listing((f"{a} with {b}" for a, b in pairs), "en") + ".",
                "，".join(f"把{a}换成了{b}" for a, b in pairs) + "。",
            ), lang)
            rows.append((mine if own else set(), "set", text))
    put("gone", [i for i in d["removed"] if i not in twin.values()])
    put("new", [i for i in d["added"] if i not in twin])
    both, moved = [], []
    for s in plan["stops"]:
        i = s["id"]
        if i not in d["moved"]:
            continue
        a, b = d["by_id"][i]["from"]
        longer = (s["end"] - s["start"]) - (b - a)
        if longer and (s["start"] == a or asked.get(i) == "stay"):
            put("longer" if longer > 0 else "shorter", [i], span(abs(longer), lang))
        else:
            (both if longer else moved).append(i)
    shifted = [*both, *moved]
    if not rows and len(shifted) > 1 and not d["same"] and not mine & {*shifted}:  # 모든 방문의 시각이 밀렸다
        text = ("들르는 곳은 그대로이고 시각과 머무는 시간만 바뀌었습니다.", "The stops stay the same; only the times and the length of stay changed.", "去的地方不变，只调整了时间和停留时长。") if both else ("들르는 곳은 그대로이고 시각만 바뀌었습니다.", "The stops stay the same; only the times changed.", "去的地方不变，只调整了时间。")
        return [_front(why if loose else "", pick(text, lang), lang)]
    put("both", both)
    put("time_only" if d["same"] else "time", moved)
    rest = [pick(("나머지 일정은 그대로입니다.", "The rest of the itinerary stays the same.", "其余行程不变。"), lang)] if d["same"] and not moved else []
    if not rows:
        return rest if told else []

    rows.sort(key=lambda r: not mine & r[0])
    free = [k for k, (ids, kind, _) in enumerate(rows) if not mine & ids and (kind == "set" or loose)] or ([0] if not mine & rows[0][0] else [])
    out = [text for _, _, text in rows]
    if free:
        out[free[0]] = _front(why, out[free[0]], lang)
    if mine & rows[0][0]:
        out[0] = _front(pick(AS_ASKED, lang), out[0], lang)
    return out + rest


def unchanged_lines(a: Conditions, b: Conditions, p: Parsed, lang: str) -> list[str]:
    """조건은 바뀌었지만 일정은 그대로일 때. 들은 것을 받아들였다는 말과 함께 한다."""
    if b.end > a.end:
        row = ("늘어난 시간에 더 넣을 만한 곳이 없어 일정은 그대로 두었습니다.", "I found nothing that fits the extra time, so the itinerary stays the same.", "增加的时间里没有合适的地方可以安排，行程保持不变。")
    elif (a.adults, a.children) != (b.adults, b.children):
        row = ("들르는 곳은 그대로 두고 인원만 바꿨습니다.", "The stops stay the same; I only changed the number of people.", "去的地方不变，只更新了人数。")
    elif a.budget is not None and b.budget is None:
        row = ("예산 제한을 없앴습니다. 일정은 바꿀 곳이 없어 그대로 두었습니다.", "I removed the budget limit. Nothing in the itinerary needed to change.", "已取消预算限制，行程无需调整。")
    elif b.pace == "packed" != a.pace:
        row = ("시간 안에 더 넣을 만한 곳이 없어 일정은 그대로 두었습니다.", "Nothing more fits into the time you have, so the itinerary stays the same.", "时间内没有更多合适的地方可以安排，行程保持不变。")
    elif p.fields.get("pace") == "relaxed":
        row = ("지금도 여유 있는 일정이라 바꾸지 않았습니다. 빼고 싶은 곳을 말씀해 주세요.", "The itinerary is already unhurried, so I left it as it is. Tell me if there is a stop you would like to drop.", "当前行程本来就比较宽松，因此没有改动。想去掉哪一站，请告诉我。")
    else:
        row = ("이 조건에서도 지금 일정 그대로 다닐 수 있어 바꾸지 않았습니다.", "The current itinerary still works under these conditions, so I left it as it is.", "在这个条件下当前行程仍然可行，因此没有改动。")
    return [pick(row, lang)]


def other_lines(store: Store, old: dict, plan: dict, lang: str) -> list[str]:
    """다른 코스로 짜 달라고 했을 때. 조건에 맞는 곳이 적어 앞 일정의 곳이 다시 나오면 그렇다고 밝힌다."""
    had = {s["id"] for s in old["stops"] if s["kind"] == "place"}
    again = [s["id"] for s in plan["stops"] if s["id"] in had and s["status"] == "todo"]
    if not again:
        return [pick(("앞 일정에 없던 곳으로 다시 짰습니다.", "Here is a new plan with different places.", "换了其他地方，重新安排了行程。"), lang)]
    n = _names(store, again, lang)
    return [pick((f"다시 짰습니다. 조건에 맞는 다른 곳이 모자라 {josa(n, '은', '는')} 이번에도 넣었습니다.", f"I planned it again. Few other places fit, so {n} {'are' if len(again) > 1 else 'is'} still in.", f"重新安排了行程。符合条件的其他地方不多，因此仍保留{n}。"), lang)]


def already_line(p: Parsed, lang: str) -> str:
    if p.fields.get("pace") == "relaxed":
        return pick(("이미 여유롭게 짠 일정입니다. 더 줄이고 싶으면 뺄 곳을 말씀해 주세요.", "This is already a relaxed itinerary. If you want it lighter still, tell me which stop to remove.", "当前行程已经比较轻松。还想减少的话，请告诉我去掉哪一站。"), lang)
    if p.fields.get("pace") == "packed":
        return pick(("이미 넣을 수 있는 만큼 넣은 일정입니다. 더 가고 싶은 곳이 있으면 말씀해 주세요.", "This itinerary already holds as much as it can. If there is a place you want, tell me.", "当前行程已经排满。还想去哪里请告诉我。"), lang)
    return pick(("지금 일정이 이미 그 조건에 맞춰져 있습니다.", "The itinerary already fits that.", "当前行程已经符合这个条件。"), lang)


def now_lines(store: Store, plan: dict, cond: Conditions, lang: str) -> list[str]:
    """시계를 돌렸을 때. 지금 어디에 있을 때인지와 다음에 할 일을 말한다."""
    if cond.day != cond.today:
        return []
    now = at(cond.now)
    here = next((s for s in plan["stops"] if s["status"] == "now"), None)
    todo = next((s for s in plan["stops"] if s["status"] == "todo"), None)
    if here and here["end"] > cond.now:
        n = store.name(here["id"], lang)
        out = [pick((f"{now}에는 {n}에 있고 {at(here['end'])}에 나서면 됩니다.", f"At {now} you are at {n}, and you leave at {at(here['end'])}.", f"{now}您正在{n}，{at(here['end'])}离开即可。"), lang)]
    elif todo and cond.now < plan["start"]["t"]:
        n, t = store.name(plan["start"]["id"], lang), at(plan["start"]["t"])
        out = [pick((f"{t}에 {n}에서 출발하면 됩니다.", f"You leave {n} at {t}.", f"{t}从{n}出发即可。"), lang)]
    elif todo:
        n = store.name(todo["id"], lang)
        out = [pick((f"{now}에는 다음 장소인 {josa(n, '으로', '로')} 갑니다. {at(todo['start'])}에 닿는 일정입니다.", f"At {now} you are on the way to {n}, due at {at(todo['start'])}.", f"{now}正前往下一站{n}，{at(todo['start'])}到达。"), lang)]
    else:
        return [pick((f"{now}에는 일정을 모두 마쳤습니다.", f"By {now} the itinerary is finished.", f"到{now}行程已全部结束。"), lang)]
    if todo and plan["diff"] and not (plan["diff"]["added"] or plan["diff"]["removed"] or plan["diff"]["moved"]):
        out.append(pick(("남은 일정은 그대로입니다.", "The rest of the itinerary stays the same.", "剩余行程不变。"), lang))
    return out


def opened_lines(store: Store, plan: dict, lang: str) -> list[str]:
    """날씨가 풀려 갈 수 있게 된 곳. 일정에는 넣지 않고 알려만 준다."""
    if not plan.get("opened"):
        return []
    n = _names(store, plan["opened"], lang)
    return [pick((f"이제 {n}에도 갈 수 있습니다. 넣고 싶으면 말씀해 주세요.", f"You could now visit {n} too. Tell me if you would like that.", f"现在也可以去{n}，想去的话请告诉我。"), lang)]


# 부탁한 것 ------------------------------------------------------------------


def no_twin_lines(plan: dict, asked: dict[str, str], lang: str) -> list[str]:
    """바꿔 달라고 했는데 빠지기만 했으면 대신 넣을 곳이 없었다고 밝힌다."""
    twins = {x["instead_of"] for x in plan["diff"]["by_id"].values() if x["kind"] == "new"}
    if any(op == "swap" and i in plan["diff"]["removed"] and i not in twins for i, op in asked.items()):
        return [pick(("대신 넣을 만한 곳은 찾지 못했습니다.", "I found nothing that fits in its place.", "没有找到可以替换的地方。"), lang)]
    return []


def kept_lines(store: Store, kept: list[str], lang: str) -> list[str]:
    """바꿔 넣을 곳을 넣지 못해 그대로 둔 곳."""
    n = _names(store, kept, lang)
    return [pick((f"{josa(n, '은', '는')} 그대로 두었습니다.", f"{n} stays in the itinerary.", f"{n}保持不变。"), lang)] if kept else []


def fixed_lines(store: Store, fixed: list[tuple[str, str]], lang: str) -> list[str]:
    """이미 다녀왔거나 지금 들러 있어 바꾸지 않은 곳."""
    out = []
    for i, state in dict(fixed).items():
        n = store.name(i, lang)
        out.append(pick({
            "done": (f"{josa(n, '은', '는')} 이미 다녀오신 곳이라 그대로 두었습니다.", f"You have already been to {n}, so it stays as it is.", f"{n}您已经去过，因此保持不变。"),
            "now": (f"{josa(n, '은', '는')} 지금 계신 곳이라 그대로 두었습니다.", f"You are at {n} now, so it stays as it is.", f"您现在就在{n}，因此保持不变。"),
        }[state], lang))
    return out


def keep_lines(store: Store, plan: dict, asked: dict[str, str], lang: str) -> list[str]:
    """이미 일정에 있는 곳을 꼭 가겠다거나 빼지 말라고 했을 때."""
    ids = [s["id"] for s in plan["stops"] if asked.get(s["id"]) == "keep"]
    n = _names(store, ids, lang)
    be, it = ("are", "them") if len(ids) > 1 else ("is", "it")
    return [pick((f"{josa(n, '은', '는')} 일정에 있습니다. 앞으로 바꿀 때도 빼지 않겠습니다.", f"{n} {be} in the itinerary. I will keep {it} there when other things change.", f"{n}已在行程中，之后调整时也会保留。"), lang)] if ids else []


def order_lines(store: Store, plan: dict, p: Parsed, lang: str) -> list[str]:
    """부탁한 차례를 지켰으면 어떻게 했는지 말한다. 지키지 못한 것은 limit_lines가 말한다."""
    out, spot = [], {}
    for k, s in enumerate(plan["stops"]):
        spot[s["id"]] = k
        if s["meal"]:
            spot[s["meal"]] = k
    say = lambda i: pick(MEAL[i], lang) if i in MEAL else store.name(i, lang)  # noqa: E731
    for a, b in p.fields.get("order", []):
        if plan["no_order"] or not {a, b} <= spot.keys() | {"*"} or "*" not in (a, b) and spot[a] > spot[b]:
            continue
        x, y = "" if a == "*" else say(a), "" if b == "*" else say(b)
        if b == "*":
            row = (f"{x}에 가장 먼저 들릅니다.", f"{x} comes first.", f"先去{x}。")
        elif a == "*":
            row = (f"{josa(y, '을', '를')} 마지막에 넣었습니다.", f"{y} comes last.", f"最后去{y}。")
        elif a in MEAL:
            row = (f"{josa(x, '을', '를')} 먹고 나서 {y}에 갑니다.", f"you go to {y} after {x}.", f"{x}后去{y}。")
        elif b in MEAL:
            row = (f"{josa(y, '을', '를')} 먹기 전에 {x}에 들릅니다.", f"you visit {x} before {y}.", f"{y}前去{x}。")
        else:
            row = (f"{x}에 먼저 들르고 {y}에 갑니다.", f"you visit {x} before {y}.", f"先去{x}再去{y}。")
        out.append(_front(pick(AS_ASKED, lang), pick(row, lang), lang) if not out else pick(row, lang))
    if "order" in p.notes:
        out.append(pick(("순서는 여는 시각과 이동 시간에 맞춰 정했습니다. 먼저 가고 싶은 곳을 말씀해 주세요.", "The order follows opening hours and travel times. Tell me which place you want to visit first.", "顺序是按开放时间和车程安排的。想先去哪里请告诉我。"), lang))
    return out


# 들어주지 못한 것과 가정한 것 --------------------------------------------------


def limit_lines(store: Store, cond: Conditions, plan: dict, lang: str, before: dict | None = None, fields: dict = {}) -> list[str]:
    """부탁했지만 지키지 못한 것. fields는 이번에 말한 항목이다. 앞에서 이미 알린 것은 그 항목을 이번에 다시 말했을 때만 되풀이한다."""
    said, old, out = set(fields), before or {}, []
    fresh = lambda key, *words: plan[key] and (plan[key] != old.get(key) or bool(said & {*words}))  # noqa: E731
    if fresh("over", "budget"):
        x = won(plan["over"], lang)
        if any(s["status"] == "todo" and s["id"] in cond.must for s in plan["stops"]):
            out.append(pick((f"부탁하신 곳을 모두 넣으면 예산을 {x} 넘습니다.", f"With every place you asked for, the cost goes {x} over the budget.", f"按您要求的地点全部安排，会超出预算{x}。"), lang))
        else:
            out.append(pick((f"이미 쓴 비용이 예산을 {x} 넘습니다.", f"What you have already spent is {x} over the budget.", f"已花费的金额超出预算{x}。"), lang))
    if fresh("late", "end", "finish"):
        fin, late = plan["finish"], span(plan["late"], lang)
        if fin["id"]:
            n = store.name(fin["id"], lang)
            out.append(pick((f"지금 나서도 {n}에는 {at(fin['t'])}에 닿아 {late} 늦습니다.", f"Even if you leave now, you reach {n} at {at(fin['t'])}, {late} late.", f"即使现在出发，{at(fin['t'])}才能到达{n}，晚{late}。"), lang))
        else:
            out.append(pick((f"{at(fin['t'])}에 끝나 마치려던 시각보다 {late} 늦습니다.", f"You finish at {at(fin['t'])}, {late} later than planned.", f"{at(fin['t'])}才能结束，比预定晚{late}。"), lang))
    if fresh("no_order", "order"):
        out.append(pick(("여는 시각과 이동 시간이 맞지 않아 부탁하신 순서로는 짤 수 없었습니다.", "The order you asked for does not fit the opening hours and travel times, so I could not use it.", "您要求的顺序与开放时间和车程不符，无法照此安排。"), lang))
    for x in plan["short"] if fresh("short", "stay") else []:
        n, want, got = store.name(x["id"], lang), span(x["want"], lang), span(x["got"], lang)
        out.append(pick((f"{n}에서 {want} 머물기에는 시간이 모자라 {josa(got, '으로', '로')} 잡았습니다.", f"There is not enough time to stay {want} at {n}, so I planned {got}.", f"在{n}停留{want}时间不够，安排了{got}。"), lang))
    asked = said | {*fields.get("meal_at", {}), *fields.get("food_at", {})} | ({"lunch", "dinner"} if "food" in said else set())
    out += [_no_meal(cond, plan, x, lang) for x in plan["no_meal"] if x["meal"] in asked or x not in old.get("no_meal", [])]
    tags = {t for s in plan["stops"] if s["kind"] == "place" for t in store.places[s["id"]]["interests"]}
    lost = [pick(INTEREST[t], lang) for t in fields.get("interests", []) if t not in ("kids", "food") and t in cond.interests and t not in tags]
    if lost:
        n = listing(lost, lang)
        out.append(pick((f"이 시간과 지역에서 {n}에 맞는 곳은 찾지 못했습니다.", f"I found no place for {n} that fits this time and area.", f"在这个时间和区域内没有找到适合{n}的地方。"), lang))
    return out + _other_food(store, cond, plan, lang, before, bool(said & {"food", "food_at"}))


def _no_meal(cond: Conditions, plan: dict, x: dict, lang: str) -> str:
    """넣지 못한 끼니와 그 까닭."""
    meal, food = pick(MEAL[x["meal"]], lang), listing((pick(FOOD[f], lang) for f in wished(cond, x["meal"])), lang)
    if x["code"] == "budget":
        row = ("남은 예산으로는", "the remaining budget does not cover it", "剩余预算不够")
    elif x["code"] == "food" and food:
        row = (f"이 둘레에 {josa(food, '을', '를')} 내는 음식점을 찾지 못해", f"I have no restaurant around here that serves {food}", f"附近没有找到供应{food}的餐厅")
    elif x["code"] == "food":
        row = ("이 둘레에 못 드시는 음식을 빼고 드실 만한 음식점을 찾지 못해", "I have no restaurant around here without the food you avoid", "附近没有找到不含您忌口食材的餐厅")
    elif x["at"] and x["at"] > cond.end - 40:
        row = (f"{at(cond.end)}에 끝나는 일정이라", f"the trip ends at {at(cond.end)}", f"行程{at(cond.end)}就结束")
    elif x["at"]:
        row = (f"{at(x['at'])}에 맞춰 들를 수 있는 음식점이 없어", f"no restaurant fits {at(x['at'])}", f"{at(x['at'])}前后没有合适的餐厅")
    elif x["meal"] == "dinner" and cond.end < 1140:
        row = (f"{at(cond.end)}에 끝나는 일정이라", f"the trip ends at {at(cond.end)}", f"行程{at(cond.end)}就结束")
    else:
        row = ("시간이 맞지 않아", "the time does not allow it", "时间不合适")
    why = pick(row, lang)
    return pick((f"{why} {meal} 식사는 넣지 못했습니다.", f"There is no {meal} in the plan because {why}.", f"{why}，因此没有安排{meal}。"), lang)


def no_food_line(wish: list[str], lang: str) -> str:
    food = listing((pick(FOOD[f], lang) for f in wish), lang)
    return pick((f"이 날짜와 지역에 맞는 {food} 음식점은 찾지 못했습니다.", f"I found no restaurant serving {food} for this day and area.", f"在这个日期和区域没有找到供应{food}的餐厅。"), lang)


def _other_food(store: Store, cond: Conditions, plan: dict, lang: str, before: dict | None, again: bool) -> list[str]:
    """끼니는 넣었지만 드시고 싶다고 한 음식이 아닐 때."""
    old, out = {s["id"] for s in before["stops"]} if before else set(), []
    for s in plan["stops"]:
        wish = wished(cond, s["meal"]) if s["meal"] else []
        if not wish or s["status"] != "todo" or s["id"] in cond.must or set(wish) & {*store.restaurants[s["id"]]["tags"]} or s["id"] in old and not again:
            continue
        food, meal = listing((pick(FOOD[f], lang) for f in wish), lang), pick(MEAL[s["meal"]], lang)
        n, stays = store.name(s["id"], lang), s["id"] in old
        if before and not stays:  # 음식점이 바뀌었다는 말은 change_lines가 한다
            out.append(pick((f"이 일정에 맞는 {food} 음식점은 찾지 못했습니다.", f"No restaurant serving {food} fits this plan.", f"没有供应{food}的餐厅适合这个行程。"), lang))
            continue
        out.append(pick((
            f"이 일정에 맞는 {food} 음식점이 없어 {josa(meal, '은', '는')} " + (f"{n}에서 먹는 그대로 두었습니다." if stays else f"{n}에서 먹습니다."),
            f"No restaurant serving {food} fits this plan, so {meal} {'stays' if stays else 'is'} at {n}.",
            f"没有供应{food}的餐厅适合这个行程，{meal}{'仍在' if stays else '安排在'}{n}。",
        ), lang))
    return out


def note_lines(store: Store, cond: Conditions, p: Parsed, before: dict | None, plan: dict | None, lang: str) -> list[str]:
    """가정하고 넘어간 것과, 가지 않겠다고 한 곳. before는 앞 일정, plan은 이번 일정이다."""
    out, say = [], lambda *row: out.append(pick(row, lang))
    if "currency" in p.notes:
        say("예산은 원화로만 셈할 수 있어 반영하지 않았습니다. 원화 금액으로 알려 주세요.", "I can only work with a budget in Korean won, so it was not applied. Please give the amount in won.", "预算只能按韩元计算，因此暂未采用，请告诉我韩元金额。")
    if "flight" in p.notes:
        say(f"비행기 시각 1시간 30분 전인 {hhmm(cond.end)}까지 제주공항에 닿도록 잡았습니다.", f"The trip ends at Jeju Airport by {hhmm(cond.end)}, 1 hour 30 minutes before the flight.", f"行程安排在航班前1小时30分钟，即{hhmm(cond.end)}前到达济州机场。")
    if "landing" in p.notes:
        say(f"내려서 짐을 찾고 차를 빌리는 데 1시간을 두어 {hhmm(cond.start)}에 나서는 것으로 잡았습니다.", f"I allowed 1 hour after landing for bags and the rental car, so the trip starts at {hhmm(cond.start)}.", f"落地后预留1小时取行李和取车，{hhmm(cond.start)}出发。")
    if "tomorrow" in p.notes:
        say(f"말씀하신 시각이 이미 지나 내일({cond.day.month}월 {cond.day.day}일) 일정으로 잡았습니다.", f"That time has already passed today, so I planned for tomorrow ({cond.day:%B} {cond.day.day}).", f"您说的时间今天已过，因此安排在明天（{cond.day.month}月{cond.day.day}日）。")
    if "sky" in p.notes:
        say("날짜가 바뀌어 날씨는 그날 예보를 따랐습니다.", "The day changed, so I used the forecast for that day.", "日期变了，天气改按当天的预报。")
    if "crowd" in p.notes:
        say(f"한 번에 어른과 아이를 {MOST}명씩까지 셈할 수 있어 {MOST}명으로 잡았습니다.", f"I can plan for up to {MOST} adults and {MOST} children at a time, so I used {MOST}.", f"一次最多可按大人和孩子各{MOST}位计算，因此按{MOST}位安排。")
    if "each" in p.notes and cond.budget is not None:
        n = cond.adults + cond.children
        say(f"한 사람 몫으로 말씀하신 금액에 {n}명을 곱해 전체 예산을 {cond.budget:,}원으로 잡았습니다.", f"I multiplied the amount per person by {n} and set the total budget to {cond.budget:,} won.", f"按每人金额乘以{n}人，总预算定为{cond.budget:,}韩元。")

    if kind := next((x[5:] for x in p.notes if x.startswith("kind:")), None):
        kind, *lost = kind.split()
        if kind in store.places:  # 있기는 한데 넣으면 다른 곳을 빼야 한다
            n, out_of = store.name(kind, lang), _names(store, lost, lang)
            say(f"{josa(n, '을', '를')} 넣으려면 {josa(out_of, '을', '를')} 빼야 해서 지금 일정은 그대로 두었습니다. 그래도 가고 싶으시면 '{n} 넣어 줘'라고 말씀해 주세요.", f"Adding {n} would push out {out_of}, so I left the itinerary as it is. Say \"add {n}\" if you still want to go.", f"加上{n}就得去掉{out_of}，因此行程保持不变。仍想去的话，请说“加上{n}”。")
        else:
            say("지금 조건에 맞는 그런 곳은 더 찾지 못했습니다. 일정은 그대로 두었습니다.", "I could not find another place like that for these conditions, so the itinerary stays as it is.", "没有找到更多符合当前条件的这类地方，行程保持不变。")

    if "early" in p.notes and plan:
        t, by = hhmm(plan["finish"]["t"]), hhmm((plan["finish"]["t"] - 1) // 60 * 60 - 60)
        say(f"지금 일정은 {t}에 끝납니다. 몇 시까지 둘러보실지 '{by}까지'처럼 말씀해 주시면 그에 맞춰 줄이겠습니다.", f"The itinerary now ends at {t}. Tell me what time you want to finish, such as \"until {by}\", and I will shorten it.", f"当前行程{t}结束。请告诉我想玩到几点，例如“到{by}”，我会相应缩短行程。")
    had, has = ({s["id"] for s in x["stops"]} if x else set() for x in (before, plan))
    been = [i for i in p.been if i not in has]
    if been:
        n, how = _names(store, been, lang), "뺐습니다" if had & {*been} else "넣지 않았습니다"
        say(f"{josa(n, '은', '는')} 가 보셨다고 하셔서 {how}.", f"I left out {n} because you have already been there.", f"{n}您已经去过，因此没有安排。")
    towns = [x[5:] for x in p.notes if x.startswith("town:")]
    around = {i for h in towns for i in store.around(h)}
    for name, inside in [(store.name(h, lang) + pick((" 둘레", "", "一带"), lang), set(store.around(h))) for h in towns] + [(REGIONS[r][lang], {i for i in had if store.region_of(i) == r}) for r in p.away]:
        if inside & had:
            say(f"말씀하신 대로 {josa(name, '을', '를')} 뺐습니다.", f"As you asked, I took {name} out of the plan.", f"按您的要求，去掉了{name}。")
        elif before:
            say(f"{josa(name, '은', '는')} 지금 일정에 없습니다. 앞으로도 넣지 않겠습니다.", f"The itinerary has no stops in {name}, and I will keep it that way.", f"当前行程中没有{name}，之后也不会安排。")
        else:
            say(f"말씀하신 대로 {josa(name, '은', '는')} 넣지 않았습니다.", f"As you asked, I kept {name} out of the plan.", f"按您的要求，没有安排{name}。")
    refused = [i for i in p.refused if i not in around]
    if refused:
        n = _names(store, refused, lang)
        be, it = ("are", "them") if len(refused) > 1 else ("is", "it")
        if before:
            say(f"{josa(n, '은', '는')} 지금 일정에 없습니다. 앞으로도 넣지 않겠습니다.", f"{n} {be} not in the itinerary. I will keep {it} out from now on.", f"{n}不在当前行程中，之后也不会安排。")
        else:
            say(f"말씀하신 대로 {josa(n, '은', '는')} 넣지 않았습니다.", f"As you asked, I left out {n}.", f"按您的要求，没有安排{n}。")
    lost = [e["id"] for e in p.edits if before and e["op"] in ("remove", "swap") and e["id"] not in had]
    if lost:
        n = _names(store, lost, lang)
        say(f"{josa(n, '은', '는')} 지금 일정에 없습니다.", f"{n} {'are' if len(lost) > 1 else 'is'} not in the itinerary.", f"{n}不在当前行程中。")
    return out + absent_lines(store, p, lang)


def absent_lines(store: Store, p: Parsed, lang: str) -> list[str]:
    """자료에 없는 곳을 말했으면 없다고 밝히고 비슷한 곳을 알린다."""
    if not p.missing:
        return []
    n, like = listing((m[lang] for m in p.missing), lang), _names(store, p.missing[0]["like"][:3], lang)
    be, it = ("are", "they") if len(p.missing) > 1 else ("is", "it")
    return [
        pick((f"{josa(n, '은', '는')} 안내 자료에 없어 일정에 넣을 수 없습니다.", f"{n} {be} not in our guide, so {it} cannot be added to an itinerary.", f"景点资料中没有{n}，因此无法安排。"), lang),
        pick((f"비슷한 곳으로는 {josa(like, '이', '가')} 있습니다.", f"Similar places here: {like}.", f"类似的地方有{like}。"), lang),
    ]
