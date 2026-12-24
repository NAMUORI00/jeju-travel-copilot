"""글에서 시각, 날짜, 돈, 장소, 음식, 취향을 가리키는 말을 모두 찾는다.

여기서는 말과 그 값만 찾는다. '네 시'가 출발인지 비행기 시각인지는 roles.py가 가린다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache

from . import rules
from .config import DATA
from .store import Store


@dataclass
class Mention:
    a: int
    b: int
    kind: str  # time | span | day | money | town | area | sight | stop | food | taste | meal
    value: object
    text: str
    role: str | None = None  # 이 글에서 쓴 뜻. 시각은 start, end, now, meal, flight_out, flight_in, 이름난 곳은 visit, skip, from, to, area, ask처럼 종류마다 다르다
    sure: bool = False  # 규칙이 뚜렷한 근거로 쓰임을 정했는지
    named: bool = True  # 이름으로 불렀는지. '수족관', '마지막 곳'처럼 돌려 부르면 False
    of: str | None = None  # 함께 말한 끼니나 장소. '저녁은 7시에'의 7시는 dinner, '수족관에서 한 시간만'의 한 시간은 그 장소의 것이다
    past: bool = False  # 다녀왔다는 말인지


# 번체와 광둥어 -------------------------------------------------------------

CANTONESE = [("聽日", "明天"), ("听日", "明天"), ("我哋", "我们"), ("佢哋", "他们"), ("而家", "现在"), ("嗰邊", "那边"), ("嗰边", "那边"), ("行唔到", "走不到"), ("寻日", "昨天"), ("尋日", "昨天"), ("唔", "不"), ("冇", "没"), ("嘅", "的"), ("喺", "在"), ("嚟", "来"), ("閂", "关"), ("闩", "关"), ("啲", "些"), ("係", "是"), ("返到", "回到"), ("返去", "回去"), ("返酒店", "回酒店"), ("不返", "不回"), ("影多", "拍多"), ("影相", "照相"), ("靚", "靓")]


@lru_cache(maxsize=1)
def _hant() -> dict[int, str]:
    old, new = (DATA / "hant.txt").read_text(encoding="utf-8").split("\n")[:2]
    return str.maketrans(old, new)


def plain(text: str) -> str:
    """번체와 광둥어를 같은 길이의 간체로 바꾼다. 한글이 섞인 글은 그대로 둔다."""
    if not re.search(r"[一-鿿]", text) or re.search(r"[가-힣]{2}", text):
        return text
    for old, new in CANTONESE:
        text = text.replace(old, new)
    text = re.sub(r"同(?=老公|老婆|女|男|朋友|爸|妈|媽|我)", "和", text)
    return text.translate(_hant())


# 찾기 ----------------------------------------------------------------------

FLAGS = re.I | re.A  # \\b가 로마자와 숫자의 끝만 보게 한다. 그래야 'shopping은'이나 '跟shopping'의 shopping을 찾는다
ZH_JUNGMUN = r"(?:(?<=在)|(?<=从)|(?<=去)|(?<=到)|(?<=住)|(?<=回))中文(?!说|回|写|版|名|吗|讲)|中文(?=这边|那边|附近|酒店|民宿|出发|一带|站|景区|海)"  # 중국어를 뜻하는 中文과 가려 중문을 찾는다

SPANS = [
    (rf"({rules.KO_N}|{rules.SINO}|두어|서너)\s*시간\s*(반)?", 60), (rf"(\d{{1,3}}|{rules.SINO})\s*분(?!\s*(?:이(?:서|랑)|께|들|을\s*모|만\s*보|정도의\s*손))", 1),
    (rf"\b({rules.EN_N}|an?|another|half an|\d\.5|couple (?:of|more))(?:\s+(?:more|extra))?(?:\s+and\s+(?:a\s+)?(half))?\s*-?\s*(?:hours?|hrs?)\b(?:\s+and\s+a\s+(half))?", 60), (r"\b(\d{1,3}|ten|fifteen|twenty|thirty|forty|fifty)(?:\s+(?:more|extra))?\s*-?\s*(?:minutes?|mins?)\b", 1),
    (rf"(?<!这)(?<!中间)({rules.ZH_N}|半|(?<!这)几)\s*(?:多|来)?个?(半)?多?(?:小时|钟头)|({rules.ZH_N})个(半)?钟(?!头)", 60), (rf"({rules.ZH_N}|\d{{1,3}})\s*分钟", 1),
]
WORD_N = {"half an": 0.5, "半": 0.5, "couple of": 2, "couple more": 2, "another": 1, "두어": 2, "서너": 3, "几": 3, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
ALL_DAY = [(r"반나절|\bhalf[ -]?(?:a[ -])?day\b|半天", 240), (r"하루\s*종일|온종일|당일치기|하루\s*(?:코스|일정|여행)|\ball day\b|\bfull[ -]day\b|\bone full day\b|(?<!\d )(?<!\d-)(?<!two )(?<!two-)(?<!three )(?<!three-)\bday trip\b|\bwhole day\b|\bone[ -]day\b|一整天|整天(?!都?[跟和说讲问吵闹])|一日游", 540), (r"\b(?:an? |another )?(?:extra |additional |more )?half[- ]hour\b", 30)]
AHEAD = {"하루": 1, "이틀": 2, "사흘": 3, "나흘": 4, "닷새": 5}
DAYS = [
    (r"글피|大后天", 3), (r"내일\s*모레|모레|day after tomorrow|后天", 2), (r"내일|(?<![가-힣])낼|\btmrw?\b|\btomm?orr?ow\b|明天|明日|明儿|明早|明晚", 1),
    (r"오늘|\btoday\b|\btonight\b|\bthis (?:morning|afternoon|arvo|evening)\b|今天|今日|今晚|今儿", 0), (r"어제|어젯밤|그저께|\byesterday\b|\blast night\b|昨天|昨日|昨晚|前天", -1),
]
AREAS = {
    "east": r"동쪽|(?:(?<![가-힣])|제주)동부(?!터)|\beast(?:ern)?\b|东部|东边|东线|济州东(?!门)|东面", "west": r"서쪽|(?:(?<![가-힣])|제주)서부(?!터)|\bwest(?:ern)?\b|西部|西边|西线|济州西(?!归)|西面",
    "south": r"남쪽|(?:(?<![가-힣])|제주)남부(?!터)|\bsouth(?:ern)?\b(?! korea)|南部|南边|南面", "jeju-si": r"\b(?:in|around|within) the city\b|\bdowntown\b|(?<!서귀포)(?<!서귀포 )시내(?=\s*(?:위주|만|에서|쪽|안))|(?<!西归浦)市区|북쪽|(?:(?<![가-힣])|제주)북부(?!터)|\bnorth(?:ern)?\b|北部|北边",
}
MEALS = {
    "lunch": r"점심(?:\s*(?:식사|밥))?(?!\s*(?:때|시간|무렵|쯤|나절))|\blunch\b|午饭|午餐|中饭|中午(?!那|的)(?=[^，。]{0,6}(?:吃|顿|面|饭|嗦))",
    "dinner": r"(?:夜晚|晚上)(?=食)|저녁(?:\s*(?:식사|밥))?(?!\s*에(?![^.!?]{0,14}(?:먹|식사|고기|회)))(?!\s*(?:때|시간|무렵|쯤|전(?:에|까지)|에\s*(?:도착|돌아)|\S{0,2}\s*(?:\d|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s*시))|\b(?:dinner|supper)\b|晚饭|晚餐|晚上(?=[^，。]{0,4}(?:吃|顿))",
}


def _spans(text: str) -> list[tuple]:
    out = []
    for rx, unit in SPANS:
        for m in re.finditer(rx, text, re.I):
            groups = [g for g in m.groups() if g]
            word = groups[0].lower()
            n = WORD_N.get(word) or (float(word) if re.fullmatch(r"\d\.5", word) else rules.num(word))
            half = any(re.fullmatch("반|半|half", g, re.I) for g in groups[1:])
            out.append((m.start(), m.end(), "span", int(n * unit + (30 if half else 0))))
    for rx, minutes in ALL_DAY:
        out += [(m.start(), m.end(), "span", minutes) for m in re.finditer(rx, text, re.I)]
    return out


def _days(text: str, today: date) -> list[tuple]:
    low, out = text.lower(), []

    def put(m: re.Match, day: date | None) -> None:
        if day and not any(a < m.end() and m.start() < b for a, b, *_ in out):
            out.append((m.start(), m.end(), "day", day))

    for rx, month, day in rules.HOLIDAYS:
        for m in re.finditer(rx, low):
            put(m, rules._date(today, month, day))
    for m in re.finditer(r"(\d{1,2})\s*[월月]\s*(\d{1,2})(?:\s*[일日号]|(?=\s*天气))", text):
        put(m, rules._date(today, int(m[1]), int(m[2])))
    for m in re.finditer(rf"\b({rules.MONTHS})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b|\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({rules.MONTHS})\b", low):
        name = (m[1] or m[4])[:3]
        put(m, rules._date(today, "janfebmaraprmayjunjulaugsepoctnovdec".index(name) // 3 + 1, int(m[2] or m[3])))
    for rx, n in DAYS:
        for m in re.finditer(rx, low):
            put(m, today + timedelta(n))
    for m in re.finditer(rf"({rules.KO_N})\s*일\s*(?:뒤|후|있다가)|({'|'.join(AHEAD)})\s*(?:뒤|후)|\bin ({rules.EN_N}) days\b|({rules.ZH_N})天(?:之?后|以后)", low):
        put(m, today + timedelta(AHEAD.get(m[2]) or rules.num(next(g for g in m.groups() if g))))
    for i, rx in enumerate(rules.WEEKDAYS):
        for m in re.finditer(rf"(다음\s*주\s*|\bnext\s+|下个?)?(?:{rx})", low):
            put(m, today + timedelta((7 - today.weekday()) + i if m[1] else (i - today.weekday()) % 7))
    for m in re.finditer(r"(?<![\d박月월])(?<!박 )(\d{1,2})\s*일(?!\s*(?:동안|간|째|정도|치|차|권|곱|뒤|후|있다))|(?<![\d月])(\d{1,2})\s*[号日](?!线|楼|店|门)|\bthe (\d{1,2})(?:st|nd|rd|th)\b(?! (?:stop|place|one|floor|birthday|wedding|time))", low):
        n = int(next(g for g in m.groups() if g))
        if 1 <= n <= 31:
            put(m, rules._date(today, today.month if n >= today.day else today.month % 12 + 1, n))
    return out


def _money(text: str) -> list[tuple]:
    out = []

    def put(m: re.Match, won: float) -> None:
        if won >= 3000 and not any(a < m.end() and m.start() < b for a, b, *_ in out):
            out.append((m.start(), m.end(), "money", int(won)))

    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:만|万)\s*(?:(\d)\s*[천千])?\s*(?:원|韩元|韩币|韩圆|块)?", text):
        put(m, float(m[1]) * 10000 + int(m[2] or 0) * 1000)
    for m in re.finditer(rf"(?<![가-힣])({rules.SINO})?\s*만\s*(?:([일이삼사오육칠팔구])\s*천\s*)?\s*원", text):
        put(m, (rules._sino(m[1]) if m[1] else 1) * 10000 + rules.KO_SINO.get(m[2] or "", 0) * 1000)
    for m in re.finditer(rf"(?<![几十\d])({rules.ZH_N})万(?!多)\s*(?:韩元|韩币|韩圆|块)?", text):
        put(m, rules.num(m[1]) * 10000)
    for m in re.finditer(r"(?:₩|\bkrw\s*)\s*(\d[\d,]*)\s*(k\b)?|(\d[\d,]*)\s*(k|천|千|thousand)?\s*(?:원|won\b|krw\b|韩元|韩币)", text, re.I):
        put(m, int((m[1] or m[3]).replace(",", "")) * (1000 if m[2] or m[4] else 1))
    for m in re.finditer(r"\bhalf a million(?: won)?\b|\b(\d(?:\.\d)?)\s*million(?: won)?\b|\b(\d(?:\.\d)?)\s*lakh(?: won)?\b", text, re.I):
        put(m, float(m[1]) * 1e6 if m[1] else float(m[2]) * 1e5 if m[2] else 500000)
    return out


def generic(text: str, store: Store, stops: list[dict], found: list[dict]) -> list[dict]:
    """'수족관', '밥집'처럼 이름 대신 부른 말을 지금 일정의 방문에 잇는다. 짝이 하나일 때만 잇는다."""
    out = []
    free = lambda m: not any(x["a"] < m.end() and m.start() < x["b"] for x in found)  # noqa: E731
    other = lambda m: re.search(rules.ELSE_BEFORE + "$", text[: m.start()], re.I)  # noqa: E731
    for category, rx in rules.GENERIC.items():
        mine = [s["id"] for s in stops if s["kind"] == "place" and store.places[s["id"]]["category"] == category]
        m = re.search(rx, text, re.I)
        if len(mine) == 1 and m and free(m) and not other(m):
            out.append({"a": m.start(), "b": m.end(), "kind": "place", "id": mine[0]})
    for s in stops:  # '해녀 그거', '海女那个'처럼 이름의 앞머리로 부른 말
        ko, zh = store.name(s["id"], "ko").removeprefix("제주").strip()[:2], store.name(s["id"], "zh").removeprefix("济州")[:2]
        m = re.search(rf"{re.escape(ko)}\s*(?=그거|거기|그건|그\s*곳)|{re.escape(zh)}(?=那个|那边|那里|那儿|那家)", text)
        if m and free(m) and not any(s["id"] == x["id"] for x in (*found, *out)):
            out.append({"a": m.start(), "b": m.end(), "kind": s["kind"], "id": s["id"]})
    meals = [s for s in stops if s["kind"] == "meal" and s["status"] != "done"]
    said = {k for k, rx in MEALS.items() if re.search(rx, text, re.I)}
    # '저녁 식당 바꿔 줘'의 식당은 저녁을 먹을 곳이다. 끼니를 말하지 않았으면 다음에 갈 음식점으로 본다
    asked = [s for s in meals if s["meal"] in said] if said else meals
    for rid, rx in [*((s["id"], _short_name(store.restaurants[s["id"]])) for s in meals), *((s["id"], rules.MEAL_WORDS) for s in asked[:1])]:
        m = re.search(rx, text, re.I)
        if m and free(m) and rid not in {x["id"] for x in out}:
            out.append({"a": m.start(), "b": m.end(), "kind": "restaurant", "id": rid})
    return out


def _short_name(r: dict) -> str:
    """음식점을 줄여 부른 말. 이름에서 지점과 동네를 뺀 것, '고기국수집'처럼 메뉴로 부른 것, 영어와 중국어 이름의 뒷부분."""
    ko = [re.sub(r"^(?:제주로운|제주|원조|협재|교래)(?=..)", "", w) for w in r["ko"].split() if not w.endswith("점")]
    en, menu = r["en"].split(), r["menu"]
    names = [r"\s*".join(w) for w in ko if len(w) > 1]
    names += [r"\s*".join(menu["ko"].replace(" ", "")) + r"\s*(?:집|가게|식당)", rf"\b{re.escape(menu['en'])} (?:place|house|restaurant)\b", re.escape(r["zh"][-3:])]
    names += [rf"\b{re.escape(' '.join(en[-k:]))}\b" for k in {len(en) - 1, 2} if 0 < k < len(en)]
    return "|".join(names)


NOT_THIS_DISH = r"(?P<ko>[가-힣]{2,8})\s*말고\s*(?:좀\s*)?(?:다른|딴)|\b(?:something other than|anything but|instead of|not) (?:the |a )?(?P<en>[a-z]{3,}(?: [a-z]{4,})?)\b|(?:不(?:想|要)?吃|不要)(?P<zh>[一-鿿]{2,5}?)(?=[，。,]|换|想)"


def _serves(r: dict, word: str) -> bool:
    """이름이나 대표 메뉴에 이 말이 들어 있는가."""
    return any(word.lower().replace(" ", "") in x.lower().replace(" ", "") for x in (r["ko"], r["en"], r["zh"], *r["menu"].values()))


def _by_order(text: str, stops: list[dict]) -> list[tuple]:
    """'두 번째', '맨 끝', '마지막 두 곳'처럼 순서로 가리킨 방문."""
    out = []
    for rx, last in ((rules.FIRST_FEW, False), (rules.LAST_FEW, True)):
        for m in re.finditer(rx, text, re.I):
            n = min(rules.MANY[next(g for g in m.groups() if g).lower()], len(stops))
            ids = [s["id"] for s in (stops[len(stops) - n :] if last else stops[:n])]
            step = (m.end() - m.start()) / max(1, n)
            # 한마디가 여러 방문을 가리키므로 글자를 나누어 맡긴다. 나란히 붙어 있어 이어 말한 이름처럼 다뤄진다
            out += [(m.start() + round(i * step), m.start() + round((i + 1) * step), "stop", x) for i, x in enumerate(ids)]
    for rx in rules.ORDINAL:
        for m in re.finditer(rx, text, re.I):
            word = next((g for g in m.groups() if g), "last").lower()
            i = rules.NTH.get(word, 0)
            if stops and (i == -1 or i < len(stops)):
                out.append((m.start(), m.end(), "stop", stops[i]["id"]))
    return out


def _its_town(m: Mention, text: str, stops: list[dict], store: Store) -> str | None:
    """'협재는 빼 줘'의 협재가 일정에 있는 협재해수욕장인지. 화면에 보이는 이름이 그 동네 이름으로 시작하는 방문이 하나일 때만 잇는다."""
    names = {store.hubs[m.value][k].lower() for k in ("ko", "en", "zh")} | {m.text.lower()}
    hits = [s["id"] for s in stops if any(store.name(s["id"], k).lower().startswith(n) for k in ("ko", "en", "zh") for n in names if len(n) > 1)]
    after, before = text[m.b :], text[: m.a]
    drop = re.search(rf"{rules.REMOVE_AFTER}|{rules.REFUSE_AFTER}|^\s*(?:은|는|을|를)?\s*(?:다른|딴)", after, re.I) or re.search(rf"\b(?:{rules.REMOVE_WORDS}|replace|swap|change)\s*$|(?:去掉|删掉|删除|取消|把)\s*$", before, re.I)
    longer = re.search(r"^\s*(?:에서|에)?\s*[^.!?]{0,10}(?:시간|분|반)\s*(?:만\s*|정도\s*)?더\s*(?:있|머물|놀|보|구경|둘러)|^[^，。]{0,3}(?:多|再)(?:待|玩|留|逛)", after) or re.search(r"\b(?:more|extra|longer|another)\b[^.!?]{0,20}\b(?:at|in)\s*(?:the\s+)?$", before, re.I)
    return hits[0] if len(hits) == 1 and (drop or longer) else None


def _pointed(text: str, plan: dict | None, topic: list[str], gone: list[str], first: int) -> tuple[int, int, str, str | None] | None:
    """'거기', '그거', 'it'처럼 바로 앞에서 말한 곳을 가리키는 말. (자리, 장소, 정해진 쓰임)"""
    back = re.search(rules.PUT_BACK, text, re.I)
    if back and gone and first == len(text):
        return back.start(), back.end(), gone[0], "visit"
    if topic:
        m = re.search(rules.THERE, text, re.I)
        if m and m.start() < first:
            return m.start(), m.end(), topic[0], None
        if first < len(text):
            return None
        for rx, role in ((rules.BARE_ADD, "visit"), (rules.BARE_REMOVE, "remove"), (rules.ABOUT_IT, "ask")):
            m = re.search(rx, text, re.I)
            if m and not (role == "ask" and re.search(rules.OF_PLAN, text, re.I)):
                return m.start(), m.end(), topic[0], role
    now = next((s["id"] for s in (plan or {}).get("stops", []) if s["status"] == "now"), None)
    m = re.search(rules.RIGHT_HERE, text, re.I) if now else None
    return (m.start(), m.end(), now, "keep") if m and first == len(text) else None


def find(text: str, store: Store, plan: dict | None, today: date, topic: list[str] | None = None, gone: list[str] | None = None) -> list[Mention]:
    """글에 나온 말. 겹치면 앞선 종류가 이긴다: 장소 이름, 시각, 날짜, 돈, 시간 길이, 방면, 음식, 끼니, 취향.

    topic은 바로 앞에서 이야기한 장소, gone은 바로 앞 차례에 일정에서 빠진 장소다.
    """
    out: list[Mention] = []
    used = [False] * (len(text) + 1)

    def put(a: int, b: int, kind: str, value: object, named: bool = True) -> None:
        while a < b and text[a].isspace():
            a += 1
        while b > a and text[b - 1].isspace():
            b -= 1
        if a < b and not any(used[a:b]):
            used[a:b] = [True] * (b - a)
            out.append(Mention(a, b, kind, value, text[a:b], named=named))

    stops = plan["stops"] if plan else []
    inside = {s["id"] for s in stops}
    names = store.find_names(text, every=True)
    for m in names:
        put(m["a"], m["b"], "stop" if m["id"] in inside else "town" if m["kind"] == "hub" else "sight", m["id"])
    if not any(m["id"] == "jungmun" for m in names):
        for m in re.finditer(ZH_JUNGMUN, text):
            put(m.start(), m.end(), "town", "jungmun")
    for m in generic(text, store, stops, names):
        put(m["a"], m["b"], "stop", m["id"], False)
    if than := re.search(rules.OTHER_THAN, text, re.I):  # 여럿을 싸잡아 말해도 일정에 있는 그 종류를 바꾸자는 말이다
        kind = next((k for k, rx in rules.GENERIC.items() if any(re.fullmatch(rx, w, re.I) for w in (than[1], than[1] + "e", than[1] + (than[2] or "")))), None)
        mine = [s["id"] for s in stops if s["kind"] == "place" and s["status"] == "todo" and store.places[s["id"]]["category"] == kind]
        step = (than.end() - than.start(1)) / max(1, len(mine))
        for i, pid in enumerate(mine):
            put(than.start(1) + round(i * step), than.start(1) + round((i + 1) * step), "stop", pid, False)
            out[-1].role, out[-1].sure = "replace", True
    for x in _by_order(text, stops):
        put(*x, False)
    for m in out:
        if m.kind == "town" and stops and (hit := _its_town(m, text, stops, store)):
            m.kind, m.value, m.named = "stop", hit, False
    first = min((m.a for m in out if m.kind in ("sight", "stop")), default=len(text))
    if hit := _pointed(text, plan, topic or [], gone or [], first):
        a, b, pid, role = hit
        put(a, b, "stop" if pid in inside else "sight", pid, False)
        if role and out and out[-1].value == pid:
            out[-1].role, out[-1].sure = ("skip" if role == "remove" and pid not in inside else role), True
    for t in rules.read_times(text):
        put(t["pos"], t["to"], "time", t)
    for rows in (_days(text, today), _money(text), _spans(text)):
        for x in rows:
            put(*x)
    for m in re.finditer(NOT_THIS_DISH, text, re.I):  # '해장국 말고 다른 거 먹고 싶어'의 해장국은 일정에 있는 그 음식점이다
        g = next(k for k, v in m.groupdict().items() if v)
        if any(re.fullmatch(rx, m[g], re.I) for rx in rules.FOOD_WORDS.values()):
            continue  # '국수 말고 다른 거'는 국수를 빼 달라는 말이다
        meal = next((s["id"] for s in stops if s["kind"] == "meal" and s["status"] != "done" and _serves(store.restaurants[s["id"]], m[g])), None)
        if meal and not any(x.value == meal for x in out):
            put(m.start(g), m.end(g), "stop", meal, False)
        for x in out:
            if meal and x.value == meal and x.a < m.end(g) and m.start(g) < x.b:
                x.role, x.sure = "replace", True
    for area, rx in AREAS.items():
        for m in re.finditer(rx, text, FLAGS):
            put(m.start(), m.end(), "area", area)
    for kind, words in (("food", rules.FOOD_WORDS), ("meal", MEALS), ("taste", rules.INTEREST_WORDS)):
        for tag, rx in words.items():
            for m in re.finditer(rx, text, FLAGS):
                put(m.start(), m.end(), kind, tag)
    for m in re.finditer(r"(?<=[은는을를]\s)저녁(?=에\s*(?:$|[,.!]))", text):  # '해산물은 저녁에'의 저녁은 끼니다
        if any(x.kind == "food" and x.b == m.start() - 2 for x in out):
            put(m.start(), m.end(), "meal", "dinner")
    _other_meal(text, stops, out)
    return sorted(out, key=lambda m: m.a)


def _other_meal(text: str, stops: list[dict], out: list[Mention]) -> None:
    """'저녁 다른 데로', 'a different dinner'의 저녁은 끼니를 거르거나 넣는 말이 아니라 저녁을 먹을 곳을 바꾸는 말이다."""
    for m in out:
        meal = next((s["id"] for s in stops if s["kind"] == "meal" and s["meal"] == m.value and s["status"] != "done"), None) if m.kind == "meal" else None
        if meal and any(x.value == meal for x in out):
            continue
        if meal and (re.search(rules.NOT_FOR_US, text[m.b :], re.I) or re.search(rules.OTHER_MEAL_AFTER, text[m.b :], re.I) or re.search(rules.OTHER_MEAL_BEFORE, text[: m.a], re.I)):
            m.kind, m.value, m.role, m.sure, m.named = "stop", meal, "replace", True, False
