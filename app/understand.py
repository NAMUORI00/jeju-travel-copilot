"""한 마디 말을 여행 조건의 변경으로 바꾼다.

1. mentions.py가 시각, 날짜, 장소 같은 말을 모두 찾는다.
2. 말마다 무슨 뜻으로 썼는지(출발인지, 비행기 시각인지, 싫다는 말인지) roles.py의 규칙이 가리고, compose가 조건으로 만든다.
3. 읽지 못한 말이 남으면 언어 모델이 거기서 취향을 찾고(by_model), merge가 글과 맞춰 본 뒤 보탠다.

숫자와 날짜와 장소는 언제나 코드가 찾은 값을 쓴다. 그래서 모델을 켰을 때와 껐을 때 같은 말에는 같은 일정이 나온다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING

from . import mentions, prompts, roles, rules
from .mentions import Mention
from .models import INTERESTS, Conditions
from .search import leftover, tokens
from .store import REGIONS, Store

if TYPE_CHECKING:
    from .llm import Ollama


@dataclass
class Parsed:
    lang: str
    intent: str = "chat"  # plan | edit | ask | chat
    fields: dict = field(default_factory=dict)
    edits: list[dict] = field(default_factory=list)
    about: list[str] = field(default_factory=list)  # 질문에 나온 장소
    been: list[str] = field(default_factory=list)  # 전에 가 봤다고 한 곳
    refused: list[str] = field(default_factory=list)  # 일정에 없지만 가지 않겠다고 한 곳
    away: list[str] = field(default_factory=list)  # 가지 않겠다고 한 지역
    missing: list[dict] = field(default_factory=list)  # 자료에 없는 이름난 곳
    fresh: bool = False  # 조건까지 모두 잊고 처음부터
    replan: bool = False  # 조건은 지키고 일정만 다시
    other: bool = False  # 지금과 다른 곳으로
    undo: bool = False
    again: bool = False  # 다른 언어로 다시 말해 달라고 했다
    extend: int = 0
    notes: list[str] = field(default_factory=list)
    unwanted: list[str] = field(default_factory=list)  # 싫다고 한 취향
    source: dict[str, str] = field(default_factory=dict)  # 항목 -> rule | model | both
    fixes: list[dict] = field(default_factory=list)  # 모델이 찾았지만 받지 않은 취향
    raw: list[dict] | None = None  # 모델이 찾은 취향. 묻지 않았으면 None
    text: str = ""
    mentions: list[Mention] = field(default_factory=list)
    traits: dict = field(default_factory=dict)  # 인원, 날씨, 속도처럼 글 전체에서 읽은 것
    likes: list[str] = field(default_factory=list)  # 낱말표에 없어 모델이 보탠 취향
    guessed: set[str] = field(default_factory=set)  # 말하지 않았지만 떠나는 곳을 보고 채운 항목
    more: str = ""  # 이름은 대지 않고 이런 종류를 한 곳 더 가겠다고 했다. rules.KIND의 이름
    focus: bool = False  # 그것만 보고 싶다고 했다. 앞에서 말한 취향을 대신한다
    black: list[str] = field(default_factory=list)  # 돼지고기를 흑돼지라고 말한 끼니


# 규칙 ----------------------------------------------------------------------


def by_rules(text: str, store: Store, cond: Conditions, plan: dict | None, ui_lang: str, topic: list[str] | None = None, gone: list[str] | None = None, before: str = "") -> Parsed:
    """topic은 바로 앞에서 이야기한 장소, gone은 바로 앞 차례에 뺀 장소다. '거기 넣어 줘'와 '뺀 거 다시 넣어 줘'를 잇는 데 쓴다."""
    p = Parsed(lang=rules.detect_lang(text, ui_lang))
    for lang, rx in rules.SPEAK:
        if re.search(rx, text, re.I):
            p.lang, p.again = lang, True
    p.text = text = mentions.plain(text)
    p.fresh = bool(re.search(rules.FRESH, text, re.I))
    now = None if p.fresh else plan
    p.mentions = roles.guess(text, mentions.find(text, store, now, cond.today, topic, gone), cond.today, bool(now))
    if now:
        _one_more(p)
    bare = blank(text, [m for m in p.mentions if m.kind in ("sight", "stop")])
    p.missing = [m for m in store.absent if re.search(m["match"], bare, re.I)]
    if now and p.missing:  # '加上汉拿山'의 한라산은 이름이지 등산을 바란다는 말이 아니다
        p.mentions = [m for m in p.mentions if m.kind != "taste" or not any(re.search(x["match"], m.text, re.I) for x in p.missing)]
    p.traits = {**rules.read_party(bare, bool(now)), **rules.read_traits(bare)}
    if re.search(rules.MORE_STOPS, bare, re.I) and not any(m.kind in ("taste", "food", "meal", "sight", "stop") for m in p.mentions):
        p.traits["pace"] = "packed"
    if p.traits.get("more_adults") == 1 and rules.known_kin(bare, before):
        del p.traits["more_adults"]
    weather = rules.read_weather(bare, any(m.kind == "day" and m.role == "trip" and m.value > cond.today for m in p.mentions))
    if weather:
        p.traits["weather"] = weather
    if now and rules.too_dear(bare):  # '너무 비싸'는 지금 일정을 두고 하는 말이다
        p.traits["thrifty"] = True
    p.source = {k: "rule" for k in p.traits}
    compose(p, store, cond, now)
    p.undo = bool(re.search(rules.UNDO, text, re.I)) and not p.edits and not p.extend and not p.fields.keys() & {"now", "weather", "end", "budget"}
    if p.undo:  # '첫 번째 일정으로 돌아가 줘'의 돌아가는 끝나는 곳을 말한 것이 아니다
        p.fields, p.source = {}, {}
    p.replan, p.focus = bool(re.search(rules.REPLAN, text, re.I)), bool(re.search(rules.FOCUS, text, re.I))
    alone = not p.edits and not p.extend and not p.fields and not p.about
    p.other = bool(re.search(rules.OTHER, text, re.I)) or alone and bool(now) and (p.replan or bool(re.search(rules.OTHER_IF_ALONE, text, re.I)) and not re.search(rules.OTHER_NOT_PLAN, text, re.I))
    if now and alone and not p.other and not p.more and not any(m.kind in ("sight", "stop", "town", "area", "food") for m in p.mentions) and rules.too_far(text) and not re.search(rules.FAR_BASE, text, re.I) and not re.search(rules.ASK, text, re.I):
        far = max((s for s in plan["stops"] if s["status"] == "todo" and s["kind"] == "place"), key=lambda s: s["leg"]["min"], default=None)
        p.edits = [{"op": "swap", "id": far["id"], "to": None}] if far else []  # 어디가 멀다는 말이 없으면 가는 길이 가장 긴 곳을 바꾼다
        p.notes += [f"far:{far['id']}"] if far else []
    p.intent = "edit" if p.more and not p.fresh else _intent(text, plan, p)
    return p


def _one_more(p: Parsed) -> None:
    """'폭포 하나 더'의 폭포는 취향도, 지금 일정에 있는 폭포도 아니다. 그 자리에 있던 말의 쓰임을 거둔다."""
    swapping = any(m.kind == "stop" and m.role in ("replace", "remove") for m in p.mentions)
    for kind, words in rules.KIND.items():
        for form in (*rules.ONE_MORE, *([rules.FOR_ONE] if swapping else [])):
            m = re.search(form.format(k=words), p.text, re.I)
            if m and (re.search(rules.NOT_MORE, p.text[: m.start()], re.I) or re.search(r"^[^.!?]{0,6}(?:지\s*(?:마|말|않)|필요\s*없)", p.text[m.end() :])):
                return
            at = m and [x for x in re.finditer(words, p.text, re.I) if m.start() <= x.start() < m.end()][-1:]
            if not at or any(x.named and x.kind in ("sight", "stop", "food") and x.a < at[0].end() and at[0].start() < x.b for x in p.mentions):
                continue
            p.more = kind
            for x in p.mentions:
                if x.a < at[0].end() and at[0].start() < x.b:
                    x.role = "kind"
            return


def blank(text: str, ms: list[Mention]) -> str:
    """장소 이름을 같은 길이의 네모로 가린다. '감귤박물관'의 박물관을 취향으로 읽지 않게 한다."""
    out = list(text)
    for m in ms:
        out[m.a : m.b] = "□" * (m.b - m.a)
    return "".join(out)


EVENING = 1050  # '오늘 저녁에 갈 만한 데'라고 했을 때 나서는 시각
NOON = 780  # 오전만 둘러본다고 할 때 마치는 시각
ARRIVED = 840  # 오후에 도착한다고만 했을 때 나서는 시각
LANDING = 60  # 비행기에서 내려 짐을 찾고 차를 빌리는 데 드는 시간
AVOID_OF = {"culture": "museum", "art": "museum", "media-art": "museum", "history": "museum", "walk": "walk", "hiking": "hiking", "sea": "sea", "shopping": "shopping", "activity": "activity"}


def compose(p: Parsed, store: Store, cond: Conditions, plan: dict | None) -> None:
    """말의 쓰임과 글 전체에서 읽은 것을 조건으로 바꾼다. 값의 계산은 모두 여기서 한다."""
    f: dict = {}
    src = {k: v for k, v in p.source.items() if k in p.traits}
    p.fields, p.edits, p.about, p.been, p.refused, p.away, p.extend, p.notes, p.unwanted, p.guessed = f, [], [], [], [], [], 0, [], [], set()
    now_going = cond.now if plan and cond.day == cond.today else 0
    of = lambda kind, *want: [m for m in p.mentions if m.kind == kind and m.role in want]  # noqa: E731

    def put(name: str, value) -> None:
        f[name] = value
        src.setdefault(name, "rule")

    def more(name: str, value, by: str = "rule") -> None:
        have = f.setdefault(name, [])
        if value not in have:
            have.append(value)
        src[name] = by if src.get(name, by) == by else "both"

    # 날짜와 시각
    for m in of("day", "trip")[-1:]:
        put("day", m.value)
    base_now = cond.now if (f.get("day") or cond.day) == cond.today else 0
    for want in ("now", "start", "end", "flight_out"):
        for m in of("time", want)[-1:]:  # '두 시, 아니 세 시까지'처럼 고쳐 말하면 뒤의 것이 맞다
            begin = f.get("start", 600 if want == "end" and not base_now else None)  # 다른 날의 '7시까지'는 저녁 7시다
            t = rules.settle(m.value, "flight" if want == "flight_out" else want, f.get("now", base_now), begin, cond.end if now_going else 0)
            if want == "flight_out":
                put("end", t - 90)
                put("finish", "airport")
                p.notes.append("flight")
            else:
                put(want, t)
    for m in of("time", "flight_in")[-1:]:  # 내리는 시각만 말했으면 그 뒤에 나서는 것으로 본다. 이미 내린 비행기면 지금부터다
        t = rules.settle(m.value, "start", base_now, None) + LANDING
        if not {"start", "now"} & f.keys() and t > base_now:
            put("start", min(1380, t))
            p.notes.append("landing")
        elif not plan and not {"day", "start", "now"} & f.keys() and base_now and not re.search(rules.LANDED, p.text, re.I):
            put("day", cond.today + timedelta(1))  # 이미 지난 시각에 도착한다고 했으면 내일로 본다
            put("start", min(1380, t))
            p.notes += ["tomorrow", "landing"]
    named = any(m.kind == "sight" and m.role not in ("skip", "other") for m in p.mentions)
    if "start" not in f and "flight_in" not in {m.role for m in p.mentions} and (hit := rules.half_day(p.text, bool(plan), named)):
        put("start", max(hit, base_now))  # '내일 오후에만 놀래'
    anew = not plan or f.get("day", cond.day) != cond.day  # 다른 날을 말했으면 그날 일정을 새로 짠다
    if anew and not named and "end" not in f and not any(m.kind == "time" for m in p.mentions) and re.search(rules.AFTERNOON_ARRIVAL, p.text, re.I):
        f["start"], src["start"] = max(ARRIVED, base_now), "rule"  # 몇 시에 내리는지는 말하지 않았다
        p.notes.append("arrival")
    if not {"start", "end"} & f.keys() and base_now < NOON:
        busy = rules.busy_afternoon(p.text, bool(plan))
        if rules.morning_only(p.text) or busy and anew:
            put("end", NOON)  # '내일 오후에 집에 가요. 오전에 어디 갈까요?'
            p.notes += ["noon"] * busy
        elif busy:
            p.notes.append("early")  # 오후 몇 시부터인지 되묻는다
            f.pop("day", None)
    for m in of("span", "later")[:1]:
        if "start" not in f:
            put("start", max(cond.start if plan else 0, f.get("now", base_now)) + m.value)
    for m in of("span", "total")[:1]:
        if "end" not in f:
            begin = f.get("start", f.get("now", max(cond.start, base_now) if base_now else 540))
            if m.value == 540 and "start" not in f and not base_now:
                begin = 540
                put("start", begin)
            # '하루 종일'을 한낮에 말했으면 저녁까지로 본다
            put("end", min(1410, begin + m.value) if m.value != 540 else max(min(begin + 540, 1200), begin + 180))
    for m in [x for x in of("span", "longer", "shorter") if not x.of][:1]:
        p.extend = m.value * (1 if m.role == "longer" else -1)
        src["end"] = "rule"
    if base_now and not plan and not {"start", "end", "now"} & f.keys() and not of("food", "want") and rules.this_evening(p.text):
        put("start", max(base_now, EVENING))
    for m in of("time", "meal"):
        meal = m.of or ("lunch" if m.value["h"] in (11, 12, 1, 2, 3, 13, 14, 15) else "dinner")
        f.setdefault("meal_at", {})[meal] = rules.settle(m.value, meal, base_now, f.get("start"))
        src["meal_at"] = "rule"
    for m in of("span", "meal_later", "meal_earlier")[:1] if plan else []:  # '점심 한 시간 늦춰 줘'는 하루의 길이가 아니라 그 끼니를 옮기자는 말이다
        s = next((s for s in plan["stops"] if s["meal"] == m.of), None)
        if s:
            f.setdefault("meal_at", {})[m.of] = s["start"] + m.value * (1 if m.role == "meal_later" else -1)
            src["meal_at"] = "rule"
        p.notes.append(f"{'shift' if s else 'no_meal'}:{m.of}")

    if several_days(p, plan, bool(of("day", "trip"))):
        p.notes.append("days")
    bare = blank(p.text, [m for m in p.mentions if m.kind in ("sight", "stop", "town")])
    wants = lambda rx: any(not re.search(rules.NOT_WANTED, bare[: m.start()], re.I) for m in re.finditer(rx, bare, re.I))  # noqa: E731
    p.notes += [k for k, rx in (("sunrise", rules.SEE_SUNRISE), ("sunset", rules.SEE_SUNSET), ("night", rules.NIGHT_VIEW)) if wants(rx)]
    ages = [int(a or b or c) * 12 if a or b or c else int(d or e or g) for a, b, c, d, e, g in re.findall(rules.AGE, p.text, re.I)]
    if ages and min(ages) < 13 * 12 and ("children" in p.traits or not re.search(rules.NOT_CHILD_AGE, p.text, re.I)):
        n = min(ages)
        p.notes.append(f"age:{n // 12}" if n >= 12 else f"months:{n}")  # 어린 나이에 무료로 들어가는 곳을 알려 준다
        asking = re.search(rules.ASK, p.text, re.I) and not re.search(f"{rules.OUTING}|{rules.PLAN}|{rules.PLEASE}", p.text, re.I)  # '36개월 아기는 무료예요?'
        if not plan and not asking and "children" not in p.traits:
            put("children", 1)

    # 사람과 돈
    for k in ("adults", "children", "weather", "pace", "easy_walk", "indoor_only", "thrifty"):
        if k in p.traits:
            put(k, p.traits[k])
        if f"more_{k}" in p.traits:
            put(k, max(int(k == "adults"), getattr(cond, k) + p.traits[f"more_{k}"]))  # '한 명 더 왔어'
    if re.search(rules.NO_BUDGET, p.text, re.I):
        put("budget", None)
    elif re.search(rules.FOREIGN, p.text, re.I) and not re.search(rules.WON, p.text, re.I):
        p.notes.append("currency")
    for m in of("money", "group", "each")[-1:]:
        people = f.get("adults", cond.adults) + f.get("children", cond.children)
        put("budget", m.value * (people if m.role == "each" else 1))
        if m.role == "each" and people > 1:
            p.notes.append("each")

    # 떠나는 곳, 끝나는 곳, 둘러볼 곳
    for m in (of("town", "from") + of("sight", "from") + of("stop", "from"))[:1]:
        put("start_place", m.value)
    for m in (of("town", "to") + of("sight", "to"))[:1]:
        put("finish", m.value)
    for m in of("area", "area"):
        more("regions", m.value)
    for m in of("sight", "skip", "other"):
        if m.value in store.places and re.search(rules.SIMILAR, p.text[m.b : m.b + 60], re.I):
            for v in store.places[m.value]["interests"][:1]:
                more("interests", v)  # '저번에 간 미술관 같은 데'
    for m in [] if f.get("regions") else of("town", "area") + of("sight", "area"):
        more("regions", store.region_of(m.value))
    if re.search(rules.ANYWHERE, p.text, re.I) and "regions" not in f:
        put("regions", [])
    _keep_away(p, store, cond, plan, of, put)
    if "start_place" not in f and re.search(rules.ARRIVE, p.text, re.I) and not any(m.kind == "time" and m.role == "other" and re.search(roles.FLY_IN, p.text[m.b : m.b + 20]) for m in p.mentions):
        put("start_place", "airport")
    lodging = next((m for m in of("town", "to") if re.match(rf"\s*(?:쪽|근처)?\s*{roles.INN}\s*(?:에|로|으로)?\s*(?:다시\s*)?(?:돌아|복귀|들어)", p.text[m.b : m.b + 24])), None)
    if lodging and "start_place" not in f and not plan:  # '성산 숙소로 돌아와야 해요'면 나선 곳도 그 숙소다
        put("start_place", lodging.value)
        put("finish", "start")
    if "finish" not in f and f.get("start_place") and re.search(roles.CRUISE, p.text, re.I):
        put("finish", "start")
    if "finish" not in f and re.search(rules.RETURN, p.text, re.I) and not re.search(rules.NO_RETURN, p.text, re.I):
        put("finish", "start")
    if "regions" not in f and (not plan or f.get("day", cond.day) != cond.day and re.search(rules.ANOTHER, p.text, re.I)) and f.get("start_place") not in (None, "airport"):
        put("regions", [store.region_of(f["start_place"])])
        src["regions"] = src["start_place"]
        p.guessed.add("regions")

    _edit_stops(p, plan, store)
    changed = _food_swap(p, plan)
    _time_stops(p, cond, plan, store)

    # 음식과 끼니와 취향
    for m in of("food", "want", "avoid"):
        if m.value == "vegetarian":
            more("food", "vegetarian")
        elif m.value == "meat":
            if m.role == "avoid" and any(x.value == "seafood" and x.role == "want" for x in of("food", "want")):
                for v in ("pork", "beef", "chicken"):
                    more("food_avoid", v)  # 고기는 안 먹지만 해산물은 먹는다
            elif m.role == "avoid":
                more("food", "vegetarian")
            else:
                for v in ("pork", "beef"):
                    if not any(x.value == v and x.role == "avoid" for x in of("food", "avoid")):
                        more("food", v)  # '고기로 바꿔 줘'
        elif not (m.role == "want" and any(x.value == m.value for x in of("food", "avoid"))):
            more("food" if m.role == "want" else "food_avoid", m.value)
    p.black = []
    if "vegetarian" not in f.get("food", []):
        moved = set()
        for m in of("food", "want"):  # '점심은 해산물로, 저녁은 흑돼지로'처럼 끼니를 밝혔으면 그 끼니에만 건다
            meal = near_meal(p, m) or changed
            if m.value == "pork" and re.search(rules.BLACK_PORK, p.text[max(0, m.a - 2) : m.b], re.I):
                p.black += [meal] if meal else ["lunch", "dinner"]
            if meal and m.value in f.get("food", []):  # '점심은 돈가스, 저녁은 흑돼지'처럼 두 끼니가 같은 갈래일 수도 있다
                moved.add(m.value)
                if m.value not in f.setdefault("food_at", {}).setdefault(meal, []):
                    f["food_at"][meal].append(m.value)
                src["food_at"] = "rule"
        if moved:
            f["food"] = [x for x in f["food"] if x not in moved]
        if not f.get("food", True):
            del f["food"]
    if "vegetarian" in f.get("food", []):
        f["food"] = ["vegetarian"]
        f.pop("food_avoid", None)  # 채식이면 고기와 해산물은 저절로 빠진다
    if "lunch" in p.traits:
        put("lunch", p.traits["lunch"])
    for m in of("meal", "yes", "no"):
        put(m.value, m.role)
    for meal in [*f.get("meal_at", {}), *f.get("food_at", {})]:
        put(meal, "yes")
    for meal in [x[8:] for x in p.notes if x.startswith("no_meal:")]:  # 없는 저녁을 늦춰 달라고 했을 때는 없다고만 알린다
        f.pop(meal, None)
    loved = {m.value for m in of("taste", "want")}
    hated = {m.value for m in of("taste", "avoid") if not (m.value in loved and re.fullmatch(r"박물관|museums?|博物馆", m.text, re.I))}  # '전통은 좋은데 박물관은 말고'
    p.unwanted = sorted(hated)
    dusk = plan and "sunset" in p.notes  # 짜 둔 일정에 노을을 보고 싶다고 한 말은 사진 명소를 더 넣자는 말이 아니다
    for m in [x for x in of("taste", "want") if not (dusk and re.fullmatch(r"노을|일몰|석양|sunsets?|日落|夕阳|晚霞", x.text, re.I))]:
        if m.value not in hated:
            more("interests", m.value)
    for v in p.likes:
        if v not in hated:
            more("interests", v, by="model")
    for m in of("taste", "avoid"):
        if m.value in AVOID_OF:
            more("avoid", AVOID_OF[m.value])
    if p.traits.get("no_outdoor"):
        more("avoid", "outdoor", by=p.source.get("no_outdoor", "rule"))
    if f.get("children") and not (plan and cond.children) and "kids" not in f.get("interests", []):
        f["interests"] = ["kids", *f.get("interests", [])]
        src.setdefault("interests", src.get("children", "rule"))
    if plan and not p.extend and "end" not in f and re.search(rules.FINISH_EARLY, p.text, re.I) and not any(m.kind in ("sight", "stop") for m in p.mentions):
        p.notes.append("early")  # 몇 시까지인지 되묻는다. 숙소에서 쉬겠다는 말이니 조용한 곳을 찾는 취향도 아니다
        f["interests"] = [x for x in f.get("interests", []) if x != "healing"]
        if not f["interests"]:
            del f["interests"]
    else:
        wished = any(m.kind in ("taste", "food", "meal") and m.role != "other" and m.value != "healing" for m in p.mentions)  # '카페에서 좀 쉬고 싶어'는 곳을 줄여 달라는 말이 아니다
        if plan and not p.edits and not p.extend and not wished and "pace" not in f and rules.tired(p.text):
            put("pace", "relaxed")
    p.source = {**{k: v for k, v in p.source.items() if k in p.traits}, **{k: src.get(k, "rule") for k in [*f, *(["end"] if p.extend else [])]}}


def _keep_away(p: Parsed, store: Store, cond: Conditions, plan: dict | None, of, put) -> None:
    """가지 않겠다고 한 쪽을 빼고 남는 지역으로 정한다.

    '서쪽'이나 '서귀포', '제주시'처럼 지역 전체를 가리키는 말이면 그 지역을 빼고, 협재나 중문처럼 동네 이름이면 그 둘레의 장소만 뺀다.
    """
    whole = {r["hub"]: k for k, r in REGIONS.items()} | {"seogwipo": "south"}
    part = {"hyeopjae", "seongsan"}  # 지역의 중심으로 쓰지만 동네 이름이기도 하다
    for m in of("area", "avoid") + of("town", "avoid"):
        if m.kind == "area" or m.value in whole and m.value not in part:
            p.away.append(m.value if m.kind == "area" else whole[m.value])
        else:
            inside = {s["id"] for s in plan["stops"]} if plan else set()
            for i in store.around(m.value):
                if i in inside:
                    p.edits.append({"op": "remove", "id": i, "town": m.value})  # 그 동네의 방문은 일정에서 뺀다
                else:
                    p.refused.append(i)
            p.notes.append(f"town:{m.value}")
    p.away = [r for r in dict.fromkeys(p.away) if r not in p.fields.get("regions", [])]
    if not p.away:
        return
    now = p.fields.get("regions") or (cond.regions if plan else []) or list(REGIONS)
    left = [r for r in now if r not in p.away]
    if len(left) < len(now):
        put("regions", left or [r for r in REGIONS if r not in p.away])


def near_meal(p: Parsed, m: Mention) -> str | None:
    """이 말과 같은 마디에서 말한 끼니. '저녁은 전복죽집에서'의 전복죽집은 저녁이다. 끼니를 거른다는 말은 세지 않는다."""
    c = roles.around(p.text, m)
    a, b = m.a - len(c.before), m.b + len(c.after)
    meals = [x for x in p.mentions if x.kind == "meal" and a <= x.a and x.b <= b and x.role != "no"]
    if not meals:
        return None
    if len(meals) > 1:  # '점심은 흑돼지 저녁은 해산물', 'pork for lunch and seafood for dinner'처럼 끼니와 음식을 번갈아 말하면 그 차례대로 짝짓는다
        first = min((x for x in p.mentions if x.kind == m.kind and a <= x.a), key=lambda x: x.a)
        pair = [x for x in meals if x.b <= m.a][-1:] if meals[0].a < first.a else [x for x in meals if x.a >= m.b][:1]
        if pair:
            return pair[0].value
    near = min(meals, key=lambda x: (min(abs(x.b - m.a), abs(x.a - m.b)), x.a))
    return near.value


def _food_swap(p: Parsed, plan: dict | None) -> str | None:
    """'점심 식당을 흑돼지집으로 바꿔 줘'의 흑돼지는 바꾸는 그 끼니에 먹겠다는 음식이다. 바꾸는 끼니를 돌려준다."""
    foods = [m for m in p.mentions if m.kind == "food" and m.role in ("want", "other") and (re.search(rules.FOOD_INTO_AFTER, p.text[m.b :], re.I) or re.search(rules.FOOD_INTO_BEFORE, p.text[: m.a], re.I))]
    free = [e["id"] for e in p.edits if e["op"] == "swap" and not e.get("to")]
    meals = {s["id"]: s["meal"] for s in plan["stops"] if s["kind"] == "meal"} if plan else {}
    if not foods or free and not {*free} <= meals.keys():
        return None
    for m in foods:
        m.role = "want"
    return meals[free[0]] if free else None


def several_days(p: Parsed, plan: dict | None, dated: bool) -> bool:
    """하루가 넘는 일정을 짜 달라는 말인가. 여러 날 머물면서 하루만 짜 달라고 하거나, 지난 며칠을 말한 것은 아니다."""
    has = lambda rx: bool(re.search(rx, p.text, re.I))  # noqa: E731
    if has(rules.A_WEEK) and not dated and not has(rules.ONE_OF_DAYS):
        return not plan or has(rules.PLAN) or has(rules.MAKE_DAYS)
    return has(rules.SEVERAL_DAYS) and (not has(rules.ONE_OF_DAYS) or has(rules.NEXT_DAYS)) and (not plan or has(rules.PLAN) or has(rules.MAKE_DAYS))


def _edit_stops(p: Parsed, plan: dict | None, store: Store) -> None:
    """이름난 곳의 쓰임을 일정에 넣고 빼고 바꾸는 일로 옮긴다. 일정에 이미 있는 곳을 넣어 달라는 말은 앞으로도 지키라는 뜻이다."""
    ids = lambda kind, *want: list(dict.fromkeys(m.value for m in p.mentions if m.kind == kind and m.role in want))  # noqa: E731
    visit, stay = ids("sight", "visit"), ids("stop", "visit")
    swap, gone = ids("stop", "replace"), ids("stop", "remove")
    past = {m.value for m in p.mentions if m.past}
    skip = ids("sight", "skip")
    p.been = [i for i in skip if i in past] + [i for i in gone if i in past]
    for m in p.mentions:  # '박물관은 영 취향 아니야'는 그 방문만이 아니라 박물관이 싫다는 말이다
        kind = next((k for k, rx in rules.GENERIC.items() if re.fullmatch(rx, m.text, re.I)), None) if m.kind == "stop" and not m.named and m.role == "remove" else None
        if kind in rules.DISLIKED_KIND and re.search(rules.REFUSE_AFTER, p.text[m.b :], re.I):
            p.fields.setdefault("avoid", []).append(rules.DISLIKED_KIND[kind])
            p.source["avoid"] = "rule"
    refused = [i for i in skip if i not in past]
    meals = {m.value: near_meal(p, m) for m in p.mentions if m.kind in ("sight", "stop") and m.value in store.restaurants}
    said = lambda i: {"meal": meals[i]} if meals.get(i) else {}  # noqa: E731
    asked = ids("sight", "ask")
    if len(swap) == 1 and not visit and len(asked) == 1:  # 'something else in that slot, Snoopy Garden maybe?'
        visit = asked
    same = set(swap) & set(stay)
    if same and len(swap) == 1:  # '2번을 동문시장으로 바꿔 줘'인데 2번이 바로 동문시장이다
        swap = []
    into = [i for i in (*visit, *stay) if i not in same]
    out = swap + gone
    if len(out) == 1 and len(visit) == 1:
        into = visit  # '해녀박물관은 두고 수족관 대신 비자림'. 두라고 한 곳은 바꿔 넣을 곳이 아니다
    if len(out) + len(refused) == 1 and len(into) == 1 and re.search(rules.SWAP_PAIR, p.text, re.I) and (out or not stay):
        p.edits.append({"op": "swap", "id": (out + refused)[0], "to": into[0], **said(into[0])})  # '수족관 말고 섭지코지'
        visit, stay, swap, gone, refused = [], [], [], [], []
    other = {m.value for m in p.mentions if m.kind == "stop" and not m.named and m.value in store.places and (re.search(r"^\s*(?:은|는)?\s*말고", p.text[m.b :]) or re.search(rules.OTHER_THAN, p.text, re.I))}
    p.edits += [{"op": "swap", "id": i, "to": None, **({"unlike": store.places[i]["category"]} if i in other else {})} for i in swap]  # '폭포 말고 다른 데'에 다른 폭포를 권하지 않는다
    p.edits += [{"op": "remove", "id": i} for i in gone if i not in swap]
    p.edits += [{"op": "add", "id": i, **said(i)} for i in (*visit, *stay)]
    p.refused += refused
    p.about = ids("sight", "ask") + ids("stop", "ask")


LONGER_BY = 30  # '더 오래 있고 싶어'라고만 했을 때 늘리는 시간


def _time_stops(p: Parsed, cond: Conditions, plan: dict | None, store: Store) -> None:
    """한 곳에 머무는 시간과 들르는 차례를 바꿔 달라는 말."""
    now = {s["id"]: s for s in plan["stops"]} if plan else {}
    names = [m for m in p.mentions if m.kind in ("sight", "stop") and m.role in ("visit", "keep", "from")]
    groups = roles._groups(p.text, [m for m in p.mentions if m.kind in ("sight", "stop")])
    stay, order = {}, []
    has = lambda rx, s: bool(re.search(rx, s, re.I))  # noqa: E731
    for m in names:
        if m.value not in store.places:
            continue
        before, _, near = groups.get(id(m), ("", "", ""))
        s = now.get(m.value)
        usual = s["end"] - s["start"] if s else store.places[m.value]["minutes"][1]
        spans = [x for x in p.mentions if x.kind == "span" and x.of == m.value]
        if spans:
            x = spans[-1]
            stay[m.value] = x.value if x.role == "stay" else usual + x.value * (1 if x.role == "longer" else -1)
        elif has(rules.STAY_MORE, near) or has(rules.STAY_MORE_BEFORE, before) or not m.named and has(rules.RIGHT_HERE, p.text):
            stay[m.value] = usual + LONGER_BY
        elif has(rules.STAY_LESS, near) or has(rules.STAY_LESS_BEFORE, before):
            stay[m.value] = max(15, min(store.places[m.value]["minutes"][0], usual - 15))
        if m.role != "from":
            meal = re.search(rules.MEAL_SIDE, near, re.I) or re.search(rules.MEAL_SIDE_BEFORE, before, re.I)
            if has(rules.SPOT_AFTER["last"], near) or has(rules.SPOT_BEFORE["last"], before):
                order.append(("*", m.value))
            elif has(rules.SPOT_AFTER["first"], near) or has(rules.SPOT_BEFORE["first"], before):
                order.append((m.value, "*"))
            elif meal:
                name = "dinner" if has(r"저녁|dinner|supper|晚", meal.group()) else "lunch"
                order.append((m.value, name) if has(r"전|before|前", meal.group()) else (name, m.value))
    ids = list(dict.fromkeys(m.value for m in p.mentions if m.kind == "stop"))
    if not order and plan and has(rules.REORDER, p.text):
        if len(ids) == 2:  # '두 번째랑 세 번째 순서 바꿔 줘'
            a, b = sorted(ids, key=lambda i: now[i]["start"])
            order.append((b, a))
        elif not p.edits:
            p.notes.append("order")
    if stay:
        p.fields["stay"] = {k: max(15, min(300, v)) for k, v in stay.items()}
        p.edits += [{"op": "add", "id": i} for i in stay if i not in now and i not in {e["id"] for e in p.edits}]
    if order:
        p.fields["order"] = order


def _intent(text: str, plan: dict | None, p: Parsed) -> str:
    """plan 새 일정, edit 고치기, ask 질문, chat 인사와 혼잣말. unsure는 규칙으로 정하지 못했다는 뜻이다."""
    has = lambda rx: bool(re.search(rx, text, re.I))  # noqa: E731
    if has(rules.CHAT):
        return "chat"
    alone = not p.edits and not p.extend and not p.about and not set(p.fields) - {"interests", "food", "day", "weather"}
    here = any(m.kind in ("sight", "stop", "town", "area") for m in p.mentions) or has(rules.JEJU)
    if alone and (has(rules.CAPABLE) and "weather" not in p.fields or not here and has(rules.OFF_TOPIC) and not has(rules.TRIP)) or not p.edits and not here and rules.other_city(text):
        return "chat"  # 이 서비스가 무엇을 하는지 묻거나 제주 여행과 상관없는 말
    asks = has(rules.PLEASE) or has(rules.PLAN) or has(rules.WISH)
    if has(rules.SEASON) and not asks and not p.edits and not set(p.fields) - {"day", "food", "interests"} or has(rules.INTRO) and not has(rules.PLAN) and not has(rules.WISH) and not p.edits and not set(p.fields) - {"children", "adults", "interests"} or has(rules.THANKS) and has(rules.LOOKING_BACK) and not has(rules.PLEASE) and not has(rules.WISH) or re.search(r"\bjokes?\b|농담|笑话", text, re.I):
        return "chat"
    if p.undo:
        return "edit" if plan else "chat"
    last = lambda rx: max((m.start() for m in re.finditer(rx, text, re.I)), default=-1)  # noqa: E731
    planning, said = has(rules.PLAN), set(p.fields)
    begging = has(rules.PLEASE) or last(rules.WISH) > last(rules.ASK)  # '…그게 됩니까. 골목도 구경하고 싶어요'
    asking = has(rules.ASK)
    still = not p.edits and not p.extend  # 일정을 고쳐 달라는 말을 읽지 못했다
    if plan and still and not said and has(rules.SHOW_PLAN) or still and not said - {"interests", *(() if plan else ("thrifty",))} and has(rules.EAT_ASK) and not has(rules.TRIP):
        return "ask"
    if still and not begging:
        if has(rules.THANKS) and not has(rules.ADD_ANY) and (not said - {"day", "interests"} if plan else not planning or has(rules.LOOKING_BACK)):
            return "chat"  # '고마워. 일정 좋다'. 일정이 있을 때 '고마워. 근데 비가 와'는 고치는 말이다
        if not planning and (p.again or has(rules.ABOUT_BOT)) and not said - {"interests"}:
            return "chat"
    if has(rules.MUSING) and not has(rules.PLEASE) and not planning and not p.edits:
        return "chat"
    if p.fresh:
        return "plan"
    if not said and plan and any(x in ("early", "days") or x.startswith(("shift:", "no_meal:")) for x in p.notes):
        return "edit"
    if still and (has(rules.SUNSET_ASK) or has(rules.SUNRISE_ASK)) and said <= {"day", "interests", "regions"} and not begging and not planning:
        return "ask"  # '해가 지는 시간은?'
    if still and has(rules.ASK_WIND) and said <= {"day", "interests"} and not has(rules.TRIP):
        return "ask"  # '今天风大吗？去哪里好？'
    if plan and "meal_at" in said and any(m.kind == "time" and m.role == "meal" and roles.moved_meal(text, m) for m in p.mentions):
        return "edit"  # '점심 좀 일찍 먹을 수 있을까? 11시 반쯤'
    if not plan and still and "start" in said and asking and has(rules.TONIGHT) and not said & {"food", "food_at"}:
        return "plan"  # 'What can two of us do tonight?'
    if plan and ("stay" in said and not p.about or "thrifty" in said and rules.too_dear(text)):
        return "edit"  # '수족관에 한 시간 더 있으면 안 될까?', '좀 더 싸게 안 될까?'
    if not plan and still and asking and not begging and not planning and said and said <= {"children", "interests"} and "children" in said and not has(rules.OUTING):
        return "ask"
    if not plan and still and said <= {"interests", "regions"} and has(rules.SEE_SUNSET) and has(r"어디|\bwhere\b|哪") and not begging:
        return "ask"
    if still and said == {"interests"} and has(rules.REMARK) and not asks and not asking and not planning:
        return "chat"
    where = rules.WHERE_GO + (f"|{rules.WHAT_TO_DO}" if "weather" in said else "")  # 'What should we do in Seogwipo on a rainy day?'
    rest = re.sub(where, " ", text, flags=re.I)  # 'where can we go'의 can we는 부탁이 아니다
    if not plan and still and rest != text and not re.search(f"{rules.PLEASE}|{rules.WISH}|{rules.TRIP}", rest, re.I) and said <= {"weather", "interests", "regions", "start_place"}:
        return "ask"  # '비 오면 서귀포에서 어디 가면 좋아?'
    if plan and still and said and said <= {"regions", "start_place"} and has(f"{rules.WHERE_GO}|{rules.WHAT_TO_DO}") and not has(rules.TRIP):
        return "ask"  # 일정을 두고 'What can we do in Seogwipo?'라고 물었다고 지금 일정을 바꾸지 않는다
    if still and asking and not begging and said <= {"day", "weather", "start_place", "finish", "regions", "now", "interests"}:
        if has(rules.JUST_ASK) and not has(rules.PROPOSE):
            return "ask"  # '내일 비 와?', '몇 시에 끝나?'
        if plan and has(rules.OF_PLAN) and not has(rules.PROPOSE) and p.fields.get("day", date.fromisoformat(plan.get("day", "2000-01-01"))).isoformat() == plan.get("day", "2000-01-01"):
            return "ask"  # '오늘 일정은 모두 얼마야?'
    if plan and has(rules.ANOTHER) and said & {"day", "regions", "start_place"}:
        return "plan"  # '31일 것도 하나 짜 줘'
    if p.replan and plan:
        return "plan"  # 조건은 지키고 다시 짠다
    if (p.edits or p.extend) and not (asking and not begging and not p.extend and "order" not in said and all(e["op"] == "add" for e in p.edits)):
        return "edit" if plan else "plan"
    if p.other:
        return "edit" if plan else "plan"
    if said and said <= {"food", "lunch", "dinner", "food_avoid", "interests"} and said & {"food", "lunch", "dinner"} and (asking or planning) and not has(rules.TRIP):
        if plan and (has(rules.MEAL_SWAP) if asking else has(rules.MEAL_CHANGE) or not has(rules.RESTAURANT_ASK)):
            return "edit"  # '점심은 해산물로 부탁해요'
        return "ask"  # 먹을 곳만 물었다
    if (planning or begging) and not p.about and (said or not asking or not plan):
        # 일정이 있는데 지역도 날짜도 새로 말하지 않았으면 지금 일정을 고치는 말로 본다
        moved = has(rules.SHIFT) or not planning or has(rules.SAME_TRIP) and not said & {"regions", "start_place"} or p.fields.get("start_place") in {s["id"] for s in (plan or {}).get("stops", [])}
        return "plan" if not plan or said & {"regions", "day", "start_place"} and not moved else "edit"
    if not plan and said - {"weather"} and (has(rules.PROPOSE) or planning and len(said) > 2):
        return "plan"  # 'We have until 8pm. What should we see?'
    if asking and not begging and (plan or p.about or p.missing or len(said - {"day", "weather"}) < 2):
        return "ask"
    if said or p.refused or p.away or p.been:
        return "edit" if plan else "plan"
    return "ask" if p.missing or p.about and not asking else "unsure"


# 모델 ----------------------------------------------------------------------

def unread(p: Parsed) -> bool:
    """찾은 말과 처리한 조건을 걷어 내고도 뜻있는 말이 남았는지."""
    return len(tokens(leftover(blank(p.text, p.mentions)))) >= 3


async def by_model(p: Parsed, llm: "Ollama", model: str) -> list[dict] | None:
    """규칙이 모르는 말로 적은 취향을 모델에게 찾게 한다. 물을 것이 없으면 None이다."""
    if p.undo or p.intent in ("ask", "chat") or not unread(p):
        return None
    found = (await llm.chat_json(model, prompts.wishes(p.text), prompts.WISHES)).get("wishes")
    return [x for x in found if isinstance(x, dict)] if isinstance(found, list) else []


def merge(p: Parsed, found: list[dict] | None, store: Store, cond: Conditions, plan: dict | None) -> Parsed:
    """모델이 찾은 취향을 규칙의 결과에 보탠다. 받지 않은 것은 fixes에 남긴다."""
    p.raw = found
    known = {m.value for m in p.mentions if m.kind == "taste"}
    for x in found or []:
        words, tag = str(x.get("words", "")).strip(), x.get("tag")
        if tag == "healing" and re.search(r"느긋|천천히|여유|쉬엄|\bslow|relaxed|慢慢|悠闲", words, re.I) and p.traits.get("pace"):
            continue  # 느긋하게 다니겠다는 말은 속도로 이미 읽었다
        if plan and any(re.search(m["match"], words, re.I) for m in p.missing):
            continue  # '한라산 정상 넣어 줘'는 자료에 없는 곳의 이름이다
        if tag in INTERESTS and tag not in known:
            if _wanted(p, words):
                p.likes.append(tag)
                known.add(tag)
            else:
                p.fixes.append({"words": words, "tag": tag})
    if p.likes:
        compose(p, store, cond, None if p.fresh else plan)
    if p.intent == "unsure":
        p.intent = ("edit" if plan else "plan") if p.likes else "ask" if re.search(rules.ASK, p.text, re.I) else "chat"  # '哪里可以换钱？'처럼 묻는 말을 인사로 받으면 지어낸 답이 나온다
    return p


def _wanted(p: Parsed, words: str) -> bool:
    """모델이 찾은 말을 취향으로 받아도 되는가. 글에 그대로 있고, 규칙이 이미 가린 말과 겹치지 않으며, 싫다거나 지난 일이라는 말이 아니어야 한다."""
    a = p.text.lower().find(words.lower())
    b = a + len(words)
    if len(words) < 2 or a < 0 or any(m.a < b and a < m.b for m in p.mentions):
        return False
    m = Mention(a, a + 2, "taste", None, p.text[a : a + 2])
    return roles.taste(p.text, m, roles.around(p.text, m))[0] == "want"
