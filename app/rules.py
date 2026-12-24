"""한국어, 영어, 중국어에서 숫자와 시각, 인원, 날씨를 읽는 규칙과 낱말표.

여기서는 글 전체에서 읽는 것(인원, 날씨, 속도 따위)과 낱말의 모양만 다룬다.
낱말을 찾는 일은 mentions.py, 찾은 낱말의 쓰임을 가리는 일은 roles.py가 맡는다.
"""

from __future__ import annotations

import re
from datetime import date

KO_NUM = {"한": 1, "하나": 1, "두": 2, "둘": 2, "세": 3, "셋": 3, "네": 4, "넷": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10, "열한": 11, "열두": 12}
EN_NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
ZH_DIGIT = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_ONES = "하나|한|두|둘|세|셋|네|넷|다섯|여섯|일곱|여덟|아홉"
KO_TENS = {"열": 10, "스물": 20, "스무": 20, "서른": 30, "마흔": 40, "쉰": 50, "예순": 60, "일흔": 70, "여든": 80, "아흔": 90}
KO_N = rf"(?:\d{{1,3}}|스무|(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)(?:{_ONES})?|{_ONES})"
SINO = r"(?:[일이삼사오육칠팔구]?십[일이삼사오육칠팔구]?|[일이삼사오육칠팔구])"  # 삼십, 십오
EN_N = r"(?:\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
ZH_N = r"(?:\d{1,3}|[一二两三四五六七八九]?十[一二三四五六七八九]?|[一二两三四五六七八九])"


def num(s: str) -> int:
    s = s.strip().lower()
    if s.isdigit():
        return int(s)
    if s in KO_NUM:
        return KO_NUM[s]
    if s in EN_NUM:
        return EN_NUM[s]
    for word, n in KO_TENS.items():
        if s.startswith(word):
            return n + KO_NUM.get(s[len(word) :], 0)
    if s[0] in KO_SINO or s[0] == "십":
        return _sino(s)
    if "十" in s:
        a, b = s.split("十")
        return (ZH_DIGIT.get(a, 1) if a else 1) * 10 + (ZH_DIGIT.get(b, 0) if b else 0)
    return ZH_DIGIT[s]


def detect_lang(text: str, default: str = "ko") -> str:
    ko = len(re.findall(r"[가-힣]", text))
    zh = len(re.findall(r"[一-鿿]", text))
    en = len(re.findall(r"[A-Za-z]", text))
    if ko and ko * 2 >= zh:
        return "ko"
    if zh:
        return "zh"
    return "en" if en >= 3 else default


# 시각 ----------------------------------------------------------------------

AM = {"오전", "새벽", "아침", "上午", "早上", "早晨", "凌晨", "am"}
PM = {"오후", "점심", "낮", "저녁", "밤", "下午", "晚上", "夜晚", "今晚", "晚", "傍晚", "中午", "pm"}
KO_TIME = re.compile(rf"(?P<ap>오전|오후|새벽|아침|점심|낮|저녁|밤)?\s*(?P<h>{KO_N})\s*시(?!간|\s*[가-힣]*역|장|내|청|외)\s*(?P<m>반|(?:\d{{1,2}}|{SINO})\s*분)?")
ZH_TIME = re.compile(rf"(?P<ap>上午|早上|早晨|凌晨|中午|下午|傍晚|晚上|夜晚|(?<=[今明])晚)?\s*(?P<h>{ZH_N})\s*[点點](?!儿|心|菜)(?:整)?(?P<m>半|一刻|三刻|{ZH_N}分?)?")
CLOCK = re.compile(r"(?P<ap>오전|오후|上午|下午|晚上)?\s*(?<!\d)(?P<h>[01]?\d|2[0-4]):(?P<m>[0-5]\d)(?!\d)\s*(?P<ap2>a\.?m\.?|p\.?m\.?)?", re.I)
EN_TIME = re.compile(r"(?<![\d:$₩])(?P<h>1[0-2]|0?[1-9])\s*(?P<ap2>a\.?m\.?|p\.?m\.?)(?![a-z])", re.I)
EN_HOUR = r"(?:1[0-2]|[1-9]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
EN_UNIT = r"(?:\d|:|a\.?m|p\.?m|hours?|hrs?|people|pax|persons?|friends|of\b|or\b|kids|children|adults|won|%|places?|stops?|spots?|days?|nights?|weeks?|minutes?|mins?|more|other|last|k\b)"
EN_BARE = re.compile(rf"(?P<pre>by|until|till|before|from|at|after|around|about)\s+(?P<h>{EN_HOUR})(?!\s*{EN_UNIT})(?=\s|[.,!?;]|$)", re.I)
EN_DOT = re.compile(r"(?P<pre>by|until|till|before|from|at|after|around|about)\s+(?P<h>1[0-2]|[1-9])\.(?P<m>[0-5]\d)(?!\d)", re.I)
EN_RANGE = re.compile(rf"\b{EN_HOUR}(?:[:.]\d\d)?\s*(?:a\.?m\.?|p\.?m\.?)?\s*(?P<pre>to|-|–)\s*(?P<h>{EN_HOUR})(?!\s*{EN_UNIT})(?=\s|[.,!?;]|$)", re.I)
_EN_AT = rf"{EN_HOUR}(?:[:.][0-5]\d)?\s*(?:a\.?m\.?|p\.?m\.?)?"
EN_FROM = re.compile(rf"(?:\bbetween\s+(?={_EN_AT}\s+and\s+{_EN_AT}(?!\s*{EN_UNIT}))|(?<![\d:$₩.])\b(?={EN_HOUR}(?:[:.]\d\d)?\s*(?:to|-|–)\s*{EN_HOUR}(?:(?:[:.]\d\d)?\s*(?:a\.?m|p\.?m)\b|(?!\s*{EN_UNIT})(?=\s|[.,!?;]|$))))(?P<h>{EN_HOUR})(?:[:.](?P<m>[0-5]\d))?\s*(?P<ap2>a\.?m\.?|p\.?m\.?)?", re.I)  # '2 to 6 pm'의 2시와 'between 1pm and 5pm'의 1시
EN_AND = re.compile(rf"\bbetween\s+{_EN_AT}\s+(?P<pre>and)\s+(?P<h>{EN_HOUR})(?:[:.](?P<m>[0-5]\d))?(?!\s*(?!a\.?m|p\.?m){EN_UNIT})\s*(?P<ap2>a\.?m\.?|p\.?m\.?)?", re.I)
EN_FINE = re.compile(r"\b(?P<h>1[0-2]|[1-9])\s+(?:is|would be|works|should be)\s+(?:also\s+|totally\s+)?(?:fine|ok|okay|good|alright)\b", re.I)
EN_NOW = re.compile(rf"\b(?P<pre>(?:it'?s|it is|time is)(?:\s+(?:already|now|just|about|almost|nearly|gone|past))*)\s+(?P<h>{EN_HOUR})(?=\s*(?:o'?clock|now|already)\b|\s*[.,!?;]|\s*$|\s+(?:and|so|but)\b)", re.I)
EN_CLOCK = re.compile(rf"\b(?P<h>{EN_HOUR})\s*o'?clock\b", re.I)
EN_PART = re.compile(rf"(?P<part>half|quarter|ten|twenty|five)\s+(?P<dir>past\s+|to\s+)?(?P<h>{EN_HOUR})(?!\s*{EN_UNIT})(?=\s|[.,!?;]|$)", re.I)

def read_times(text: str) -> list[dict]:
    """글에 나온 시각을 모두 찾는다. ap가 None이면 오전과 오후를 밝히지 않은 것이다."""
    out, used = [], [False] * (len(text) + 1)
    if re.search(r"정오|\bnoon\b", text, re.I):
        m = re.search(r"정오|\bnoon\b", text, re.I)
        out.append({"pos": m.start(), "to": m.end(), "h": 12, "m": 0, "ap": "pm"})
        used[m.start() : m.end()] = [True] * (m.end() - m.start())
    for m in EN_PART.finditer(text):
        part, h = m.group("part").lower(), num(m.group("h"))
        way = (m.group("dir") or "").strip().lower()
        if (part != "half" and not way) or (part == "half" and way == "to"):
            continue
        t = h * 60 + {"half": 30, "quarter": 15, "ten": 10, "twenty": 20, "five": 5}[part] * (-1 if way == "to" else 1)
        used[m.start() : m.end()] = [True] * (m.end() - m.start())
        out.append({"pos": m.start(), "to": m.end(), "h": t // 60 or 12, "m": t % 60, "ap": None})
    for rx in (EN_FROM, EN_AND, CLOCK, KO_TIME, ZH_TIME, EN_TIME, EN_DOT, EN_CLOCK, EN_BARE, EN_NOW, EN_RANGE, EN_FINE):
        for m in rx.finditer(text):
            a, b = m.start("h"), m.end()
            if any(used[a:b]) or rx in (EN_FROM, EN_AND) and re.search(r"\b(?:lunch|dinner|supper|eat|meal|breakfast|rain\w*|flight|ages?|aged|open|close[sd]?|costs?|dollars?)\b[^.!?]{0,20}$", text[: m.start()], re.I):
                continue
            g = m.groupdict()
            h, mm = num(g["h"]), g.get("m")
            if h > 24 or rx is ZH_TIME and g["h"] == "一" and not g["ap"] and re.search(r"[短长慢快早晚多少好松近远轻紧大小高低静宜]$", text[:a]):
                continue  # '短一点'은 한 시가 아니다
            if not mm:
                minute = 0
            elif mm in ("반", "半"):
                minute = 30
            elif mm in ("一刻", "三刻"):
                minute = 15 if mm == "一刻" else 45
            else:
                minute = num(re.sub(r"[분分\s]", "", mm))
            word = (g.get("ap") or (g.get("ap2") or "").lower().replace(".", "")) or None
            ap = "am" if word in AM else "pm" if word in PM else None
            if word in ("낮", "점심", "中午") and h == 11:
                ap = "am"
            if h >= 13 or (rx is CLOCK and not word and (h == 0 or g["h"].startswith("0"))):
                ap = "24"
            used[a:b] = [True] * (b - a)
            begin = m.start("pre") + len(g["pre"]) if g.get("pre") else m.start()
            out.append({"pos": begin, "to": b, "h": h, "m": minute, "ap": ap, "role": "end" if rx in (EN_FINE, EN_RANGE, EN_AND) else "start" if rx is EN_FROM else None})
    out.sort(key=lambda t: t["pos"])
    for a, b in zip(out, out[1:]):  # 'from 6 to 9 pm', 'tonight from 6 to 9'
        b["near"] = bool(re.fullmatch(r"\s*(?:쯤|경)?\s*(?:to|-|–|until|till|and|부터|에서|~|到|至)\s*", text[a["to"] : b["pos"]], re.I))  # 두 시각이 한 구간을 이룬다
        if a["ap"] is None and b["ap"] in (None, "pm") and re.fullmatch(r"\s*(?:to|-|–|until|till|부터|에서|~|到|至)\s*", text[a["to"] : b["pos"]], re.I):
            if re.search(r"\btonight\b|\bevening\b|저녁|밤|今晚|晚上", text[: b["to"]], re.I) or b["ap"] and a["h"] in (6, 7) and a["h"] < b["h"]:
                a["ap"] = b["ap"] = "pm"
    return out


def settle(t: dict, role: str, now: int, start: int | None, until: int = 0) -> int:
    """오전과 오후를 정해 분으로 바꾼다. until은 지금 일정이 끝나는 시각이다."""
    h, m = t["h"], t["m"]
    if h == 12 and t["ap"] is None:
        return 720 + m  # 밝히지 않은 12시는 한낮이다
    if t["ap"] == "24":
        return h * 60 + m
    if t["ap"] == "am":
        return (h % 12) * 60 + m
    if t["ap"] == "pm":
        return (h % 12 + 12) * 60 + m
    am, pm = (h % 12) * 60 + m, (h % 12 + 12) * 60 + m
    if role in ("end", "flight"):
        if start is not None and start < 360 and am > start and (t.get("near") or am - start < 240):
            return am if t.get("near") else pm  # '새벽 2시부터 4시까지'의 4시는 새벽이지만 '새벽 5시에 나서 6시까지'의 6시는 저녁이다
        floor = max(now if start is None else start, start or 0) + 30
        return am if am >= floor and h >= 7 else pm
    if role == "now":
        if until and am < now and pm <= until + 120:
            return pm  # 저녁까지 노는 날 한낮이 지나 '벌써 7시네'라고 하면 저녁 7시다
        return am if 7 <= h <= 11 else pm
    if role in ("lunch", "dinner"):
        return am if role == "lunch" and h in (10, 11) else pm
    return am if 6 <= h <= 11 else pm


HOLIDAYS = [
    (r"(?:크리스마스|성탄절)\s*(?:다음\s*날|이튿날)|\bday after christmas\b|圣诞节?(?:的)?(?:第二天|后一天)", 12, 26), (r"(?:크리스마스|성탄절)\s*전날", 12, 24),
    (r"크리스마스\s*이브|christmas eve|平安夜", 12, 24), (r"크리스마스|성탄절|\bchristmas\b|\bxmas\b|圣诞", 12, 25), (r"\bboxing day\b", 12, 26),
    (r"새해\s*첫\s*날|신정|new year'?s day|元旦", 1, 1),
]
WEEKDAYS = [
    r"월(?:요일|욜)|\bmonday\b|(?:周|星期|礼拜)一", r"화(?:요일|욜)|\btuesday\b|(?:周|星期|礼拜)二", r"수(?:요일|욜)|\bwednesday\b|(?:周|星期|礼拜)三",
    r"목(?:요일|욜)|\bthursday\b|(?:周|星期|礼拜)四", r"금(?:요일|욜)|\bfriday\b|(?:周|星期|礼拜)五", r"토(?:요일|욜)|\bsaturday\b|주말|weekend|(?:周|星期|礼拜)六|周末", r"일(?:요일|욜)|\bsunday\b|(?:周|星期|礼拜)[日天]",
]
MONTHS = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"


def _date(today: date, month: int, day: int) -> date | None:
    try:
        d = date(today.year, month, day)
        return d if d >= today else d.replace(year=today.year + 1)
    except ValueError:
        return None


# 사람 ----------------------------------------------------------------------

KO_KID = r"(?:돌쟁이|갓난아?기?|젖먹이|신생아|아이들?|애들?|애기|어린이|꼬마|자녀|아들딸|딸내미|딸|아들놈|아들내미|아들|초등학생|중학생|고등학생|초등생|초딩|중딩|고딩|유치원생|유딩|아기|손주|손자|손녀|조카)"
KO_ANY_KID = r"아이|애|자녀|어린이|꼬마"  # 아들과 딸을 아우르는 말
EN_KID = r"kids?|child|children|sons?|daughters?|toddlers?|bab(?:y|ies)|nephews?|nieces?|grandkids?|grandchildren|grandsons?|granddaughters?|little ones?|teenagers?"
ZH_KID = r"(?:小学生|幼儿园?|(?:小)?(?:孩子?|孩|朋友(?=.{0,6}(?:吵|闹|岁))|宝宝|宝贝|儿童|娃娃?|儿子|女儿|侄子|外甥))"
WITH_KO = r"(?:님)?(?:께서|들)?\s*(?:(?:과|와|이랑|랑|하고)(?!\s*(?:얘기|이야기|상의|의논|통화|연락|싸우|싸웠))|,|모시고|데리고|함께|같이|동반|(?:을|를)\s*(?:제가\s*|저희가?\s*|\S{0,8}\s*)?(?:모시고|데리고|데려))"
# (함께 가는 사람, 몇 명). 앞에서 읽은 자리는 지우고 다음 것을 센다
KIN_KO = [
    (r"(?:아들|딸|언니|오빠|누나|형님?|동생|이모|삼촌|고모)네(?=\s*(?:가|랑|하고|와|도|식구|가족))(?!\s*가?\s*(?:합류|만나))", 2),
    (r"(?:시|친정|양가|조)?\s*부모님|장인\s*장모|엄빠|엄마\s*(?:랑|와|과|,)?\s*아빠|어머니\s*(?:랑|와|과|,)?\s*아버지", 2),
    (r"남편|신랑|아내|와이프|집사람|안사람|마누라|남친|여친|남자\s*친구|여자\s*친구|애인|약혼자|애\s*(?:아빠|엄마)", 1),
    (r"(?:시)?(?:엄마|어머니|어머님|아빠|아버지|아버님)|할머니|할아버지|장모님|장인어른|이모|고모|삼촌", 1),
    (r"룸메(?:이트)?|언니|오빠|누나|형부|매형|형수|형(?!제|편)|여동생|남동생|동생|시누이|처제|처남", 1),
]
KIN_EN = [(r"parents|folks|in-laws|grandparents|lolo and lola", 2), (r"wife|husband|hubby|girlfriend|boyfriend|gf|bf|partner|fianc[eé]e?|spouse|missus", 1), (r"mum|mom|mother|dad|father|grandma|grandmother|grandpa|grandfather|aunt|uncle|lola|lolo|tita|tito", 1), (r"sister|brother|best friend|mate|friend|colleague|cousin", 1)]
KIN_ZH = [(r"父母|爸妈|公婆|岳父母|爷爷奶奶", 2), (r"老公|老婆|媳妇儿?|妻子|丈夫|先生|太太|男朋友|女朋友|男友|女友|对象|爱人", 1), (r"妈妈?|爸爸?|母亲|父亲|奶奶|爷爷|外婆|外公|婆婆|公公", 1), (r"姐姐?|妹妹?|哥哥?|弟弟?|闺蜜|朋友(?!们)", 1)]
STAYS = r"못\s*(?:온|와|오|간|가|올|갈)|안\s*(?:온|와|오|간|가|올|갈)|빠지|빠졌|뻗|일\s*(?:땜|때문)|숙소에\s*있|낚시|나가\s*버렸|\b(?:isn'?t coming|not coming|can'?t (?:come|make it)|stay(?:ing|s)? (?:in|behind|home)|had to work|at the spa|(?:is|'s) (?:ill|sick|poorly|resting))\b|남겠|남는대|쉬겠|쉰대|쉰다고|没来|上班|不(?:去|来)|来不了|去不了|在(?:酒店|家)(?:休息|开会|睡)"
_OURS_KO = r"(?:저희|우리|저희는|우리는)\s*(?:부부|내외|커플)|(?:부부|커플|내외)\s*(?:둘|두\s*사람|입니|이에요|예요|이고|이야|인데|여행|끼리|동반|가\s*(?:왔|갑|가))|신혼|둘이\s*(?:왔|가|갈|여행|다니)"
HEAD_N = r"\d{1,2}(?=\D|$)|둘|셋|넷|다섯|여섯|일곱|여덟|아홉|열(?:하나|둘|셋|넷|다섯|여섯|일곱|여덟|아홉)?|스물|스무|(?:열)?(?:한|두|세|네)(?=\s*(?:명|사람|분))"
HEAD_END = r"(?!\s*(?:시|살|박|분(?!\s*이서)|일|개|곳|군데|만\s*원|만원|천|원|세(?![가-힣]))|[,.]\d)(?=\s|$|[,.!?~]|명|인|이|만|끼리|은|는|도|입)"
FOLK = r"(?:친구|동료|동기|동창|대학생|직장인|여자|남자|형제|자매|선배|후배|노인네|아줌마|아저씨|어르신|일행|식구)"
EN_FOLK = r"(?:blokes|guys|girls|lads|ladies|women|men|people|pax|persons|friends|mates|colleagues|students|travell?ers|seniors|grown[- ]?ups|adults|ppl)"


NO_KIDS = rf"(?:{KO_KID})(?:들)?\s*(?:은|는|이|가|을|를)?\s*(?:빼고|말고|안\s*(?:가|와|오|간)|못\s*(?:가|와|오|간)|두고|없이|맡기)|어른(?:들)?(?:만|끼리)|\b(?:without|leav(?:e|ing)) the (?:kids|children)\b|\b(?:kids?|children) (?:aren'?t|are not|isn'?t|won'?t be|can'?t) (?:com|join)|어른\s*(?:{HEAD_N})\s*(?:명\s*)?(?:이서)?만|\b(?:just|only) (?:the |us )?(?:{EN_N} )?(?:adults|grown[- ]?ups)\b|(?:孩子|小孩|宝宝)们?[^，。]{{0,3}}(?:不去|不来|留在)|只有大人|就大人|(?:只有|就)(?:我们)?{ZH_N}个大人"
JOINED = [  # 일정을 짠 뒤에 사람이 늘었다는 말
    rf"(?:(?P<kid>{KO_KID})|친구|동료|동생|언니|누나|오빠|어른|일행)도\s*(?P<n>{KO_N})\s*(?:명|사람|분)?\s*(?:이|을|를)?\s*(?:같이|함께|데리고|데려|가(?!\s*(?:봤|본))|간|갈|와|온|올)",
    rf"(?P<kid>{KO_KID})?(?:가|이|도)?\s*(?P<n>{KO_N})\s*(?:명|사람|(?<!\d)(?<!\d\s)분)\s*(?:이|가|을|를)?\s*(?:더(?!\s*(?:없|안))|추가|합류|늘)",
    rf"\b(?P<n>{EN_N}|another)\s+(?:more\s+|extra\s+)?(?:(?P<kid>{EN_KID})|person|people|adults?|friends?|guests?)\b[^.!?]{{0,14}}\b(?:join|com(?:e|ing)|tagging)",
    rf"\b(?P<n>{EN_N}) more (?:(?P<kid>{EN_KID})|person|people|adults?|friends?|guests?)\b",
    rf"(?:多了?|又(?:来|多)了?|再?加|新来了?)\s*(?P<n>{ZH_N})\s*(?:个|位|名)\s*(?:(?P<kid>{ZH_KID})|人|朋友|大人|同事)",
    r"(?:친구|동료|동생|언니|누나|오빠|일행)(?:가|이|도)\s*(?:합류|오기로|같이\s*가기로|함께\s*가기로)|\b(?:a|my|our) (?:friend|sister|brother|cousin|colleague) (?:is|will be|just) (?:join\w*|coming along)|朋友也(?:来|去|要来|加入)",
    r"(?:아빠|엄마|아버지|아버님|어머니|어머님|남편|아내|와이프|할머니|할아버지|이모|삼촌|고모|형|남자\s*친구|여자\s*친구|남친|여친)(?:께서)?도\s*(?:(?:같이|함께)\s*(?:가|간|갈|오|온|올|다니)|(?:오|합류하)(?:기로|신대|신다|시기로))",  # '아빠도 같이 가기로 했어'
    r"\b(?:my|our) (?:mom|mum|mother|dad|father|husband|wife|partner|boyfriend|girlfriend|grandma|grandpa|grandmother|grandfather|aunt|uncle) (?:is|will be|'s) (?:(?:also |now )?(?:joining|coming)|going to (?:join|come))\b(?! (?:from|back|home|for dinner|around|to (?:pick|get|see|meet)))",
    r"(?:我)?(?:妈妈?|爸爸?|母亲|父亲|老公|老婆|丈夫|妻子|奶奶|爷爷|外婆|外公|男朋友|女朋友)也(?:(?:要|会)?(?:来(?!过)|加入|去(?=$|[，。！了]))|(?:要|会|想)?(?:一起|跟我们|和我们)(?:来|去|加入))",
]


def _joined(text: str) -> dict:
    for rx in JOINED:
        m = re.search(rx, text, re.I)
        if m:
            g = m.groupdict()
            n = 1 if (g.get("n") or "another").lower() == "another" else num(g["n"])
            return {"more_children" if g.get("kid") else "more_adults": n}
    return {}


def read_party(text: str, going: bool = False) -> dict:
    """어른과 아이의 수. going이면 이미 짠 일정이 있어, 함께 간다고 밝힌 사람만 새로 센다. more_adults와 more_children은 늘어난 수다."""
    out: dict = {}
    low = text.lower()
    told = re.search(rf"(?:어른|성인)(?:이|은|만)?\s*(?:그대로\s*)?({KO_N})", text)
    joined = _joined(text) if going and not told else {}
    if "more_adults" in joined and joined["more_adults"] == 1 and _kids(text, low, True):
        joined = {"more_children": 1}  # '한 명 더 늘었어요. 8살 조카가 같이 가요'
    if joined and not re.search(rf"\b{EN_N} of us\b|(?:모두|총|전부)\s*{KO_N}|(?<!\d){KO_N}\s*명이?\s*(?:됐|되었)|(?:一共|总共){ZH_N}", low):  # 'mum is coming too, so there will be 3 of us'
        return joined
    m = re.search(rf"({ZH_N})\s*大\s*({ZH_N})\s*小", text)
    if m:
        return {"adults": num(m.group(1)), "children": num(m.group(2))}
    m = re.search(rf"(?:저|나|제)\s*(?:랑|하고|와)\s*(?:\S{{1,4}}\s*)?(?:{KO_KID})\s*만|\b(?:just|only) me and (?:the|my|our) (?:\w+ )?(?:{EN_KID}|boys?|girls?)\b", low)
    if m:  # '저랑 딸만 다녀올게요'
        return {"adults": 1, "children": _kids(text, low) or (2 if re.search(r"(?:boys|girls|kids|children|sons|daughters|들)\s*만?$", m.group()) else 1)}
    kids = 0 if re.search(NO_KIDS, low) else _kids(text, low, going)
    if kids or kids == 0 and going:
        out["children"] = kids
    m = re.search(rf"(?:어른|성인)(?:만|이|은)?\s*(?:그대로\s*)?({KO_N})", text) or re.search(rf"\b({EN_N})\s+(?:adults?|grown[- ]?ups?)\b", low) or re.search(rf"({ZH_N})\s*(?:个|位|名)?\s*(?:大人|成人)", text)
    if m:
        out["adults"] = num(m.group(1))
        return out
    m = re.search(rf"({KO_N})\s*인\s*가족|가족\s*({KO_N})\s*(?:명|이서|이|식구)|({KO_N})\s*식구", text) or re.search(rf"family of ({EN_N})", low) or re.search(rf"一家({ZH_N})口|({ZH_N})口之家", text)
    if m:
        total = num(next(g for g in m.groups() if g))
        if kids is None and total >= 3:
            kids = out["children"] = total - 2
        out["adults"] = max(1, total - (kids or 0))
        return out
    if re.search(r"(?:only|just) me\b(?! and| \+| &|,)|(?<!랑 )(?<!하고 )(?<!와 )(?<!과 )(?<!이랑 )(?:저|나)만\s*(?:나가|돌|다녀|가(?:려|요|게|야|는)|왔|움직)|저\s*혼자|나\s*혼자|(?:就|只有)我(?:一个|带|自己)", low):
        return {"adults": 1, **({"children": kids or 0} if kids or going else {})}
    if re.search(r"(?:only|just) (?:me and (?:him|her)|us two|the two of us|two of us)", low):
        return {**out, "adults": 2}
    if re.search(r"(?<!不是)(?<!不止)(?<!带)我(?:自己)?一个人(?!带)|\bfor (?:just )?me alone\b", low):  # '朋友推荐说两个人去最好，明天我一个人去'
        return {**out, "adults": 1, "children": kids or 0}
    alone = re.sub(rf"(?:{KO_KID})\s*(?:가|이|는|을|를)?\s*{KO_N}", lambda m: "□" * len(m.group()), text)  # '손주가 셋이고'의 셋은 모두의 수가 아니다
    if re.search(rf"(?:{KIN_KO[2][0]})(?:이랑|랑|하고|와|과)\s*(?:저\s*)?둘이", text):
        return {**out, "adults": 2}  # '조카를 남친이랑 둘이 떠맡았어요'
    total = _heads(alone, alone.lower())
    if total:
        out["adults"] = max(1, total - (kids or 0))
        return out
    if re.search(r"혼자\s*(?:왔|가|갈|여행|다니|떠|예요|이에요|입니다|서|조용|따로|뭐|렌트|차|운전|돌|도는|놀|걷|걸|뚜벅|제주|$)|나\s*홀로|(?<!신)혼여|\balone\b|\bsolo\b|by myself|on my own|(?:我)?一个人(?:过|来|去|玩|旅|出|，|,|$)|独自|(?:我)?自己(?:一个人)?(?:来|去|玩|，|,|$)|一枚", low):
        out["adults"] = 1
        out.setdefault("children", 0)
        return out
    if re.search(r"一个人带|혼자(?:서)?\s*(?:\S{1,8}\s*)?(?:데리고|데려)|(?:on my own|by myself|alone) with", low):
        out["adults"] = 1
        return out
    if re.search(r"(?:父子|父女|母子|母女)(?:俩|两)", text):
        small = kids or bool(re.search(r"小学|幼儿|\d岁|孩|宝", text))
        return {**out, **({"adults": 1, "children": kids or 1} if small else {"adults": 2})}
    kin = _kin(text, low, going)
    if kids and not kin and re.search(r"\bi\b[^.!?]{0,60}\bwith my (?:\w+ )?(?:son|daughter|kids?|child|children|boys?|girls?)\b", low) and not re.search(r"\bwe\b|\bour\b", low):
        out["adults"] = 1
        return out
    if re.search(_OURS_KO + r"|\bcouple\b(?! of)|honeymoon|夫妻|情侣|小两口", low):
        out["adults"] = 2 + (kin if re.search(r"(?:저희|우리)\s*(?:부부|내외|커플)", low) else 0)
        return out
    if kin:
        only = re.search(r"분만|만\s*보내|보내\s*드리", text)
        out["adults"] = kin if only else 1 + kin
    elif going and (gone := re.search(rf"(?:{KIN_KO[2][0]}|{KIN_KO[3][0]}|{KIN_KO[4][0]}|친구|(?P<kid>{KO_KID}))(?:은|는|이|가)\s[^,.!?]{{0,16}}?(?:{STAYS})", text)):
        out["more_children" if gone.group("kid") else "more_adults"] = -1  # '남편은 숙소에 남겠대요'
    elif not going and re.search(r"(?:여친|남친|여자\s*친구|남자\s*친구|와이프|아내|남편|신랑|애인)(?:의)?\s*(?:\S{1,6}\s*)?생일|\bour (?:\w+ ){0,2}anniversary|결혼\s*(?:\S{1,5}\s*)?주년|结婚.{0,4}(?:周年|纪念)", low):
        out["adults"] = 2
    return out


BABY = rf"(?:\b(?:an?|my|our|with)\s+)?(?<!\d)\d{{1,2}}[- ]?(?:months?|mos?)[- ]olds?\b(?:\s+(?:{EN_KID})\b|(?=\s*(?:[,.!?&]|$|(?:and|with|in|for|to|who)\b)))|{ZH_N}个月(?:大)?的?(?:{ZH_KID})"


def _kids(text: str, low: str, going: bool = False) -> int | None:
    if baby := re.search(BABY, low):  # 'our 10 month old baby'는 열 명이 아니다
        rest = low[: baby.start()] + " # " + low[baby.end() :]
        return 1 + (_kids(rest, rest, going) or 0)
    if len(re.findall(r"(?:초등학교|초등)\s*[1-6]\s*학년", text)) == 1:
        return 1
    grades = re.findall(r"초\s*[1-6](?!\d)|중\s*[1-3](?!\d)", text)
    if len(grades) > 1:
        return len(grades)
    if re.search(r"멍멍이|댕댕이|반려견|강아지", text) and not re.search(r"아이|애기|아들|딸|조카|손주", text):
        return None
    m = re.search(rf"그\s*중에?\s*({KO_N})\s*(?:명\s*)?(?:이|가|은|는|만)\s*(?:\S{{0,3}}\s*)?(?:{KO_N}\s*(?:살|세)|{KO_KID})", text)
    if m:
        return num(m.group(1))  # '다섯 식구인데 그중 하나가 7살'
    each = re.findall(rf"(?!(?:{KO_ANY_KID}))(?:{KO_KID})\s*({KO_N})(?=\s*(?:명|이|에|과|와|하고|데리고|\s|,|$))(?!\s*(?:살|세))", text)
    if len(each) > 1 and not re.search(rf"(?:{KO_ANY_KID})(?:들)?\s*{KO_N}\s*(?:명|이|\s)", text):
        return sum(num(x) for x in each)  # '아들 하나 딸 하나'
    m = re.search(rf"(?:{KO_KID})\s*(?:가|이|은|는|을|를|도)?\s*({KO_N})\s*(?:명|이서|입니다|예요|이|과|와|을|를|이랑|랑|하고|데리고|\s|,|$)", text) or re.search(rf"({KO_N})\s*(?:명의\s*)?(?:{KO_KID})(?!\S*\s*(?:살|세))", text)
    if m and not re.search(rf"{KO_N}\s*(?:살|세)", text[m.start() : m.end() + 2]):
        return num(m.group(1))
    m = re.search(rf"\b({EN_N}) of (?:them|us|whom)(?: are| being)? (?:{EN_KID})\b", low)
    if m:
        return num(m.group(1))
    years = [num(x) for x in re.findall(rf"({KO_N})\s*(?:살|세)(?!\s*(?:된\s*|드신\s*)?(?:부모|어머|아버|할|노모|장인|장모))", text)]
    if len(years) > 1 and all(y < 19 for y in years):
        return len(years)  # '7살, 4살 데리고 가요'
    boys = re.search(r"\b(?:the|my|our|two|three|four) (?:boys|girls)\b[^.!?]{0,8}?(\d{1,2})((?:\s*(?:,|and|&)\s*\d{1,2})+)", low)
    if boys:
        return 1 + len(re.findall(r"\d{1,2}", boys.group(2)))  # 'the boys, 6 and 9'
    ages = re.search(rf"(?:{EN_KID}|they'?re|they are)\b[^.!?]{{0,60}}?\b(\d{{1,2}})((?:\s*(?:,|and|&|, and)\s*\d{{1,2}})+)\b(?!\s*(?:won|pm|am|k\b))", low) if re.search(rf"\b(?:{EN_KID})\b", low) else None
    if ages and all(int(x) < 19 for x in re.findall(r"\d{1,2}", ages.group(1) + ages.group(2))):
        return 1 + len(re.findall(r"\d{1,2}", ages.group(2)))
    if len(years) == 1 and years[0] < 14 and re.search(rf"데리|{KO_KID}|막내", text):
        return 1  # '7살인데 애가 말을 좋아해요'
    grown = r"(?:대학생|다\s*큰|서른|스물)\s*"
    if re.search(rf"(?:살|세)\s*(?:짜리\s*|된\s*|먹은\s*|난\s*)?(?:{KO_KID})|(?<!생 )(?:{KO_KID}){WITH_KO}|(?:{KO_KID})(?:이|가)\s*(?:이제\s*|올해\s*)?{KO_N}\s*(?:살|개월)", re.sub(rf"{grown}(?:딸|아들)", "□", text)):
        return 1
    m = None if going else re.search(rf"\b(?:my|our) (?:(?!{EN_N}\b)\w+ )?({EN_KID})\s+(?:is|are|gets?|has|have|loves?|likes?|wants?|needs?|can'?t|hates?)\b(?! (?:in|at) (?:school|home|college|uni))", low)
    if m and not re.search(STAYS, low[m.start() : m.end() + 40]):
        return 2 if re.search(r"(?:s|children)$", m.group(1)) else 1  # 'our little one gets bored'
    if not going and re.search(r"\bthe baby(?:'s| is| has| got| needs)", low):
        return 1
    m = re.search(rf"\b({EN_N}|a|an|my|our|the)\s+(?:(?!(?:{EN_N}|and|or|the|of|with|my|our|but)\b)\w+[\s-]+){{0,2}}({EN_KID})\b", low)
    if m:
        many = bool(re.search(r"(?:s|children|babies|grandchildren)$", m.group(2)))
        if m.group(1) in ("my", "our", "the"):
            near = re.search(rf"(?:\b(?:with|and|bringing|taking|have|got|me|us|plus)\b|,|&)[^.!?]{{0,12}}\b(?:my|our|the)\s+(?:\w+\s+){{0,2}}(?:{EN_KID})", low)
            return (2 if many else 1) if m.group(1) != "the" and near else None
        return num(m.group(1))
    m = re.search(rf"\b(?:my|our) (two|three|four)\s*\(\s*\d", low)
    if m:
        return num(m.group(1))  # 'my two (6 and 9)'
    old = [x for x in re.findall(rf"\b({EN_N}|a|an)?\s*(?<!\d)(\d{{1,2}})[- ]?(?:year|yr)s?[- ]?olds?\b", low) if int(x[1]) < 19]
    if old:
        return sum(num(n) if n else 1 for n, _ in old)  # 'a 5-year-old'
    small = [num(x) for x in re.findall(rf"({ZH_N})岁(?!以|了?的?(?:老|妈|爸|爷|奶|外|大人))", text)]
    if small and all(y < 16 for y in small) and re.search(rf"{ZH_KID}|带", text):
        return max(len(small), 2 if re.search(rf"(?:俩|两个)\s*(?:\S{{0,3}}岁的?)?\s*(?:{ZH_KID})|(?:{ZH_KID})俩", text) else 1)
    m = re.search(rf"({ZH_N}|俩)\s*(?:个|位|名)?\s*{ZH_KID}", text)
    if m:
        return 2 if m.group(1) == "俩" else num(m.group(1))
    if re.search(rf"(?:带(?:着|上)?|和|跟)(?:我)?(?:家)?(?:{ZH_KID})", text):
        return 1
    return None


def _heads(text: str, low: str) -> int | None:
    """'넷이서', 'four of us', '我们仨'처럼 모두 몇 명인지 밝힌 말."""
    m = re.search(rf"(?:부부|커플)\s*({KO_N})\s*쌍|({KO_N})\s*쌍(?:의)?\s*(?:부부|커플)|\b({EN_N})\s+(?:\w+\s+)?couples\b|({ZH_N})对(?:夫妻|夫妇|情侣)", low)
    if m:
        return 2 * num(next(g for g in m.groups() if g))
    m = re.search(rf"친구(?:들)?\s*({KO_N})\s*(?:명\s*)?(?:이|가|도)?\s*(?:제주(?:에|로)?\s*)?(?:놀러|내려)\s*(?:왔|온|와|오)", text)
    if m:
        return num(m.group(1)) + 1  # '친구 둘이 놀러 왔거든요'
    m = re.search(rf"(?:^|[.!?]\s*)({EN_N}) (?:\w+ ){{1,3}}{EN_FOLK}\b", low) or re.search(rf"(?:^|[，。！？\s])({ZH_N})\s*个\s*(?:女生|男生|大学生|姐妹|兄弟|闺蜜|室友|同事)|(?:我们|咱们)[^，。\d]{{1,4}}?({ZH_N})个(?!小时|钟|地方|景点|月|孩|小孩|娃)", text)
    if m:
        return num(next(g for g in m.groups() if g))
    gone = re.search(rf"원래\s*({HEAD_N})[^.!?]*?({KO_N})\s*(?:놈|명|사람|분)\S*\s*(?:뻗|빠|못|안\s*가|아파|아프)", text)
    if gone:
        return max(1, num(gone.group(1)) - num(gone.group(2)))
    m = re.search(rf"(?<!\d)({KO_N})\s*(?:명|사람|인)\s*(?:으?로\s*(?:바꿔|바꾸|변경|수정|늘|줄|됐|되었)|(?:이|가)\s*(?:됐|되었))", text) or re.search(rf"\b(?:make (?:it|that|us)|(?:change|switch|update)(?: (?:it|that|the party|the group))? to)\s+({EN_N}) (?:people|persons|of us)\b", low) or re.search(rf"\bwe(?:'re| are) now ({EN_N})\b(?! (?:in|at|hours?|minutes?|days?|km))", low)
    if m and not re.search(rf"(?:{KO_KID})\S{{0,2}}\s*$", text[: m.start()]):
        return num(m.group(1))  # '2명으로 바꿔 줘'
    led = re.search(rf"({KO_N})\s*(?:분|명)(?:을|를)?\s*(?:제가|저희가|내가)?\s*(?:모시고|데리고|인솔)", text)
    if led and not re.search(rf"(?:{KO_KID})\s*{KO_N}\s*(?:분|명)", text):
        return num(led.group(1)) + 1
    m = re.search(rf"(?:저까지|나까지|우리|저희|이제|(?<![가-힣])다\s*(?:해서|합쳐서?)?|총|모두|전부)\s*({HEAD_N}){HEAD_END}|{FOLK}(?:들)?(?:만)?\s*({HEAD_N})\s*(?:명\s*)?(?:이서|이(?!랑|나)|서(?=\s)|끼리)|(?:^|[.!?,]\s*)(둘|셋|넷|다섯|여섯|일곱)이(?=\s|$|[,.!?~])|({KO_N})\s*명(?:이서|이(?!랑|나)|인데|이에요|입니다|이야|\s*(?:여행|끼리))|(둘|셋|넷|다섯|여섯|일곱)\s*(?:이서|명이|이고|이에요|입니다)|(?<![가-힣])(?<!나머지 )(둘|셋|넷|다섯|여섯|일곱)이(?=\s|$|[,.!?~])(?!\s*(?:다\s*)?(?:싸우|싸웠))|(?<![가-힣])(둘|셋)\s*다\s*(?:늦잠|어른|성인|운전|술|직장|학생|걷|체력|피곤|배고|처음|서른|[2-9]0대)", text)
    if m:
        return num(next(g for g in m.groups() if g))
    m = re.search(rf"({KO_N})\s*명\s*(?:이랑|하고|과)\s*(?:같이\s*|함께\s*|놀러\s*|제주\s*)*(?:왔|가|갈|여행|놀|다니|온)", text)
    if m:
        return num(m.group(1)) + 1  # '동기 세 명이랑 왔어요'
    m = re.search(r"(?<![\d.])(\d{1,2})\s*pax(?![a-z])", low)
    if m:
        return num(m.group(1))
    m = re.search(rf"\bme and (?:my )?({EN_N}) (?:\w+ )?{EN_FOLK}\b", low)
    if m:
        return num(m.group(1)) + 1
    m = re.search(rf"\bplan (?:for )?({EN_N}) {EN_FOLK}\b", low)
    if m:
        return num(m.group(1))  # 'Plan 2 people for tomorrow'
    m = re.search(rf"\b({EN_N}) of us\b(?! (?:is|are|was|were|fell|has|have|can|don|need|want|doesn))|\b(?:we are|we're|there are|there's|group of|party of|for)\s+({EN_N})\b(?=\s*(?:pax|people|persons|{EN_FOLK}|of us|,|\.|$|this time))(?!\s*(?:days?|hours?|minutes?))|(?:^|[.!?,]\s*)({EN_N}) {EN_FOLK}\b", low)
    if m:
        return num(next(g for g in m.groups() if g))
    m = re.search(r"\bfor (two|three|four|five|six) (?:in|around|along|on|with(?![^.!?]*\b(?:kids?|child|baby|children)\b)) (?!the (?:morning|afternoon|evening|night))", low)
    if m:
        return num(m.group(1))  # 'Plan tomorrow for two in the west'
    if re.search(r"我们?俩|我们?两个?(?:人)?|咱俩", text):
        return 2
    m = re.search(rf"(?:({ZH_N})个)?(?:朋友|同学|同事|闺蜜)和我(?!们|都?(?:说|讲|推荐|提|聊|吵))", text)
    if m:
        return 1 + (num(m.group(1)) if m.group(1) else 1)  # '住在首尔的朋友和我'
    if re.search(r"仨", text):
        return 3
    m = re.search(rf"(?:^|[，。！？])\s*({ZH_N})个(?:朋友|同学|同事|闺蜜)(?=想|要|打算|一起|来|去|结伴)", text)  # '三个朋友想去东部'
    if m:
        return num(m.group(1))
    m = re.search(rf"(?:我们|咱们|咱)\s*({ZH_N})\s*(?:姐妹|兄弟|姐弟|兄妹|闺蜜|口子?)", text)
    if m:
        return num(m.group(1))
    m = re.search(rf"(?:我们|咱们|一共|总共|剩|就)\s*({ZH_N})\s*(?:个|位)?\s*(?:大男人|大人|人|女生|男生|都|，|,)", text) or re.search(rf"(?<![\d第])(?!一个|1个)({ZH_N})个人(?!\s*(?:过|旅|[来去玩]过))", text)
    return num(m.group(1)) if m else None


def _kin(text: str, low: str, going: bool) -> int:
    """함께 다니는 가족과 연인의 수. going이면 '아버지가 피곤하대요'처럼 이미 함께인 사람은 세지 않는다."""
    text = re.sub(rf"(?:{'|'.join(rx for rx, _ in KIN_KO)})(?:은|는|이|가)\s[^,.!?]{{0,16}}?(?:{STAYS})[^,.!?]{{0,6}}", lambda m: "□" * len(m.group()), text)
    count, rest = 0, text
    if m := re.search(r"(?<![가-힣])(?:저|나)(?:랑|와|하고)\s*(?:제\s*|내\s*)?(?:룸메(?:이트)?|친구|동료|동기|후배|선배)(?![가-힣]*\s*(?:들|둘|셋|\d))", text):
        return 1
    for m in list(re.finditer(r"(?<!저희 )(?<!우리 )(?:언니네?|오빠네?|누나네?|형님?네?|동생네?|시누이|친구네?|아들|딸|이모네?|삼촌네?)\s*(?:부부|내외|커플)(?!\s*만나)", rest)):
        count += 2
        rest = rest[: m.start()] + "□" * (m.end() - m.start()) + rest[m.end() :]
    gift = r"(?![^.!?。！？]{0,30}(?:선물|파스|보호대|마사지기|수술|약(?:국|값|을|\s)|혼자|礼物|买给|护膝|手术|按摩仪|药|独自|(?<!带)我一个人))"  # '엄마 무릎에 좋은 선물'의 엄마는 함께 다니지 않는다
    topic = "" if going else rf"|(?:님)?(?:이|가|은|는|도|께서)\s|(?:님)?\s*(?:무릎|다리|허리|관절|발목){gift}"
    for rx, n in KIN_KO:
        for m in list(re.finditer(rf"(?:{rx})(?=(?:{WITH_KO}){topic}|\s*(?:두\s*분|둘(?=[이을\s])|를?\s*모시{'' if going else '|결혼'}))", rest)):
            count += n
            rest = rest[: m.start()] + "□" * (m.end() - m.start()) + rest[m.end() :]
        if n == 2 and count:  # '시부모님'을 셌으면 뒤의 '시아버님'은 같은 사람이다
            rest = re.sub(r"(?:시)?(?:어머니|어머님|아버지|아버님|엄마|아빠)", lambda m: "□" * len(m.group()), rest)
    m = re.search(rf"(?:친구|동료|동기|동창|선배|후배|언니|오빠|누나|형|동생|직원)(?:들)?\s*({KO_N})\s*(?:명)?(?:이?랑|과|와|하고)", text)
    if m:
        count += num(m.group(1))
    elif re.search(r"(?<!자)(?<!자 )친구(?:랑|와|하고)", rest):
        count += 1
    if count:
        return count
    rest = low
    if re.search(r"\bme and (?:him|her)\b", low):
        return 1
    many = "|".join(f"(?:{rx})s" for rx, n in KIN_EN if n == 1)  # 'my 2 titas', 'three cousins'
    for m in list(re.finditer(rf"\b(?:my|our|and|with|plus)\s+({EN_N})\s+(?:\w+\s+)?(?:{many})\b", rest)):
        count += num(m.group(1))
        rest = rest[: m.start()] + "#" * (m.end() - m.start() - 1) + " " + rest[m.end() :]
    for rx, n in KIN_EN:
        near = rf"(?:\bwith|\band|\bme|\bplus|&|\bn|,|\bmyself,?|\bare)\s+(?:and\s+|n\s+|&\s+)?(?:my|our)\s+(?:\w+\s+)?(?:{rx})\b|\bmy\s+(?:{rx})\s*(?:and|&|n|,)\s+(?:i|me|my)\b|\b(?:me|and),?\s+(?:{rx})\b|\b(?:my|our)\s+(?:{rx})(?:'s)?\s+(?:and|&)\b"
        if not going:
            near += rf"|(?<!for )(?<!visit )\b(?:my|our)\s+(?:{rx})\s+(?:is|are|has|have|can'?t|cannot|wants?(?! to know)|would|loves?|likes?|hates?|needs?|gets?)\b|\b(?:my|our)\s+(?:{rx})(?:'s|s')\s+(?:\w+\s+)?(?:knees?|back|legs?|hips?|ankles?|foot|feet|heart)\b"
        for m in list(re.finditer(near, rest)):
            count += n
            rest = rest[: m.start()] + "#" * (m.end() - m.start()) + rest[m.end() :]
        if n == 2 and count:  # 부모님을 셌으면 뒤의 어머니는 같은 사람이다
            rest = re.sub(r"\b(?:mum|mom|mother|dad|father)\b", "#", rest)
    if count:
        return count
    rest = text
    for rx, n in KIN_ZH:
        lead = r"(?:和|跟|陪|带(?:着|上)?|与|、)(?:我)?(?:的)?" + ("" if going else r"|(?<!给)我(?:的)?|(?<=[，。！？])")
        hurt = "" if going else rf"|(?:{rx})(?:的)?(?:膝盖|腿|腰|关节){gift}"  # '妈妈膝盖不好'
        for m in list(re.finditer(rf"(?:{lead})(?:{rx})(?![^，。！？]{{0,8}}(?:{STAYS})){hurt}", rest)):
            count += n
            rest = rest[: m.start()] + "#" * (m.end() - m.start()) + rest[m.end() :]
        if n == 2 and count:
            rest = re.sub(r"妈妈?|爸爸?|母亲|父亲", "#", rest)
    return count


# 돈 ------------------------------------------------------------------------

KO_SINO = {"일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "칠": 7, "팔": 8, "구": 9}
EACH = r"(?:한\s*사람\s*당|한\s*명\s*당|인당|1인|각자|각각|\beach\b|per (?:person|head|pax)|\bpp\b|a head|每人|每个人|人均|一个人)"
FOREIGN = r"[$€£¥]\s*\d|\d\s*(?:달러|불\b|유로|엔|위안|usd|sgd|aud|gbp|eur|myr|rm\b|dollars?|bucks|euros?|pounds?|quid|ringgit)|\brm\s*\d|人民币|马币|新币|港币|台币|澳元|澳币|美元|美金|欧元|日元|\d\s*(?:元|块)|\b(?:RMB|CNY)\b|위안"


def _sino(word: str) -> int:
    """'삼', '십이', '이십' 같은 한자어 숫자."""
    if "십" in word:
        a, b = word.split("십", 1)
        return KO_SINO.get(a, 1) * 10 + KO_SINO.get(b, 0)
    return KO_SINO.get(word, 0)


NO_BUDGET = r"(?:예산|돈|금액|가격)\s*(?:은|는|이)?\s*(?:상관\s*없|제한\s*없|신경|무제한|얼마(?:든|가\s*들어도))|\b(?:no|any) budget\b(?! (?:hotel|airline))|\b(?:forget|ignore|never mind|drop|remove) (?:about )?the budget\b|\b(?:budget|money|cost|price)(?: is|'s)? (?:doesn'?t matter|no (?:object|problem|issue)|not (?:an? )?(?:issue|problem|important)|isn'?t (?:an? )?(?:issue|problem))|预算(?:不限|无所谓|不是问题|没(?:有)?(?:限制|上限)|随便)|不限预算|钱不是问题|不(?:用|必)(?:管|考虑)(?:预算|钱)"
WON = r"韩元|韩币|\d\s*만\s*원|\bwon\b|krw|₩|만\s*원"


# 날씨와 취향 ---------------------------------------------------------------

RAIN_KO = r"(?:(?<![가-힣])비(?:가|는|도|까지)?\s*(?:이렇게\s*|갑자기\s*|또\s*|엄청\s*|쫄딱\s*)?(?:오|와|왔|온|올|래(?=[요.\s]|$)|내리|내려|쏟|퍼|맞|많이|계속|예보|소식)|우천|장마|소나기|폭우|호우|비\s*오는|(?<![가-힣])비(?=\s*(?:[ㅡㅠㅜ.!~,]|$|임(?=\s|$)|야(?=\s|$)|래|네(?=\s|$))))"
RAIN_EN = r"\brain(?:s|ing|y)?\b|(?<!the )(?<!\ba )(?<!to )\bshowers?\b(?! gel| room)|\bpour(?:s|ing)?\b(?! over)|\bdrizzl\w+|\bspitting\b|(?:chuck|bucket|tipp|piss)\w*(?: it)? down|\bdownpour\b|\bbucketing\b|\bsoaked\b|\bdrenched\b"
RAIN_ZH = r"下雨|雨天|有雨|下着雨|下(?:大|小|一整天|了)*雨|暴雨|落雨|雨(?:很|好|太)大|淋(?:成|湿|雨|了)|落汤鸡"
WIND = r"강풍|태풍|바람[^.!?]{0,8}(?:날아|날리|휘청)|바람(?:이|도)?\s*(?:너무|많이|세|쎄|강|엄청|심|미쳤|장난|불어서|불어)|\b(?:strong wind|high wind|windy|typhoon|gale|gust)s?\b|\bwind warning\b|blowing (?:a gale|hard)|大风|刮风|台风|妖风|风(?:很|太|好|真)?大|这风|那风|风[^，。]{0,4}站不稳"
INTRO = r"(?:깔아|설치해)\s*(?:줘서|주셔서|줬)|처음\s*(?:들어와|써|사용)\s*(?:봤|봅|보)"  # 서비스를 처음 쓴다는 인사
GRAY = r"흐리|흐린|흐림|흐려|구름(?:만|이)?\s*(?:잔뜩|많|껴|낀|끼)|\b(?:cloudy|overcast|gr[ea]y)\b|阴天|阴沉|多云|灰蒙蒙"
DRY = r"비(?:가|는|도)?\s*안\s*(?:오|와|온|올)"
FINE = DRY + r"|비(?:가|는)?\s*(?:그쳤|그치|멈|갰)|\bno (?:more )?rain\b|날(?:씨)?(?:가|이|도)?\s*(?:(?!안\s|별로|나쁘)[가-힣]{1,3}\s*){0,2}(?:갰|개었|좋|맑|화창)|맑(?:아|은|네|다|음|대)|화창|쨍쨍|해가?\s*(?:났|떴)|rain (?:has )?stopped|stopped raining|(?:not|isn'?t) raining|\b(?:fine|nice|good|lovely) weather\b|\b(?:sunny|sunshine|glorious|blue sk(?:y|ies))\b|clear(?:ed)? (?:sky|skies|weather|up)|weather(?:'s| is) (?:nice|good|clear|lovely|great)|雨[^，。]{0,2}停|不下雨|没(?:有|在)?下雨|(?:不|没)(?:再)?下了|天晴|晴天|大晴|出(?:大)?太阳|太阳出来|天气(?:很|真|变)?(?:好|晴)|放晴"
LATE = r"(?:오후|저녁|점심(?:때)?|낮|(?:12|1[3-9]|[1-6]|한|두|세|네|다섯|여섯)\s*시)\s*(?:쯤|경|넘어서?|이후|지나(?:서|면|고)?)?\s*(?:부터|에는?|엔)?\s*$|(?:下午|傍晚|过?中午(?:以后|之后)?|(?:[两二三四五]|1[2-7]|[2-5])点(?:钟)?)[^，。！？]{0,6}$"
LATE_EN = r"^[^.!?]{0,16}\b(?:from|after|around|at|by|until after|in the afternoon|this afternoon|later)\b(?! (?:the )?(?:morning|night|breakfast))|\b(?:afternoon|later)\s*$"
UNFAZED = r"^\s*(?:도|더라도|든\s*말든)\s*(?:상관|괜찮|좋|갈|가\s*[자고])|^[^.!?]{0,6}(?:doesn'?t|don'?t|won'?t|never) (?:bother|matter|stop|scare|worry)|^[^，。]{0,3}也?(?:没关系|无所谓|不怕|不要紧)"  # 비가 와도 괜찮다는 말이지 비가 온다는 말이 아니다
OTHER_DAY = r"어제|그저께|지난|아까|작년|재작년|저번|그때|去年|上次|上回|上个月|last (?:year|month|time)|내일|낼|모레|yesterday|last (?:night|week)|tomorrow'?s?|tmr|the other day|昨|前天|明|后天|大后天"
MAYBE = r"만약|만일|혹시|\bif\b|\bin case\b|要是|如果|万一"
MAYBE_AFTER = r"^\S{0,3}(?:으면|면(?!서)|\s*오면|\s*올\s*때)|^[^，。]{0,2}的话"


def read_weather(text: str, day_known: bool = False) -> str | None:
    """여행 날의 날씨. '비가 오면' 같은 가정과 다른 날의 날씨는 읽지 않는다. day_known은 여행 날을 말했다는 뜻이다."""
    low, found = text.lower(), []
    fine = [m.span() for m in re.finditer(FINE, low)]
    for kind, rx in (("clear", FINE), ("rain", RAIN_KO), ("rain", RAIN_EN), ("rain", RAIN_ZH), ("wind", WIND), ("cloudy", GRAY)):
        for m in re.finditer(rx, low):
            if kind != "clear" and any(a < m.end() and m.start() < b for a, b in fine):
                continue  # '비가 그쳤어요'의 비
            begin = max(low.rfind(x, 0, m.start()) for x in ".!?。！？,，\n")
            clause, after = low[begin + 1 : m.start()], low[m.end() :]
            if re.search(MAYBE, clause) or re.search(MAYBE_AFTER, after) or kind != "clear" and re.search(UNFAZED, after) and not (kind == "cloudy" and re.search(r"오늘|지금|today|今天|现在", clause)):
                continue
            if kind != "clear" and (re.search(DRY, low[m.start() : m.end() + 6]) or re.search(DRY, low[max(0, m.start() - 6) : m.end() + 3])):
                continue
            if kind == "wind" and re.search(r"^\s*(?:이\s*)?(?:불|세|부|있|심)[가-힣]{0,3}\s*[?？]|^\s*(?:today|now|tomorrow|there|outside)?\s*[?？]|^[^，。]{0,2}[吗嘛么]", after):
                continue  # '오늘 바람 많이 불어?'는 묻는 말이다
            other = re.search(rf"(?:{OTHER_DAY})" + r"(?!.*(?:지금|현재|오늘|\bnow\b|today|现在|今天))", clause)
            if other and (not day_known or re.search(r"어제|그저께|지난|아까|작년|저번|그때|yesterday|last|昨|前天|去年|上", other.group())):
                continue
            if kind == "rain" and (re.search(LATE, low[max(0, m.start() - 14) : m.start()]) or re.search(LATE_EN, low[m.end() : m.end() + 40]) or re.search(LATE_EN, low[max(0, m.start() - 12) : m.start()])):
                kind = "rain-pm"
            found.append((m.start(), kind))
    kinds = [k for _, k in sorted(found)]
    if not kinds:
        return None
    if "cloudy" in kinds and all(re.search(DRY, low[a : a + 12]) for a, k in found if k == "clear"):
        kinds = [k for k in kinds if k != "clear"]  # '구름만 잔뜩이고 비는 안 온대'는 흐린 날이다
    if "clear" in kinds and kinds[-1] == "clear":
        return "clear"
    for k in ("rain-pm", "rain", "wind", "cloudy", "clear"):
        if k in kinds:
            return k
    return None


INTEREST_WORDS = {
    "media-art": r"미디어\s*아트|빛\s*전시|몰입형|프로젝션|영상\s*(?:쏘|전시|아트)|\b(?:media art|immersive|digital art|light shows?|projections?)\b|媒体艺术|光影|沉浸|投影|数字艺术",
    "local-life": r"\b(?:small|fishing|little|quiet) villages?\b|\busual life\b|\bvillage life\b|现地|현지인|로컬|동네|골목|주민|사는\s*(?:모습|냄새|동네|골목)|\b(?:locals?(?! food)|authentic|neighbou?rhoods?|everyday life)\b|\breal life\b|\bdaily life\b|\bhow (?:the )?(?:locals|people) (?:here )?live\b|当地|本地人|遛弯|市井|菜市场|过日子",
    "food": r"먹는\s*게\s*남|먹으러|맛집|먹거리|사\s*먹(?=고|으|을|는|자)|주전부리|군것질|길거리\s*음식|미식|먹방|먹부림|\b(?:foodies?|good food|local food|for the food|street food)\b|美食|好吃的|小吃|吃货",
    "kids": r"키즈|(?:아이|애)(?:들)?(?:이|가|와|랑|하고)?\s*(?:갈\s*만|좋아할|놀|심심)|\b(?:kid[- ]friendly|for (?:the |my |our )?(?:kids|children)|family[- ]friendly)\b|亲子|遛娃|适合(?:小)?孩子|给孩子",
    "science": r"과학|우주|항공|로봇|로켓|천문|행성|별자리|비행기(?=\s*(?:라면|좋아|박물관|구경|덕후|를\s*좋아))|\b(?:science|space|aviation|rockets?|robots?|planes(?! ticket)|astronom\w+|planets?)\b|科学|科技馆|航空|太空|宇宙|火箭|机器人|天文|星空",
    "animals": r"목장|(?<![가-힣])말(?=\s*(?:을\s*)?(?:보고|보러|구경|농장))|동물|물고기|수족관|아쿠아|돌고래|펭귄|거북이|물개|승마|말\s*(?:타기|타고|태워|태우|먹이)|먹이\s*(?:주|체험)|\b(?:animals?|aquarium|fish(?! dish|ing| lunch| dinner| restaurant| place| meal| stew| for)|dolphins?|horses?|ponies|penguins?|sharks?|turtles?|zoo)\b|动物|水族|海豚|骑马|企鹅",
    "plants": r"식물|꽃|동백|수국|수목원|정원|\b(?:flowers?|plants?|botanic(?:al)?|gardens?|camellias?|hydrangeas?)\b|植物|山茶花?|赏花|(?<!看)(?<!棉)(?<!多)花(?!钱|园|了|费|样|生|时间|不|掉|个|[\d一两二三四五六七八九十几])",
    "history": r"역사|유적|전쟁|옛날\s*(?:집|이야기|얘기|물건|건물|모습)|\b(?:histor(?:y|ic|ical)|fort(?:s|ress(?:es)?)|ruins|war|ancient)\b|历史|古迹|遗址|战争",
    "culture": r"문화|전통|민속|신화|박물관|초가집|한옥|해녀\s*문화|\b(?:cultur(?:e|al)|traditional|folk|museums?)\b|文化|传统|民俗|博物馆",
    "art": r"미술|예술|전시|갤러리|그림|조각|\b(?:art|arty|galler(?:y|ies)|exhibitions?|paintings?)\b|美术|艺术|展览|画展|画廊|看展",
    "shopping": r"쇼핑|시장|기념품|선물|면세점|소품\s*샵|(?:좀|잔뜩)\s*사(?=고|려|야|갈|러)|\b(?:shopping|markets?|souvenirs?|gifts?|boutiques?)\b|购物|市场|纪念品|特产|伴手礼|手信|逛街|买(?:点|些)",
    "cafe": r"카페|커피|녹차|디저트|빵집|찻집|케이크(?=\s*(?:먹|맛|집|카페|좋))|(?<![가-힣])차(?=나?\s*(?:한\s*잔|한잔|마시))|\b(?:cafes?|café|coffee|tea|desserts?|bakery|cakes?)\b|咖啡|(?<!山)茶(?!花)|甜品|奶茶|kopi",
    "photo": r"사진|(?:노을|일몰|석양)(?!\s*(?:은|는|을|도)?\s*(?:안|못)\s*(?:봐|보|볼))(?!\s*(?:이\s*)?(?:전|이전|지기|까지))|필카|필름\s*카메라|출사|인생\s*샷|인증\s*샷|포토|인스타|(?<!일)찍(?=을|기|고|으|어)|\b(?:photos?|pictures|pics|photogenic|instagram(?:mable)?|(?<!before )(?<!before the )(?<!by )(?<!by the )(?<!until )sunsets?)\b|(?:日落|夕阳)(?!之?前)|晚霞|拍(?=照|山茶|花|海|日[出落]|夕阳|风景|美|点|些|几)|打卡|出片|照相|影相|靓相",
    "activity": r"체험|액티비티|액티|놀거리|카트|짚\s*라인|서핑|몸\s*(?:쓰|을\s*쓰|으로)|뛰어\s*놀|스릴|\bclimb(?= something| stuff)|\b(?:activit(?:y|ies)|hands-on|experiences?|rides?|kart(?:ing)?|thrill(?:s|ing)?|adrenaline|sporty|sports?|active|zip ?lin\w+|surf(?:ing)?)\b|体验|活动|卡丁|刺激|赛车|疯跑|放电|运动",
    "hiking": r"오름(?!\s*(?:티|센터))|등산|산행|트레킹|산길|오르막|산\s*타|\b(?:hik(?:e|es|ing)|hill ?walk\w*|climbing|oreums?|trek(?:king)?|summit|crater|uphill|walking boots)\b|爬(?:个|座|一)?[^，。]{0,2}山|爬[^，。]{0,3}火山|汉拿山|徒步|登山",
    "walk": r"산책|(?<!씩\s)(?<!씩)걷(?!었습|었어|어서\s*모)|걸을|걸으|걸어\s*다니|거닐|올레길|\b(?:stroll(?!er)\w*|walks?|walking|wander\w*)\b|散步|走走|走路(?!又|要|不|很|有|得|都|会|慢)",
    "sea": r"바다|바닷가|바닷|해변|해안|오션|모래사장|백사장|해수욕|\b(?:sea|ocean|beach(?:es)?|coast(?:al)?|seaside|waves)\b|海边|大海|海滩|看海|沙滩|海景|片海|(?<![上青])海(?!鲜|女|南|报|关|拔|带)",
    "nature": r"자연(?!사|유산)|풍경|경치|전망(?!대)|숲|나무(?!늘보)|공기\s*좋|폭포|들판|\b(?:nature|scenery|scenic|landscapes?|forests?|woods|trees|outdoorsy|waterfalls?|greenery|(?:good|nice|great|best|beautiful|amazing|with a|the) views?)\b(?! rooms?)|自然(?!史|遗产)|风景|森林|林子|瀑布",
    "healing": r"힐링|조용|한적|멍\s*때|멍때|바람\s*(?:이나|좀)?\s*쐬|쉬었다|푹\s*쉬|쉬고\s*싶|\b(?:relaxing|quiet|peaceful|calm|unwind|chill)\b|安静|放松|治愈|发呆|发发呆|吹吹风|清静|歇(?:歇|会)",
}
FOOD_WORDS = {
    "pork": r"흑돼지|돼지\s*고기|돼지|돈가스|돈까스|삼겹살|오겹살|고기집|고깃집|\b(?:black pork|pork|bbq|bacon|ham)\b|黑猪肉?|猪肉|猪排|烤肉",
    "seafood": r"비린\s*(?:거|걸|것|음식|내)|\bfish(?= (?:lunch|dinner|restaurant|place|meal|stew))|해산물|해물|전복|갈치|고등어|옥돔(?!\s*좀\s*사)|생선|새우|횟집|물회|초밥|문어|오징어|성게|(?<![가-힣])회(?:를|가|랑|나|\s*(?:먹|한)|덮밥|센터)|조개|\b(?:seafood|abalone|fish dish|shrimps?|prawns?|crabs?|shellfish|sashimi|sushi|squid|octopus)\b|海鲜|鲍鱼|带鱼|虾|螃蟹|贝类|生鱼片|刺身",
    "noodle": r"국수|칼국수|냉면|(?<!이)(?<!기)라면(?!\s*(?:환장|사족|껌뻑|뭐든|무조건|다\s*좋|정말\s*좋|좋아))|밀가루|(?<![가-힣])면(?=은|을|이|도|\s*(?:말고|요리|종류))|\b(?:noodles?|ramen|pasta)\b|面条|汤面|拉面|冷面|面食|吃(?:点|碗)?面(?!包)|碗面(?!包)",
    "vegetarian": r"채식|비건|사찰\s*음식|\b(?:vegetarians?|vegans?|veggie|pure veg|no meat|meat[- ]free|plant[- ]based)\b|素食|吃素|吃斋|茹素|全素",
    "chicken": r"닭(?!볶음탕집)|치킨|통닭|\bchicken\b|鸡肉|炸鸡|(?<!汤)鸡(?!蛋)", "beef": r"소고기|쇠고기|한우|\b(?:beef|steak)\b|牛肉|韩牛|(?<=吃)牛(?!奶|岛|角)",
    "meat": r"(?<![가-힣])고기(?!\s*국수)|\bmeat\b|(?<![猪牛鸡羊黑烤])肉",
}
RELAXED = r"급할\s*(?:건|거|것|게|일)[^.!?]{0,8}없|서두(?:를|르)[^.!?]{0,8}(?:없|않|말)|\b(?:no hurry|not in a (?:hurry|rush))\b|여유(?:롭|있|를)|느긋|천천히|쉬엄|널널|널럴|살살|숨\s*돌|무리(?:하지|\s*안)|한두\s*(?:곳|군데)만?|두어\s*(?:곳|군데)(?:만|\s*정도만)|(?:여기저기|이곳저곳|바쁘게|빡빡)[^.!?]{0,14}(?:싫|질색|별로|말고|부담)|\b(?:relaxed|slow(?:ly|er)?|slow down|easy[- ]?going|take it easy|no rush|not? (?:too )?(?:busy|packed|rushed)|leisurely|laid[- ]back|chilled)\b|轻松|悠闲|悠着|慢慢|(?<![快])慢(?:一)?(?:点|些)|太赶了|(?:不|别)[^，。]{0,3}(?:赶|急)|一两个(?:地方|景点)|不(?:要|想)走马|随便(?:看看|逛逛|走走)"
TIRED = (  # 다니다 지쳤다는 말. 일정이 있을 때는 천천히 가자는 뜻이다
    r"(?:힘들(?!면)|지쳤|지쳐|피곤|다리(?:가|도)?\s*아)[^.!?]{0,14}(?:쉬(?!운|울|웠|워)|줄이)|(?:좀|조금|잠깐|이제)\s*쉬(?:고\s*싶|엄|었으면|자|어\s*가)|\b(?:we|i)(?:'re|'m| are| am) (?:\w+ )?(?:tired|exhausted|worn out)\b(?! of (?!(?:all )?(?:the |this )?walking))|\bneed (?:a|some|to) (?:rest|break)\b|累了?[^。！？]{0,8}(?:休息|歇)|想(?:要)?(?:休息|歇)"
)
NOT_TIRED_BEFORE = r"(?:(?<![가-힣])(?:안|못)|하나도|별로|전혀)\s*$|\b(?:not|never|no longer|don'?t|doesn'?t|didn'?t|won'?t)\s+(?:\w+\s+)?$|(?:不|没|没有|不太|不怎么|不会|不用|不需要|别)$"  # '하나도 안 힘들어', '我们不累'
NOT_TIRED = r"\b(?:not|never|no longer)\b|(?:不|没)[^，。！？]{0,2}(?:休息|歇)"  # 지쳤다는 말로 잡힌 자리에 든 부정
NOT_TIRED_AFTER = r"(?:힘들|피곤하|지치|쉬)지\s*(?:는\s*|도\s*)?(?:않(?!게)|말)|쉬는\s*시간[^.!?]{0,8}(?:줄|빼|없)"
NO_CAR = (  # 차 없이 다닌다는 말. '차가 없는 길'이나 '차 막힘 없이'는 아니다
    r"(?<![가-힣])차\s*(?:가|는|도)?\s*없(?:어|이\s*(?:다니|여행|가|갈|둘러)|는데|고|습|네|음|지만|으)|뚜벅이|버스(?:로만|만\s*타|로\s*(?:다니(?!는\s*(?:단체|관광|사람|손님|팀))|다녀|다닐))|버스\s*정류장(?:에서|이|과|의)?\s*(?:가까|근처|옆)|\bno car\b(?! (?:park|sick|seat|trouble|problem|issue))|\b(?:without|don'?t have|do not have|haven'?t got) a car\b|\b(?:we|i) (?:don'?t|can'?t|do not|cannot) drive\b(?! (?:more|at night|after|far|that|too|long|over|much|in the dark))|\b(?:near|close to|next to) (?:a |the )?bus stops?\b|没(?:有)?(?:租)?车(?!位|流|辆|道)|不(?:会)?开车(?!去)|不自驾|(?:靠近|离)公交站|公交站(?:附近|旁)"
)
SEVERAL_DAYS = (  # 하루가 넘는 여행. '사흘 뒤'나 '3일 전'처럼 날을 세는 말은 아니다
    r"\d\s*박\s*\d\s*일|(?<![가-힣])(?:일|이|삼|사|두|세|네)\s*박(?!물|스|자|이|수|\s*(?:하고|한\s*뒤|하고\s*나서)\s*(?:갈|가|떠|돌아|나올))|(?:이틀|사흘|나흘|(?<![\d월])(?<!월 )[2-9]\s*일)\s*(?:(?:동안|간(?!에))(?!\s*(?:계속\s*|내내\s*)?(?:비|눈|바람|아팠|아파)|[^.!?]{0,12}(?:왔|있었|지냈|놀았|봤))|짜리|여행)|(?:이틀|사흘|나흘)\s*(?:치|일정|코스|계획|더)|(?<!\d)[2-9]\s*일\s*치|(?<!\bin )(?<!been here )(?<!been here for )(?<!stayed )(?<!stayed for )(?<!spent )(?<!last )(?<!past )(?<!after )(?<!every )(?<!within )(?<!kids )\b(?:two|three|four|five|six|[2-6])(?:-| )(?:more )?(?:days?|nights?)\b(?! (?:already|so far|ago|later|before|from now|after|early|old|pass|out\b))|(?<!第)(?<!过)(?<!已经)(?<!玩了)(?<!待了)(?<!住了)(?<!来了)(?<![\d月])[两二三四五2-5]\s*(?:天(?!气)|晚)(?:[一两二三四五1-5]\s*[夜晚天])?(?!后|前|以后|之后|以前|之前|内)"
)
A_WEEK = r"(?<!지난 )일주일(?!\s*(?:전|뒤|후|내내|에\s*한|마다))|(?<![가-힣])한\s*주(?=\s*(?:동안|간|내내|여행|일정|코스|치))|(?<!\bin )(?<!last )\b(?:a|one|two|three|2|3) weeks?\b(?! (?:ago|later|before|from now|after|early|old))|(?:一|两|二)(?:周|个?星期)(?!前|后|以后|之后|内|年)"  # 하루를 짚어 말하지 않았으면 여러 날 여행이다
MAKE_DAYS = r"늘려|늘리|바꿔|바꾸|만들어|더\s*(?:짜|추가|넣)|\b(?:make|extend|turn|change|give|add|need|want)\b|改成|变成|延长|安排|加"  # 지금 일정을 여러 날로 바꿔 달라는 말
ASK_WIND = r"바람[^.!?？]{0,8}(?:불어|불까|부나|부니|세|센가|강해|강한가|어때|불어요|불까요)\s*[?？]|\b(?:is|will) it (?:be )?(?:very |too |that )?windy\b|\bhow (?:windy|strong is the wind)\b|风(?:大|强)(?:不(?:大|强))?[吗嘛么]?(?=[?？])|有风吗|刮风吗|风(?:力)?有?多大"  # 바람이 센지 묻는 말
NEXT_DAYS = r"첫\s*날.*(?:둘째|이튿|다음|마지막)\s*날|1\s*일\s*차.*2\s*일\s*차|\b(?:day (?:one|1)|first day)\b.*\b(?:day (?:two|2)|(?:second|last) day)\b|第[一1]天.*第[二2]天"  # 첫날과 그다음 날을 함께 말했다
ONE_OF_DAYS = r"(?:첫|둘째|셋째|마지막)\s*날|(?:하루|[1-9]\s*일\s*차)(?:만|의?\s*일정|\s*코스)?|\b(?:first|second|third|last|one|single) (?:full )?day\b|\bday (?:one|two|three|\d)\b|第[一二三四]天|最后一天|其中|一天|一日"  # 여러 날 가운데 하루만 짜 달라고 했다
TONIGHT = r"오늘\s*(?:저녁|밤)(?!\s*(?:은|는|을|를|밥|식사|먹|비행기|배\b|숙소|호텔|까지|\S{0,4}\s*(?:떠나|돌아)))|(?<!fly )(?<!flight )(?<!leave )(?<!leaving )(?<!flying )\btonight\b(?!'s)|\bthis evening\b|今(?:天)?晚(?:上)?(?!的?(?:飞机|航班|酒店|住|走|回))"
NOT_TONIGHT = r"저녁\s*(?:이\s*되기\s*)?전|밤\s*전|그\s*전|약속|만나기로|만나야|오늘\s*(?:오후|낮)|(?<=\s)낮에|\bbefore (?:that|then|tonight|dinner)\b|\b(?:this|the) afternoon\b|\bdinner plans?\b|\bflying (?:home|back|out)\b|\bwe(?:'re| are)? stay(?:ing)?\b|有约|约了|下午|之前|今晚(?:我们)?(?:住|飞|回|走)|지금부터|그때까지|오늘\s*(?:하루|코스|일정)|비행기|공항|올라가|배\s*(?:를\s*)?타|콘서트|공연|\b(?:from now|until then|(?:rest of|plan) (?:the day|today)|whole day|leav(?:e|es|ing)|airport|flight|tickets?|concert)\b|从现在|离开|坐船|机场|剩下的时间|今天(?!晚)"  # 저녁은 따로 쓰고 그 전에 다니겠다는 말
AFTERNOON = (  # 오후에만 다닌다는 말. 오후의 날씨나 비행기를 말한 것은 아니다
    r"오후(?:에)?만|(?:내일|모레|요일)\s*오후(?:에|에는)?(?=\s|$)(?!\s*(?:늦게|\d|비(?![가-힣]*자)|눈|바람|떠나|돌아|공항|서울|(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|열한|열두)\s*시))|오전(?:은|에는|엔)\s*(?:안\s*돼|바빠|일이|회의|못)"
    r"|\bafternoon only\b|\bonly (?:the |in the |have the |have an )?afternoon\b|\b(?:tomorrow|just the|just one) afternoon\b(?! (?:flight|rain|it))|\bfree in the afternoon\b|(?:只有|只能|就)(?:在)?下午|(?:明天|后天)下午(?!有?雨|[\d一二两三四五六]|的?(?:飞机|航班)|回|走|飞|会?下雨)"
)
ONLY_AFTERNOON = r"오후(?:에)?만(?!\s*(?:다른\s*\S+\s*)?(?:바꿔|바꾸|수정|비워|빼))|오전(?:은|에는|엔)\s*(?:안\s*돼|바빠|일이|회의|못)|\bafternoon only\b|\bonly (?:the |in the |have the |have an )?afternoon\b|\bjust (?:the|one) afternoon\b|\bfree in the afternoon\b|(?:只有|只能|就)(?:在)?下午"  # 오전에는 다니지 않는다고 분명히 말했다
NOT_AFTERNOON = (  # '내일 오후에'가 나와도 하루를 오후로 줄이지 않는 말. 오전 이야기가 있거나, 오후에 다른 일이 있다
    r"오전(?!(?:은|에는|엔)\s*(?:안\s*돼|바빠|일이|회의|못))|아침|하루|종일|(?:그|이)\s*전|비행기|공항|집에\s*가|배\s*(?:를\s*)?타|반납|회의|미팅|수업|결혼식|약속|일이|바빠|안\s*(?:돼|되)|못|쉬(?!엄|운|웠)|쉴"
    r"|\bmorning\b(?! (?:is|we))|\b(?:whole|full|all) day\b|\bbefore (?:that|then)\b|\b(?:flight|leave|leaving|fly|flying|meeting|wedding|appointment|rest|nap|free)\b|上午|早上|一整?天|之前|飞机|离开|还车|开会|会议|婚礼|休息|有约|可能|下雨"
)
ONLY_MORNING = r"오전(?:에)?만(?!\s*(?:다른\s*\S+\s*)?(?:바꿔|바꾸|수정|비워|빼))|\bmornings? only\b|\b(?:only|just) (?:the |in the |have the |for the )?mornings?\b|\bplan (?:the|our|my) morning\b|\bfree in the morning\b|(?:只有|只能|只在|就)(?:在)?上午|上午有空"
AFTERNOON_BUSY = (  # 몇 시인지는 말하지 않고 오후에 다른 일이 있다는 말
    r"오후(?:에|에는|엔|는)?\s*(?:[^.!?\d]{0,10}\s)?(?:미팅|회의|약속|결혼식|수업|집에\s*가|비행기|공항|서울|떠나|돌아가|배\s*(?:를\s*)?타|렌터카\s*반납|반납|일이\s*있)"
    r"|\b(?:meeting|wedding|appointment|flight|flights|flying|leave|leaving)\b[^.!?\d]{0,24}\bafternoon\b|\bafternoon (?:meeting|wedding|appointment|flight)\b|\bkeep\b[^.!?]{0,20}\bafternoon (?:free|open|empty)\b"
    r"|下午[^，。!?\d]{0,6}(?:开会|会议|婚礼|有约|空出来|留空|坐飞机|的?飞机|坐船|离开|回|走|还车)"
)
AFTERNOON_REST = r"오후(?:에|에는|엔|는)?\s*(?:숙소|호텔|집)\S{0,3}\s*(?:에서\s*)?(?:쉬|쉴)|\b(?:rest|nap)\b[^.!?]{0,20}\bafternoon\b|\bafternoon (?:rest|nap)\b|下午[^，。!?]{0,6}休息"
ARRIVING = r"도착|내려|내리|\b(?:arriv\w*|land(?:s|ing)?)\b|到达|抵达|到济州"
AFTERNOON_ARRIVAL = r"오후(?:에|에는|엔)?\s*(?:[^\s.!?\d]{1,8}\s*){0,2}(?:도착|내려|내리)|\b(?:arriv\w*|land(?:s|ing)?)\b[^.!?\d]{0,24}\bafternoon\b|下午[^，。!?\d]{0,6}(?:到达|抵达|到济州|落地)"
MORNING_OFF = r"오전(?:은|에는|엔|을)?\s*(?:비워|비우|빼(?!곡)|쉬(?!엄|운|워|우|웠))|\b(?:leave|keep) (?:the |my |our )?mornings? (?:free|open|empty)\b|\bno morning (?:stops?|plans?)\b|上午(?:空出来|留空|不安排|不要安排|休息)"
CAPABLE = r"^\s*(?:너는?|넌|여기(?:서|서는)?|이\s*(?:서비스|앱)(?:는|은)?)?\s*(?:뭐|뭘|무엇을|어떤\s*(?:걸|일을))\s*(?:할\s*수\s*있|해\s*줄\s*수\s*있|도와줄\s*수\s*있)[^\s?？]{0,4}\s*[?？.!~]*\s*$|\bwhat can (?:you|this) (?:app |site )?(?:help|do\b(?! (?:in|at|on|near|there|about|if|when|with|to|for)))\b|\bhow (?:do you|does (?:this|it)) work\b|^(?![\s\S]*(?:下雨|下雪|刮风|天气))[\s\S]*你(?:都)?(?:能|会|可以)(?:帮我?)?(?:做|干)?(?:些)?什么"
WHO_ARE_YOU = r"(?:너는?|넌|당신은?)\s*(?:도대체\s*)?누구|누구(?:세요|신가요|십니까)|\bwho are you\b|진짜\s*사람|사람이(?:야|에요|세요|신)|로봇이|챗봇|(?:ai|에이아이)\s*(?:야|예요|인가|세요)|real person|\ba bot\b|are you (?:an? )?(?:ai|human|robot|real)|你是(?:机器人|真人|ai|谁)"
_CITY = r"서울|부산|대구|인천|광주|대전|울산|강릉|경주|여수|전주|속초|도쿄|오사카|후쿠오카|방콕|파리"
_CITY_EN = r"seoul|busan|incheon|gyeongju|tokyo|osaka|fukuoka|bangkok|paris|london"
_CITY_ZH = r"首尔|釜山|仁川|庆州|东京|大阪|福冈|北京|上海|曼谷"
OTHER_CITY = rf"(?:{_CITY})\s*(?:에서\s*|에\s*|의\s*)?(?:하루\s*)?(?:맛집|여행|관광|일정|코스|명소|구경|갈\s*만|놀\s*만|가\s*볼|날씨|데이트)(?!\s*(?:을|를|차|중에?|온|왔|와서|오는))|\b(?:trip|itinerary|tour|plan|things to do|restaurants?|food|weather|places?|eat|guide)\b(?:(?!\b(?:live|from|fly|flight|back|return)\b)[^.!?,]){{0,16}}\b(?:in|to|around|of|for|visit)\s+(?:{_CITY_EN})\b|\b(?:{_CITY_EN}) (?:trip|itinerary|food|restaurants?|tour|weather)\b|(?:{_CITY_ZH})(?:的)?(?:美食|旅游|行程|景点|一日游|好玩|有什么|攻略|天气|哪里)|去(?:{_CITY_ZH})(?:玩|旅游)"
def other_city(text: str) -> bool:
    """제주 밖의 도시를 두고 부탁하는 말인가. '부산 여행은 취소했고 내일 코스 짜 줘'처럼 그 도시는 지난 이야기이고 부탁이 따로 있으면 아니다."""
    if not re.search(OTHER_CITY, text, re.I):
        return False
    parts = [x for x in re.split(r"[.!?。！？，,\n]|(?<=[았었했]고)\s|(?<=는데)\s|(?<=운데)\s|(?<=처럼)\s|(?<=말고)\s|(?<=지만)\s|\b(?=before\b|but\b)", text, flags=re.I) if x and x.strip()]
    asks = lambda x: re.search(f"{PLEASE}|{PLAN}|{WISH}|{ASK}", x, re.I)  # noqa: E731
    away = [x for x in parts if re.search(OTHER_CITY, x, re.I)]
    rest = [x for x in parts if x not in away]
    if not away:
        return False  # 'a place to eat before going to Busan'
    return any(asks(x) and not re.search(CITY_PAST, x, re.I) for x in away) or not any(asks(x) for x in rest)


CITY_PAST = r"취소|했고|했는데|봤는데|다녀왔|갔다\s*왔|\b(?:cancell?ed|went to|did|visited|too spicy|before|after)\b|처럼|말고|보다|끝나|끝났|마치고|取消|去过|玩过|结束"
JEJU = r"제주|서귀포|성산|애월|협재|중문|\bjeju\b|\bseogwipo\b|济州|西归浦"
OFF_TOPIC = r"주식|농담|\bjokes?\b|笑话|비트코인|(?<![가-힣])코인(?!\s*(?:락커|주차|세탁))|로또|영화\s*(?:나|를|좀|하나)?\s*(?:추천|보)|노래\s*(?:좀\s*)?(?:추천|불러)|(?<![가-힣])시\s*(?:하나|한\s*편)\s*(?:써|지어)|\bstocks\b|\bstock (?:price|market|tips?)\b|\bbitcoin\b|\b(?:movies?|songs?|poems?)\b(?! (?:filming|locations?|set))|\bwrite (?:me )?(?:some )?code\b|股票|比特币|彩票|(?:推荐|看|有)(?:什么|哪些?|一?部|几部|点)?(?:好看的)?电影(?!取景|拍摄|里|的?地方)(?![^。]{0,12}(?:取景|想去))|电影推荐|写(?:一?首|一?个|段)?(?:诗|歌|代码)"  # 여행과 상관없는 말
SEE_SUNRISE = r"(?:일출|해돋이|해\s*뜨는\s*(?:것|거|모습)?)\s*(?:을|를|도|이|은)?\s*(?:꼭\s*|같이\s*)?(?:보(?!다\s*(?:더|는|도|먼저))|볼|구경|명소|맛집|예쁜)|\b(?:see|watch(?:ing)?|catch|for|enjoy)\b (?:the |a )?(?:\w+ )?sunrise|sunrise (?:spot|view)s?|(?:看|赏)(?:海上)?日出|日出(?:景点|在哪)"
SEE_SUNSET = r"(?:일몰|노을|석양|해넘이|해\s*지는\s*(?:것|거|모습))\s*(?:을|를|도|이|은)?\s*(?:꼭\s*|같이\s*)?(?:보(?!다\s*(?:더|는|도|먼저))|볼|구경|명소|맛집|예쁜)|\b(?:see|watch(?:ing)?|catch|for|enjoy)\b (?:the |a )?(?:\w+ )?sunsets?|sunset (?:spot|view)s?|(?:看|赏)(?:海边)?(?:日落|夕阳|晚霞)|(?:日落|夕阳)(?:景点|在哪)"
NIGHT_VIEW = r"야경|밤\s*풍경|\b(?:night[- ]?(?:time )?(?:views?|scenery|lights)|city lights)\b|夜景"
NOT_WANTED = r"(?:\b(?:don'?t|do not|not|no|never|without|skip|won'?t)\s+(?:\w+\s+){0,3}|不(?:想|要|用|太想)?(?:去)?)$"  # '不看日落'
SUNSET_ASK = r"해\s*(?:가|는)?\s*(?:몇\s*시|언제)[^.!?]{0,8}(?:져|지(?!나)|질|집|떨어)|해\s*(?:가\s*)?지는\s*(?:시간|시각)|(?:일몰|해넘이)\s*(?:시간|시각|(?:은|이)?\s*(?:몇|언제))|(?:몇\s*시|언제)[^.!?]{0,6}(?:어두워|깜깜|해\s*(?:가\s*)?(?:지|져))|\b(?:when|what time)\b[^.!?]{0,16}\b(?:sunset|sun sets?|sun go(?:es)? down|dark)\b|\bsunset time\b|几点[^，。]{0,4}(?:日落|天黑|太阳下山)|(?:日落|天黑|太阳下山)[^，。]{0,4}(?:几点|什么时候|时间)|什么时候(?:日落|天黑)"
SUNRISE_ASK = r"해\s*(?:가|는)?\s*(?:몇\s*시|언제)[^.!?]{0,8}(?:떠|뜨|뜰|뜹)|해\s*(?:가\s*)?뜨는\s*(?:시간|시각)|(?:일출|해돋이)\s*(?:시간|시각|(?:은|이)?\s*(?:몇|언제))|(?:몇\s*시|언제)[^.!?]{0,4}해\s*(?:가\s*)?(?:뜨|떠)|\b(?:when|what time)\b[^.!?]{0,16}\b(?:sunrise|sun rises?|sun come(?:s)? up)\b|\bsunrise time\b|几点[^，。]{0,4}(?:日出|天亮)|(?:日出|天亮)[^，。]{0,4}(?:几点|什么时候|时间)"
AGE = r"(?<!\d)(\d{1,2})\s*(?:살(?!\s*(?:때|차이|연상|연하|어리|많))|세(?![가-힣]))|(?<!\d)(\d{1,2})[- ]years?[- ]olds?|(?<!\d)(\d{1,2})岁(?!的?时候|那年)|(?<!\d)(?<!결혼 )(?<!사귄 지 )(\d{1,2})\s*개월|(?<!\d)(\d{1,2})[- ]months?[- ]olds?|(?<!\d)(\d{1,2})个月(?:大|的(?:宝|孩))"
NOT_CHILD_AGE = r"(?:살|세|岁)\s*(?:정도\s*)?(?:더\s*)?(?:많|어(?:리|려(?!워))(?!지\s*않)|어린(?!이)|차이|연상|연하|위|아래)|\byears? (?:older|younger|apart)\b|(?:大|小|差)[^，。]{0,3}岁|岁(?:的)?(?:年龄)?差|강아지|반려견|(?<![가-힣])개(?:는|가|랑|와|도|를)|고양이|댕댕이|\b(?:dogs?|pupp(?:y|ies)|cats?)\b|狗|猫"  # 함께 가는 아이의 나이가 아니라 연인의 나이 차이나 반려동물의 나이다
TOO_FAR = r"(?<!안 )너무\s*멀(?!지\s*않)|(?:더|좀|조금)?\s*(?<![가-힣])가까운\s*(?:데|곳)(?:으)?로|(?<!not )(?<!isn't )\btoo far\b|\b(?:somewhere|something|anything) closer\b|(?<!不)太远|(?:换|改)[^，。]{0,4}近|近一?点"  # 어디라고 이름을 대지 않고 멀다고 했다
FAR_BASE = r"(?:숙소|호텔|공항|집|주차장|펜션|리조트)(?:이|가|은|는|에서|까지|랑)?\s*[^.!?]{0,6}(?:멀|가까)|\b(?:hotel|airport|our place|parking|guesthouse)\b[^.!?]{0,14}\b(?:too far|closer)|(?:酒店|民宿|住的地方|机场|停车场)[^，。]{0,6}(?:远|近)"  # 들르는 곳이 아니라 묵는 곳이 멀다는 말
FINISH_EARLY = (  # 몇 시까지인지는 말하지 않고 일찍 끝내자는 말
    r"(?<!아침 )(?<!아침에 )일찍(?:감치)?\s*(?:좀\s*)?(?:(?:숙소|호텔|집)\S{0,3}\s*)?(?:들어가(?!는|면)|끝내(?!면)|마치(?!면)|마무리|돌아가(?!면)|복귀|쉬(?:자|러|고\s*싶))|\b(?:head|heading|go|going|get|come) (?:back|home)(?: to (?:the |our )?\w+)? (?:early|earlier|sooner)\b|\b(?:finish|end|stop|wrap (?:it |things )?up)(?: (?:the |our )?(?:day|trip|it|things|today))? (?:early|earlier|sooner)\b|\bcall it a day\b"
    r"|(?<!不想)(?<!不用)(?:早(?:一?点|些)儿?|提早|提前)(?:回|结束|收工|休息)"
)


def tired(text: str) -> bool:
    """지쳐서 쉬어 가고 싶다는 말인가. '하나도 안 힘들어'나 'not tired'는 그 반대다."""
    low = text.lower()
    return any(not re.search(NOT_TIRED_BEFORE, low[: m.start()]) and not re.search(NOT_TIRED, m.group()) and not re.search(NOT_TIRED_AFTER, low[m.start() : m.end() + 8]) for m in re.finditer(TIRED, low))


TOO_PACKED = (  # 지금 일정이 빡빡하다는 불평이나 빡빡하지 않게 해 달라는 말. PACKED보다 먼저 본다
    r"(?:너무|좀|조금|꽤|엄청|많이|일정이|코스가)\s*(?:너무\s*)?(?:빡빡(?!하게|해도)|꽉\s*[찬찼]|바쁘(?!게)|바빠|촘촘(?!하게))|(?:일정이|코스가|곳이|데가|장소가|방문지가)\s*(?:너무\s*)?많(?!이)|(?<!사람이 )(?<!사람 )(?<!돈이 )(?<!차가 )(?<!관광객이 )너무\s*많(?!이)|빡빡(?:하네|하다|하지\s*않|하잖|해요?\s*(?:[.!~]|$)|한\s*(?:것|거|듯))"
    r"|(?:일정|코스|곳|군데|장소|방문지|데|개수)\s*(?:을|를|도|만|정도)?\s*(?:좀\s*|조금\s*|몇\s*개\s*|짧게\s*)*(?:줄여|덜어)|(?:일정|코스)\s*(?:을|를|은|이)?\s*(?:좀\s*|조금\s*|더\s*)*(?:짧게|가볍게|느슨하게|헐렁하게)|^\s*하나만\s*(?:줄여|덜어)|^\s*(?:좀\s*|조금\s*)?(?:줄여|덜어)\s*(?:줘|주)|\b(?:too|a bit|a little|less|not (?:so|too|that)) (?:packed|rushed|busy|full|tight|hectic)\b|\btoo many (?:stops|places|things)\b|\bfewer (?:stops|places)\b|\bmake (?:it|things|the (?:plan|itinerary|day|trip|course|schedule)) (?:a (?:bit|little) |much )?(?:shorter|lighter|easier|slower)\b|\bshorter (?:plan|itinerary|course|schedule)\b|\b(?:it'?s|that'?s|this is) too much\b(?! money)"
    r"|太(?:紧凑|紧|赶|满|累)|(?<!人)太多了?|不要太(?:紧|满)|少(?:去|安排|排)(?:几|一两|点)|行程[^，。！？]{0,4}(?:短|少|松)(?:一?点|一些|些)"
)
PACKED = r"能[^，。]{1,3}多少[^，。]{1,4}多少|갈\s*수\s*있는\s*(?:만큼|데)\s*(?:다|전부)|\bmaximum\b[^.!?]{0,16}(?:spots?|places|sights|stops)|알차|(?<!안 )빡빡(?!하지|한\s*건)|빡세|꽉\s*(?:찬|채)|최대한\s*많이|많이\s*(?:보|돌)|뽕\s*뽑|\b(?:packed(?! lunch)|as many as|as much as possible|jam[- ]packed)\b|紧凑|多看(?!看)|尽量多|\bcram\b|as much as (?:we can|human\w+)|squeeze in as|特种兵|玩个够|排满|塞满"
TOO_LOOSE = r"너무\s*(?:널널|널럴|헐렁|느슨|한가|비(?=었|어))|(?:일정이|코스가)\s*(?:좀\s*)?(?:널널|헐렁|느슨|비어)|\btoo (?:empty|slow|light|relaxed|few (?:stops|places))\b|太(?:松|少|闲)(?!了?人)"  # 지금 일정이 헐겁다는 불평
MORE_STOPS = (  # 몇 곳 더 넣어 달라는 말. 무엇을 넣을지는 밝히지 않았다
    r"(?:^|[.,!?]\s*|(?:일정|코스|곳|군데|데|개|하나|좀|조금)(?:에|을|를|만)?\s*)더\s*(?:넣어|추가해|채워)|\badd (?:some |a few |a couple |one |two |another )?(?:more )?(?:stops?|places?|sights?|spots?)\b|\b(?:fit|squeeze|cram) (?:in )?(?:more|another|one more)\b"
    r"|(?:多|再)(?:加|安排|去|排)(?:几|一|两)?个(?:地方|景点|站)|多(?:加|安排|排)(?:几个|一?点)"
)
EASY_WALK = r"무릎|휠체어|지팡이|발목|관절|거동|보행|유모차|깁스|다리가?\s*(?:불편|아프|아파|안\s*좋|다쳤)|허리\s*(?:삐끗|아프|아파|가\s*안|안\s*좋|디스크)|(?:걷기|걷는\s*(?:건|게|거))\s*(?:힘|어려|불편|안\s*되)|(?:오래|많이|멀리|잘)\s*못\s*(?:걷|걸)|못\s*걸(?:어|으)|(?:많이|오래)\s*걷(?:지|기|는\s*(?:건|거|데|곳|코스)[^.!?]{0,6}(?:안|빼|싫|힘|무리|못|말))|계단[^.!?]{0,8}(?:힘|못|빼|싫|무리)|(?:can'?t|cannot|not|don'?t) (?:manage|do|handle) (?:many |too many )?(?:stairs|steps|hills|long walks)|\bno (?:stairs|steps|long walks)\b|楼梯[^，。]{0,8}(?:不|别|难)|爬不(?:动|了)|숨차|임산부|임신|wheelchair|(?:bad|sore|dodgy|dicky) (?:knees?|back|hip|legs?|ankle)|walking stick|crutch\w*|(?:can'?t|cannot|hard to|not) walk (?:far|much|long|too)|(?:did|sprained|twisted|hurt) (?:her|his|my|their) (?:ankle|knee|back|leg)|\b(?:hip|knees?) (?:is|are)\b|pregnant|stroller|pushchair|\bpram\b|腿脚|轮椅|拐杖|膝盖|走不(?:得?好?远|动|了|到)|[脚腿](?:还|很|好|有点|仲)?(?:痛|疼|受伤|扭|酸)|费腿|怀孕|孕妇|婴儿车"
LANDED = r"도착했|내렸|착륙했|\blanded\b|\barrived\b|\bgot in\b|到了|落地了|已经到"
SPRY = r"(?:걷는\s*(?:건|거)|걸음)[^.!?]{0,12}(?:잘|문제\s*없|괜찮)|그\s*걱정은\s*마|in good shape|don'?t go easy|(?:walk|hike) (?:just )?fine"
INDOOR = r"(?:고|서|데|까|,|^)\s*안에서만|밖에\s*나가는\s*(?:건|거|게)[^.!?]{0,6}(?:빼|싫|별로)|실내(?:만|로만|로\s|\s*(?:위주|코스|관광|여행|데이트|놀이|추천|장소|일정|쪽|에만|에서만))|지붕\s*있|밖(?:은|에|에는)?\s*(?:싫|말고|못\s*있|안\s*나)|밖에서\s*보는\s*(?:건|거)[^.!?]{0,6}빼|비\s*안\s*맞|\bindoors?\b|under (?:a|one|the) roof|\bcovered\b|somewhere dry|stay(?:ing)? (?:dry|inside)|室内|屋里|不想出去"
OUTDOOR_NO = r"(?:야외|바깥|실외|밖에서\s*보는\s*건)[^.!?,]{0,10}(?:말고|빼|싫|제외|안\s*(?:가|돼))|no(?:thing)? outdoors?|not outdoors?|(?:户外|室外)[^，。]{0,4}(?:撤|不|别|免|取消)|不[^，。]{0,3}(?:户外|室外)"
OUTDOOR_OK = r"(?:실내|비)\s*(?:상관\s*없|괜찮)|야외도\s*(?:괜찮|좋|돼)|outdoors? (?:is|are) (?:fine|ok)|室外也|户外也"
MIXED = r"(?:바깥|밖|야외)[^.!?]{0,14}(?:그\s*후|다음|나중)|(?:outdoor\w*|outside)[^.!?]{0,40}\b(?:then|before|first|after)\b|first[^.!?]{0,20}inside"
EATERY = r"식당|음식점|밥집|맛집|\brestaurants?\b|\bplaces? to eat\b|餐厅|餐馆|饭店"
TOO_DEAR = (  # 지금 일정이 비싸다는 불평이나 더 싸게 해 달라는 말
    r"너무\s*비싸(?!지)|(?<!안\s)비싸(?:네|다(?![가-힣])|요(?!\?)|서)|(?:비용|돈|예산|경비)\s*(?:을|를)?\s*(?:좀\s*|조금\s*|더\s*)*(?:줄여|줄이|아껴)|(?:더|좀|조금)\s*싸게|싸게\s*(?:좀\s*)?(?:안\s*(?:될|돼|되)|해\s*줘|해\s*주|부탁|될까|바꿔)"
    r"|\b(?:too|bit|little|so) (?:expensive|pricey|costly)\b|\bfor less\b(?! than)|\b(?:cut|lower|reduce|bring down) (?:down )?(?:the |our )?(?:costs?|price|total|spending)\b|\b(?:make it|something|anything) cheaper\b|太贵|贵了|(?:便宜|省)(?:一?点|一?些)"
)
THRIFTY = r"비싼\s*(?:데|곳|거|것)(?:는|은)?\s*(?:사양|말고|빼|싫|부담|안\s)|저렴|싸게|(?<!비)싸고(?=\s)|(?<!비)싼(?=\s)|값싼|가성비|아끼|아껴|거지(?:라|예|야|임|여)|돈\s*(?:이|도)?\s*(?:없|부족)|돈\s*안\s*(?:드|쓰)|빠듯|무료\s*(?:로|관광|위주)|공짜|\b(?:cheap(?:er|ly)?|low[- ]cost|save money|budget-friendly|shoestring|broke|skint|tight budget|free (?:places|attractions|stuff|things))\b|便宜(?!吗)|省钱|没(?:什么)?钱|不(?:要|用|花)钱|穷(?:游|学生)|免费(?:的)?(?:景点|地方)"


HUNGRY = r"배\s*고(?:프|파)|아직\s*(?:밥|식사)[^.!?]{0,6}(?:못|안)|haven'?t eaten|\b(?:starving|hungry|famished)\b|还没吃(?!过)|饿"
FULL_NOW = r"\bpacked (?:our own |a |some )?(?:lunch|sandwiches)\b|(?:带|买)(?:了|的)[^，。]{0,3}(?:紫菜包饭|三明治|面包|便当|饭团)|(?:컵\s*라면|김밥|도시락|빵|편의점)[^.!?]{0,14}(?:때웠|먹었|해결)|just had (?:brunch|breakfast)|\b(?:so|damn|too|really|still) full\b|(?:방금|막|아까)\s*[^.!?]{0,14}먹었|배(?:가)?\s*(?:불러|부르|안\s*고)|just (?:ate|had (?:lunch|a big))|\b(?:stuffed|i'?m full|we'?re full)\b|刚[^，。]{0,16}吃(?:完|饱|过)|饭[^，。]{0,3}吃(?:过|完)了?|吃饱|撑死"


def read_traits(text: str) -> dict:
    """속도, 걷기, 실내, 절약처럼 글 전체의 뜻으로 읽는 것."""
    low, out = text.lower(), {}
    if re.search(OUTDOOR_OK, low):
        out["indoor_only"] = False
    elif re.search(INDOOR, low) and not re.search(MIXED, low) and not re.search(r"실내에서\s*바다|室内外", low):
        out["indoor_only"] = True
    if re.search(OUTDOOR_NO, low):
        out["no_outdoor"] = True
    if re.search(TOO_LOOSE, low):
        out["pace"] = "packed"
    elif re.search(RELAXED, low) or re.search(TOO_PACKED, low):
        out["pace"] = "relaxed"
    elif re.search(PACKED, low):
        out["pace"] = "packed"
    if any(not re.search(STAYS, re.split(r"[.,!?，。]", low[m.start() : m.end() + 48])[0]) for m in re.finditer(EASY_WALK, low)) and not re.search(SPRY, low):
        out["easy_walk"] = True
    if re.search(THRIFTY, low):
        out["thrifty"] = True
    if re.search(FULL_NOW, low):
        out["lunch"] = "no"
    elif re.search(HUNGRY, low):
        out["lunch"] = "yes"
    return out


# 돌아갈 곳과 일정 고치기 ----------------------------------------------------

JOINER = re.compile(r"\s*(?:,|、|이랑|랑|하고|와|과|및|이니|니|and|&|和|跟|또는|or)?\s*(?:the\s+)?", re.I)  # 이름과 이름을 잇는 말
RETURN = r"(?<=ship )leaves without|다녀\s*(?:올|오|와)|다시\s*(?:와|오|올)|돌아\s*(?:와|올|오|가)|(?<!아침 )(?<!내일 )(?<!모레 )(?<!휴가 )복귀|왕복|come back|get back|be back|(?<!everyone )(?<!people )(?<!folks )(?<!friends )\bback (?:by|at|before|to|there|home|in the door|in time)\b|\bhome by\b|\breturn(?:ing)?\b(?! the)|\bback here\b|\bat the same (?:venue|place|hotel|spot)\b|들어\s*(?:오면|올래|올게|오고\s*싶|와야)|(?<!头一)(?<!第一)(?<!第二)回来|返回|往返|回到|回酒店"
PLAY = r"[^.!?,]{0,12}(?:놀|보고|볼|구경|둘러|즐|먹|쉬|쐬|사진|하고\s*싶|걷|산책|시간\s*보|끝)"
ARRIVE = r"공항\s*(?:에\s*)?(?:[^.!?]{0,8}\d\s*(?:시|:\d\d)[^.!?]{0,6})?(?:도착|착륙)(?!해야)|비행기[^.!?]{0,10}(?:도착|내려)|\b(?:just )?landed (?:at|in)\b|\bland(?:s|ing)?\b(?! back)|(?:flight|we|i) (?:arrives?|gets? in)|arriv(?:e|ing) (?:at|in) (?:the airport|jeju)|落地|(?:到|抵达|到达)(?:济州)?(?:国际)?机场|下飞机"

REMOVE_WORDS = r"remove|drop|skip|lose|axe|delete|cancel|bin|scrap|ditch|cut|leave out|take out|get rid of|forget(?: about)?"
GAP = r"(?:(?!넣(?!은\s*거)|추가|싶|갈래|포함|[가-힣]고\s)[^.!?,，。])"  # 사이에 다른 동작이 끼면 뒤의 말은 다른 곳의 것이다
REMOVE_AFTER = rf"^\s*(?:은|는|을|를|만|도)?\s*(?:좀\s*|그냥\s*)?(?:빼|뺄|제외|취소|삭제|없애|말고|안\s*(?:갈|가고|가도|볼)|가기\s*싫|건너|패스|지워|지우|지울)|^\s*(?:은|는|도)\s*{GAP}{{0,18}}?(?:패스|빼|뺄|제외|포기|안\s*갈|못\s*가(?!\s*[봤본]))|^[^，。！？]{{0,3}}(?:不去|不要|算了|去掉|删|撤|砍|取消|拿掉|划掉|不用(?:排|安排|去|吃)|不必)|^[^。！？]{{0,14}}(?:来不及|cancel|去掉|删掉|取消)"
REMOVE_BEFORE = rf"(?:\b(?:{REMOVE_WORDS})|without|don'?t (?:want to )?(?:go to|visit|include)|not? (?:go to|visit)|去掉|删掉|删除|取消|不去|不想去|跳过|别去|把)\s*(?:the\s+)?$"
# 싫다는 말. 일정에 있으면 빼고, 없으면 앞으로도 넣지 않는다
REFUSE_AFTER = (
    rf"^\s*(?:은|는|이|가|을|를|도)?\s*{GAP}{{0,10}}?(?:싫|별로|질색|취향\s*(?:은|이|도)?\s*(?:아니|아님|아닌)|관심\s*(?:도\s*)?없|(?:가|보)고\s*싶지\s*않|안\s*(?:가고\s*싶|땡|끌|내키|좋아|볼래|가도)|재미\s*없|지루|지겨|질렸|필요\s*없|뺐으면|빠졌으면|(?:너무|좀)\s*(?:비싸|비싼|멀|힘들|부담))"
    r"|^\s*(?:(?:is|sounds?|looks?|seems?)\s+)?(?:(?:a bit|really|kind of)\s+)?(?:not for (?:me|us)|too (?:expensive|far|boring|pricey|crowded|touristy)|boring|overrated)|^\s*(?:isn'?t|is not|not)\s+(?:really\s+)?(?:my|our|for) (?:thing|me|us)"
    r"|^[^，。！？]{0,6}(?:没兴趣|没有兴趣|不感兴趣|太贵|太远|没意思|不想去|不想看|不喜欢|不用去|不看了|就算了)"
)
REFUSE_BEFORE = r"(?:\bother than|\banything but|not (?:interested in|keen on|into)|(?:don'?t|do not|didn'?t) (?:really )?(?:like|fancy|care for|want(?: to (?:see|go to|visit|do))?)|\bhate|\bavoid|\bnot?|no interest in|rather not (?:see|go to|visit)|不喜欢|不想(?:去|看|要)?|不要|讨厌)\s*(?:the\s+)?$"
OUT_BEFORE = r"\b(?:leav(?:e|ing)|take|cut|keep)\s*(?:the\s*)?$"  # leave … out
# 빼지 말라는 말. 일정에 있으면 앞으로도 지키고, 없으면 넣는다
KEEP_AFTER = r"^\s*(?:은|는|을|를|도|만)?\s*(?:절대\s*|꼭\s*|제발\s*|그냥\s*)*(?:빼|제외하|취소하|삭제하|지우|없애|바꾸|건너뛰|놓치(?:고\s*싶)?)지\s*(?:는\s*)?(?:마|말|않)|^\s*(?:은|는|을|를)?\s*(?:그대로(?!\s*(?:말|빼))|남겨|놔\s*[둬두주줘]|둬|두(?:고|어|세요|자|면|십))|^\s*(?:stays?|as (?:it )?is)\b|^[^，。！？]{0,2}(?:(?:不要|别|不用)(?:去掉|删|取消|跳过|换)|保留|留着|不动|不变)"
KEEP_BEFORE = rf"(?:(?:don'?t|do not|never)\s+(?:want to\s+)?(?:{REMOVE_WORDS}|miss|touch|change)|\bkeep|(?:别|不要|不用)(?:把)?(?:去掉|删掉|删除|取消|跳过|换掉|错过)|不想错过|保留|留着)\s*(?:the\s+)?$"
NOT_BEEN_AFTER = r"^[^.!?,，。]{0,14}?(?:안|못)\s*가\s*[봤본보]|^[^.!?,，。]{0,10}?가\s*본\s*적\s*(?:이|은|도)?\s*없|^[^，。！？]{0,4}(?:没(?:有)?[去看]过|还没去)"
NOT_BEEN_BEFORE = r"(?:haven'?t|have not|hasn'?t|never)\s+(?:yet\s+|ever\s+)?(?:been to|visited|seen|done)\s*(?:the\s+)?$|(?:没(?:有)?[去看]过|还没(?:有)?去过?)\s*$"
INTO_AFTER = r"^\s*(?:으로|로)\s*(?:바꿔|바꾸|교체|변경|대체|대신|가\s*[자고]|갈래|해\s*줘)"  # '1번을 섭지코지로 바꿔 줘'의 섭지코지는 바꿔 넣을 곳이다
INTO_BEFORE = r"(?:\b(?:with|for|to|by)|(?:换成|改成|换为|改为|换到|改去|换去)(?:去|爬|看|逛|玩)?)\s*(?:the\s+)?$"
# 하려다 그만두었다는 말. 넣지도 빼지도 않는다
GIVEN_UP_AFTER = (
    r"^\s*(?:은|는|도|을|를|에)?\s*(?:그냥\s*|걍\s*)?(?:접었|접기로|포기(?:했|함|하기로)|관뒀|관둠)|^\s*(?:에|를|을|도)?\s*(?:가려|갈랬|가\s*볼까|갈까|넣으려|넣을까|보려|가고\s*싶었|넣어\s*달라)\S{0,6}\s*[^.!?]{0,26}?(?:포기|접었|접기로|관두|관뒀|관둠|말았|말래|패스|안\s*가기로|못\s*가|못\s*갔|됐(?:어|습|네|고))"
    r"|^[^?？]{0,60}?(?:그건|그거는?|거긴|거기는)\s*(?:그냥\s*)?(?:취소|빼|됐|패스|없던)|^[^?？]{0,30}(?:那个|这个)(?:还是)?(?:算了|不去了|取消)|^[^.!?]{0,60}\b(?:nvm|never ?mind|forget it|scrap that|scratch that)\b|^[^。！？]{0,24}(?:当我没说|当我没讲|作罢|还是算了|，算了|,算了)"
)
UNREMOVE = r"^\s*(?:은|는|을|를|도)?\s*(?:빼|뺄|제외하|취소하)\S{0,3}\s*(?:달라\s*)?(?:달라고\s*)?(?:고\s*)?(?:하려다|할까\s*하다|하다가|려다|려고\s*했)|^\s*(?:은|는|을|를)?\s*뺄까\s*(?:했|하다)"  # '빼 달라 하려다가 놔두기로 했어'

# 지역이나 동네를 빼 달라는 말
AREA_NO_AFTER = r"^\s*(?:쪽|지역|지방|권)?\s*(?:은|는|이|가|을|를|도|엔|에는|에|으로는|까지는)?\s*(?:말고|빼|제외|싫|별로|패스|피하|피해|안\s*(?:갈|가(?!\s*[봤본보]))|가지\s*(?:말|않|마)|가기\s*싫|가고\s*싶지\s*않|(?:너무\s*)?멀|질렸|질려|지겨|관심\s*없)|^\s*(?:쪽|지역)?\s*(?:은|는|엔|에는|에)?\s*[^.!?,，。]{0,10}?(?:다녀왔|다녀\s*온|(?<!안 )(?<!못 )가\s*봤(?!으면)|갔다\s*왔|갔었|갔으니|갔어(?!야)|돌았(?!으면))|^\s*(?:coast|side|part)?\s*(?:(?:is|are|was|seems)\s+)?(?:too far|far away|not for (?:me|us)|boring|yesterday|already|out\b)|^[^，。！？]{0,3}(?:太远|不去|不要|就算了|算了|除外|以外|不行|(?<!没)去过|(?<!没有)去过|已经去|昨天)|^[^，。！？]{0,6}(?:逛[烂完过]|玩过|去过了)"
AREA_NO_BEFORE = r"(?:(?:anywhere|anything|everywhere|everything|somewhere)\s+but|other than|apart from|besides|avoid|skip|except(?: for)?|\bnot|\bno|without|leave out|remove|drop|(?:don'?t|do not|didn'?t) want to (?:go to|see|visit|go)|(?<!haven't )(?<!never )been to|\bdid|\bdone|visited|seen|saw|tired of|instead of|rather than|不要去?|不想去|(?<!还)不去|别去|避开|除了|(?<!没)(?<!没有)去过|逛过)\s*(?:the\s+)?$"
AREA_LATER = r"^\s*(?:쪽|지역)?\s*(?:은|는)\s*(?:내일|모레|나중에|다음에|다음\s*날|다른\s*날)\s*(?:에\s*)?(?:갈|가(?!려|고\s*싶)|볼|보)|^\s*(?:coast|side)?\s*(?:tomorrow|another day|next time|some other day)\s*[.!]?\s*$|^[^，。！？]{0,2}(?:明天|后天|下次|改天)(?:再)?去"
STOP_LATER = r"^\s*(?:은|는|을|를)?\s*(?:내일|모레|다음\s*날|다른\s*날)\s*(?:에\s*|로\s*)?(?:갈|가(?!려|고\s*싶)|볼|보(?!여)|미루|미뤄|넘겨)|^\s*(?:tomorrow|another day|next time|some other day)\b|^[^，。！？]{0,2}(?:明天|后天|下次|改天)(?:再)?(?:去|看)"  # '서쪽은 내일 갈 거야'
NOT_TODAY = r"^\s*(?:은|는)\s*(?:내일|모레|다음\s*날|다른\s*날|다음에|나중에)\s*(?:에\s*|로\s*)?(?:갈|가(?!려|고\s*싶)|볼|보(?!여)|미루|미뤄|넘겨)|^\s*(?:is |can wait (?:for|until) )?(?:tomorrow|another day|next time|some other day)\s*(?:[.!,]|$)|^(?:明天|后天|下次|改天)(?:再)?(?:去|看)"  # 일정에 없는 곳을 두고 한 '우도는 내일 갈 거야'
# 순서와 머무는 시간
SPOT_AFTER = {"last": r"^\s*(?:은|는|을|를)?\s*(?:제일|가장|맨)?\s*(?:마지막|끝|나중)(?:에|으로)(?!\s*있)|^\s*(?:last|at the (?:very )?end)\b|^\s*(?:放|排|留)(?:到|在)最后|^\s*(?:能不能|可不可以|能|可以|想|要)?\s*最后(?:再)?(?:去|看)", "first": r"^\s*(?:부터\s*(?:가|보|들|갈|볼)|(?:은|는|을|를)?\s*(?:제일|가장|맨)?\s*(?:먼저|처음에|첫\s*번째로)(?!\s*들렀))|^\s*first\b|^\s*(?:放|排)(?:到|在)(?:最前|第一)|^\s*(?:能不能|可不可以|能|可以|想|要)?\s*(?:最先|先|第一个)(?:去|看)"}
DOABLE = r"수\s*있|(?:도|면)\s*(?:돼|되|될|괜찮)|\b(?:can|could|may|shall|should) (?:we|i|you)\b|能|可以|可不可以"  # '우도 먼저 갈 수 있을까?'. 물음 꼴이지만 부탁이다
SPOT_BEFORE = {"last": r"(?:마지막(?:에|으로|엔|에는)|맨\s*[끝뒤]에|\b(?:finish|end|ending|finishing) (?:with|at)|最后(?:再)?(?:去|看|安排)?)\s*(?:the\s+)?$", "first": r"(?:(?:제일|가장|맨)\s*(?:먼저|처음에?)|(?<![가-힣])먼저|\b(?:start|begin|starting) with|先(?:去|看)|第一个去)\s*(?:the\s+)?$"}
MEAL_SIDE = r"^\s*(?:은|는|을|를)?\s*(?:점심|저녁)\s*(?:식사\s*|밥\s*)?(?:먹기\s*|하기\s*|먹은\s*|먹고\s*)?(?:전에|전|후에|후|뒤에|뒤|나서|다음에?)|^\s*(?:right )?(?:before|after) (?:having |we have |eating )?(?:lunch|dinner)\b|^\s*(?:在|放在|放到|排在)?(?:午饭|午餐|晚饭|晚餐)(?:之?前|之?后)"
MEAL_SIDE_BEFORE = r"(?:점심|저녁)\s*(?:식사\s*|밥\s*)?(?:먹기\s*|하기\s*|먹은\s*|먹고\s*)?(?:전에|후에|뒤에|나서|다음에?)\s*$|\b(?:before|after) (?:lunch|dinner),?\s*(?:(?:let'?s |we (?:want to |can )?)?(?:go to|see|visit|do)\s*)?(?:the\s*)?$|(?:午饭|午餐|晚饭|晚餐)(?:之?前|之?后)[^，。]{0,3}$"
STAY_MORE = r"^\s*(?:에서|에|은|는|을|를)?\s*(?:좀\s*|조금\s*)?(?:더\s*(?:오래|있|머물|보|길게|느긋|천천히|놀)|오래\s*(?:있|머물|보|놀)|(?:느긋|천천히|여유)[^.!?,]{0,4}\s*(?:보|있|둘러))|^\s*(?:for\s+)?(?:a (?:bit|little|while) )?longer\b|^[^，。！？]{0,2}(?:多|再)(?:待|玩|留|看)(?:一?会|久|一下|点)?"
STAY_MORE_BEFORE = r"(?:\b(?:stay|spend|be)\s+(?:(?:a (?:bit|little|while)|much)\s+)?(?:longer|more time)\s*(?:at|in)|\bmore time (?:at|in|on)|\blonger (?:at|in|on))\s*(?:the\s+)?$"
STAY_LESS = r"^\s*(?:에서|에|은|는|을|를)?\s*(?:짧게|잠깐만|조금만|금방|덜)\s*(?:있|보|둘러|들르|머물|만)|^\s*(?:for\s+)?(?:a )?shorter\b|^[^，。！？]{0,2}少(?:待|玩|留|看)"
STAY_LESS_BEFORE = r"\b(?:less time (?:at|in)|shorter (?:at|in|stop at)|quick (?:stop|visit|look) (?:at|to|in))\s*(?:the\s+)?$"
ADD_AFTER = r"^\s*(?:은|는|을|를|도|에|에도|에는|부터|이랑|랑|하고|와|과|이?나)?\s*(?:꼭\s*|또\s*|먼저\s*|잠깐\s*|한\s*번\s*)*(?:넣|추가|포함|들르|들러|들렀|가고\s*싶|가\s*보고|가볼|가자|갈래|보고\s*싶|방문)|^\s*(?:is|are) (?:a )?must"
ADD_BEFORE = r"(?:add|include|visit(?:ing)?|want to (?:see|go to|visit|do)|go(?:ing)? to|\b(?:can|could) (?:we|i|you) (?:do|see|try|add|include|fit in)|see|stop (?:by|at)|squeez(?:e|ing) in|fit(?:ting)? in|let'?s (?:do|see|try)|加上|加入|想去|想换(?:成|到)?|换(?:成|到|去)|要去|想看|增加|添加|包括|去)\s*(?:the\s+)?$"
ADD_ANY = r"넣어|넣을|추가|들렀다|들러|끼워|\b(?:add|include|squeez(?:e|ing)|fit(?:ting)?)\b|塞进|加进|加上|放进|顺路"
PAST_AFTER = r"^[^!?]{0,14}?\b(?:been to|seen|done) (?:about |like |around )?(?:\w+ ){1,2}(?:this|already|before)|^\s*(?:은|는|엔|에는|에|도|을|를)?\s*(?:[^.!?,，。]{0,3}(?:어제|저번|지난|작년|재작년|예전|전에)[^.!?,，。]{0,20}?|[^.!?,，。]{0,10}?)(?:다녀왔|다녀\s*온|가\s*봤(?!으면)|갔다\s*왔|갔었|갔어(?!야)|봤(?!으면)(?:어|거|는|고|습|으니|지|네|잖|던)|본\s*적|돌았(?!으면))|^[^。！？]{0,8}(?:去过|看腻|腻了|逛过|玩过|看过)|^\s*(?:last (?:time|year|trip)|yesterday|already)"
PAST_BEFORE = r"(?:\bbeen to (?:about |like |around |at least )?|\b(?:loved|enjoyed)|어제|저번에?|지난번에?|작년에?|예전에|last (?:time|year|trip),?|yesterday|(?:already|have|we'?ve|i'?ve) (?:been to|did|done|saw|seen|visited)|(?:we|i|me) (?:did|saw|visited|went to|climbed|hiked|toured|explored)|上次|昨天|去年)[^.!?,，。]{0,10}$"
SIMILAR = r"그런\s*(?:분위기|느낌|곳|데|스타일)|비슷한|^\s*같은\s*(?:곳|데|분위기|느낌)|\b(?:similar|something like|like that|same vibe)\b|那样|类似|差不多的"
NEAR_AFTER = r"^\s*(?:바로\s*)?(?:옆|근처|주변|가까이)|^\s*(?:的)?(?:隔壁|旁边|附近)|^\s*(?:area|nearby)"
BLACK_PORK = r"흑\s*돼지|\bblack pork\b|黑猪"
NEAR_BEFORE = r"(?:\bnear|\bnext to|\bclose to|\baround)\s*(?:the\s+)?$"
FIRST_THEN = r"^\s*(?:에서|에)\s*[^.!?]{2,30}(?:보고|먹고|먹으면|끝나면)[^!?]{0,24}(?:그때|그\s*(?:다음|뒤|후)|이후)\s*(?:부터|에)"
SWAP = r"자리에|\bin (?:that|its|this) (?:slot|place)\b|바꿔|바꾸|교체|(?:다른|딴)\s*(?:곳|데|걸|거|장소|식당|집|음식점|밥집)|대신|\b(?:swap|replace|change(?! of plans?\b)|instead|switch)\b|(?:somewhere|something) else|a different (?:one|place|spot|rest\w+)|换成|换掉|换个|换一|替换|改成|改去|改到"
SWAP_PAIR = r"(?:그|이)\s*(?:시간|자리|대신)에|자리에|\bin (?:that|its|this) (?:slot|place|time)\b|那个(?:时间|位置)|대신|바꿔|바꾸|말고|replace|swap|instead|rather than|换|代替|改成|改去|改到"
# 일정에 하나뿐일 때 이름 대신 부르는 말
AROUND = r"^\s*(?:쪽|근처|주변)\s*(?:을|를)?\s*(?:둘러|구경|돌아)|^\s*(?:的)?(?:附近|周边|周围|一带)\s*(?:玩|逛|走走|转|看|吃|待|找|有)"  # 출발지가 아니라 둘러볼 곳
EAT_ASK = (  # 먹을 곳만 묻는 말
    r"(?:맛집|식당|음식점|밥집|먹을\s*(?:만한\s*)?(?:데|곳))[^.!?]{0,14}(?:추천|알려|어디|있(?:어|나|을까|니)|좋)|(?:추천|괜찮은|좋은|유명한)\s*(?:할\s*만한\s*)?(?:맛집|식당|음식점|밥집)"
    r"|\b(?:recommend|suggest|where|any|good|best|find)\b[^.!?]{0,24}\b(?:restaurants?|to eat|food|places? to eat|eateries)\b"
    r"|(?:餐厅|餐馆|饭店|美食|吃饭的地方|好吃的)[^。]{0,6}(?:推荐|哪|有)|(?:推荐|哪里有|附近有)[^。]{0,8}(?:餐厅|餐馆|饭店|美食|好吃的|吃饭的地方)"
)
RESTAURANT_ASK = r"추천|알려|찾아|맛집|어디|\b(?:recommend|suggest|where)\b|推荐|哪"
FOOD_INTO_AFTER = r"^\s*(?:구이|요리|전문)?\s*(?:집|식당|음식점|맛집)?\s*(?:으로|로)\s*(?:좀\s*)?(?:바꿔|바꾸|바꿀|교체|변경)"  # '식당을 흑돼지집으로 바꿔 줘'
FOOD_INTO_BEFORE = r"\b(?:change|swap|switch|replace)\b[^.!?]{0,40}\b(?:to|for|with)\s+(?:\w+\s+){0,2}$|(?:换成|改成|换为|改为|改吃|换到)(?:一?[家个顿])?$"
MEAL_CHANGE = r"(?:으로|로)\s*(?:추천|부탁|해|할|하|먹|가|바꿔|바꾸|정|넣)|换成|改成|改吃|\b(?:instead|change|switch)\b"
MEAL_SWAP = r"바꿔|바꿀|换成|改成|改吃|\b(?:instead|change|switch|swap)\b"
DISLIKED_KIND = {"museum": "museum", "gallery": "museum", "market": "shopping", "beach": "sea", "oreum": "hiking"}
GENERIC = {
    "aquarium": r"수족관|아쿠아리움|\bac?quariums?\b|水族馆", "museum": r"박물관|\bmuseum\b|博物馆", "gallery": r"미술관|갤러리|\b(?:art )?gallery\b|美术馆",
    "market": r"시장|\bmarket\b|市场", "cave": r"동굴|\bcave\b|洞窟", "waterfall": r"폭포|\b(?:waterfall|falls)\b|瀑布", "beach": r"해수욕장|해변|\bbeach\b|海滩|海边",
    "oreum": r"오름|\boreum\b", "garden": r"식물원|정원|\bgarden\b|植物园|花园", "forest": r"숲|\bforest\b|森林", "theme-park": r"테마파크|놀이공원|\btheme park\b|主题公园",
    "island": r"(?:(?<=longer on )|(?<=more time on ))the island\b|섬(?=에서\s*(?:좀\s*|조금\s*)?(?:더|오래))|岛上(?=[^，。]{0,3}(?:多|再)(?:待|玩|留))",
}
# '폭포 하나 더 넣어 줘'처럼 이름은 대지 않고 어떤 곳인지만 밝혀 더 가고 싶다는 말. 장소의 종류나 취향마다 부르는 말이다
KIND = GENERIC | {
    "sea": r"바다|바닷가|해안(?:가|도로)?|\b(?:seaside|coast|sea|ocean) ?(?:view|spot|walk|stop)?\b|海(?!鲜|女|苔)", "cafe": r"카페|찻집|커피숍|\b(?:cafe|café|coffee shop|tea house)\b|咖啡[店馆厅]?|茶馆",
    "media-art": r"미디어\s*아트|\bmedia art\b|媒体艺术", "art": r"전시(?:관|회)?|\bexhibition\b|展览|展馆", "heritage": r"유적지?|\bhistoric(?:al)? site\b|古迹|遗址", "park": r"공원|\bpark\b|公园",
}
ONE_MORE = (
    r"(?:{k})\s*(?:쪽|구경|(?:같은|있는|갈\s*만한|볼\s*만한)\s*(?:곳|데))?\s*(?:(?:도|을|를|은|는|이나|나)?\s*(?:(?:하나|한\s*(?:곳|군데|개))(?:만|쯤|정도)?\s*(?:더|추가로)?|더|추가로)|도)\s*(?:좀\s*)?(?:넣(?!지)|추가(?!하지)|끼워|들르|들러|들렀|(?<!도 )(?:가고\s*싶|가\s*보고|보고\s*싶|보러|있으면|갈\s*수|볼\s*수|가자|보자|갈래|볼래))|(?:{k})\s*(?:도|을|를)?\s*(?:하나|한\s*(?:곳|군데|개))(?:만)?\s*더\s*[.!~]*$",
    r"\b(?:one more|another|an? (?:extra|additional))\s+(?:\w+\s+)?(?:{k})|\b(?:add|include|fit in|squeeze in|fit|squeeze)\s+(?:in\s+)?(?:an?|one|some)\s+(?:\w+\s+)?(?:{k})",
    r"(?:(?:再|多|还想|也想)\S{{0,2}}(?:加|去|看|安排|来|添|逛)|加|添|增加|塞|插)(?:上|入|进)?\s*一?(?:个|家|处|座|片)?\s*(?:{k})",
)
NOT_MORE = r"(?:\b(?:don'?t|do not|no need (?:to|for)|not|without|rather not)\b[^.!?,]{0,16}|(?:别|不要|不用|不想|不必|无需)(?:再|多)?)$"  # '더 넣지 마'
FOR_ONE = r"(?:{k})\s*(?:하나|한\s*(?:곳|군데))?\s*(?:으로|로)|\b(?:for|with|to)\s+(?:an?|another|one)\s+(?:\w+\s+)?(?:{k})|(?:换成|改成|换)\s*(?:别的|另)?一?(?:个|家|处)?(?:{k})"  # 바꿔 달라면서 어떤 곳으로 바꿀지 밝힌 말


MEAL_WORDS = r"식당|음식점|밥집|맛집(?=[^.!?]{0,8}(?:바꿔|빼|다른|딴))|中午(?:那|的)(?:家|间|顿|个)|吃饭(?:那|的)(?:站|家|间|个)?(?:地方)?|(?:다른|딴)\s*(?:데|곳)(?:에서|서)?\s*먹|\beat(?:ing)? (?:somewhere|something) else\b|\bresta?u?r\w{0,4}nt\b|\b(?:lunch|dinner) (?:place|spot|stop)\b|餐厅|(?<!在)饭店|(?<!在)饭馆"
ELSE_BEFORE = r"(?:다른|딴|새로운|\banother|\b(?:a )?different|别的|其他|其它|换(?:一?[家个])?)\s*"  # '다른 식당으로'의 식당은 지금 식당이 아니라 바꿔 넣을 곳이다
ELSE_AFTER = r"^\s*(?:의\s*)?자리에|^[^.!?。！？]{0,12}?(?:(?:다른|딴)\s*(?:곳|데|걸|거|것|장소|식당|집|메뉴|음식점)|대신|바꿔|바꾸)|^[^.!?。！？]{0,20}?(?:somewhere else|something else|another|instead|换)"
NTH = {"첫": 0, "첫째": 0, "둘째": 1, "셋째": 2, "넷째": 3, "1": 0, "두": 1, "2": 1, "세": 2, "3": 2, "네": 3, "4": 3, "다섯": 4, "5": 4, "여섯": 5, "6": 5, "一": 0, "二": 1, "两": 1, "三": 2, "四": 3, "五": 4, "六": 5,
       "first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3, "fifth": 4, "5th": 4, "sixth": 5, "6th": 5, "last": -1, "final": -1}
_NTH_EN = r"first|second|third|fourth|fifth|sixth|last|final|[1-6](?:st|nd|rd|th)"
_STOPS_EN = r"(?:stops?|places?|ones?|visits?|spots?)\b"
# 순서로 가리킨 방문. 첫 묶음이 NTH의 낱말이고, 없으면 마지막 방문이다
ORDINAL = [
    r"(첫째|둘째|셋째|넷째)\s*(?:일정|장소|곳|거|것|코스)(?=\s|은|는|이|가|을|를|도|만|랑|하고|에|로|,|$)|(첫|두|세|네|다섯|여섯)\s*번째(?!\s*(?:방문|여행|제주))(?:\s*(?:일정|장소|거|것|꺼|곳|데)(?=\s|은|는|이|가|을|를|도|만|랑|하고|와|과|로|,|$))?|(?<![\d.])([1-6])\s*(?:번째|번)(?!\s*(?:출구|버스|국도|도로|방문|이나|만\s*(?:더|가)))|(첫)\s*(?:일정|장소|곳|방문지)|(?<![\d.])([1-6])(?=\s*(?:,|이랑|랑|하고|와|과)\s*[1-6]\s*번)",
    rf"\b({_NTH_EN})\b(?:\s*{_STOPS_EN}|(?=(?:\s*(?:,|and|&|or)\s*(?:the\s+)?(?:{_NTH_EN}))+\s*{_STOPS_EN}))|\b(?:stop|number|no\.?)\s*#?\s*([1-6])\b(?!\s*(?:won|people|pm|am))",
    r"第([一二三四五六1-6])(?:个|站|处|家)?(?=(?:和|、|跟|与)第)|第([一二三四五六1-6])(?:个|站|处|家)",
    r"(?:맨\s*)?마지막에\s*(?:있는|가는|갈|들르는|들를)\s*(?:일정|장소|곳|거|것|데)|(?:맨\s*)?마지막\s*(?:일정|장소|곳|코스|방문지?|거|것|꺼|데)?(?!\s*(?:날|비행|배(?![가-힣])|입장|회|버스|주문|타임|공연|시간|시각|매표|으로|에|두|세|[23]))|맨\s*[끝뒤](?:에\s*있는\s*)?(?:\s*(?:거|것|꺼|곳|데))?(?!\s*에)|最后(?:一个|一站|一处|那(?:个|一?站|一?处))",
    r"((?:맨|제일|가장)\s*처음)\s*(?:에\s*)?(?:가는|갈|들르는|있는)?\s*(?:데|곳|거|것|장소)(?=[는은를을만가이]|\s|$)",
]
MANY = {"두": 2, "세": 3, "2": 2, "3": 3, "two": 2, "three": 3, "两": 2, "三": 3}
FIRST_FEW = r"(?:처음|앞(?:의|에)?|첫)\s*([두세23])\s*(?:개|곳|군데)|\bfirst (two|three|2|3)\b|前([两三23])(?:个|站|处)"
LAST_FEW = r"(?:마지막|뒤(?:의|에)?|끝(?:의|에)?)\s*([두세23])\s*(?:개|곳|군데)|\blast (two|three|2|3)\b|最后([两三23])(?:个|站|处)"
REORDER = r"순서|차례|\border\b|顺序|对调|调换"
THERE = r"거기|거긴|거길|그곳|그\s*(?:식당|장소|박물관|데)|(?<!is )(?<!are )(?<!was )\bthere\b(?! (?:is|are|was|any|a)\b)|\bthat (?:place|one|museum|restaurant)\b|那里|那儿|那个地方|那家"
_YES = r"(?:(?:응|네|예|그래|좋아요?|오케이|ok|okay|yes|yeah|sure|great|好的?|行|那就)[요.,!，。 ]*)*"
BARE_ADD = rf"^\s*{_YES}(?:그럼\s*|그러면\s*)?(?:그거|그걸|그것|이거|그\s*장소)?\s*(?:도|을|를|로)?\s*(?:다시\s*)?(?:넣어|추가해|가\s*보자|가자|갈래)|\b(?:add|include) (?:it|that|this)\b|\bput (?:it|that) (?:in|back)\b|\blet'?s (?:do (?:that|it)|go (?:for it|there))\b|^\s*{_YES}(?:把它|它)?(?:加上(?![一-鿿]{{2}})|加进去|就去那)"
BARE_REMOVE = r"^\s*(?:아니\s*|그럼\s*)?(?:그거|그걸|그건|그것|이거|이건)\s*(?:은|는|을|를)?\s*(?:빼|말고|삭제|없애)|^\s*(?:빼|삭제해|없애)\s*(?:줘|주세요)\s*[.!~]*$|\b(?:remove|drop|skip|delete) (?:it|that|this)\b|\btake (?:it|that) out\b|把(?:它|那个|这个)(?:去掉|删掉|删除|取消)|^\s*(?:去掉|删掉)(?:吧|它)?[。！]?\s*$"
PUT_BACK = r"(?:방금|아까|금방)?\s*뺀\s*(?:거|것|걸|곳|데)|다시\s*넣어|\bput (?:it|that|them) back\b|\badd (?:it|that) (?:back|again)\b|加回来|再加回"  # '방금 뺀 거 다시 넣어 줘'
ABOUT_IT = r"\b(?:is|was|does|how (?:much|long|far|late) (?:is|does)|what(?:'s| is)) (?:it|that)\b|^\s*(?:그건|그거|거긴|거기는?|이건)\s|^\s*(?:몇\s*시까지|언제까지|얼마(?:야|예요|에요|인가요)?|입장료|주차)|^\s*(?:它|那(?:个|里|儿)|几点|多少钱|门票)"
RIGHT_HERE = r"여기(?:서|에서|에)?(?=\s*(?:좀\s*|조금\s*)?(?:더|오래|\S{1,3}\s*(?:시간|분)\s*더))|\bhere\b(?= (?:for |a )?(?:\w+ )?(?:longer|more|another))|(?<=longer )here\b|(?<=more )here\b|(?:在)?这(?:里|儿)(?=(?:再|多)(?:待|玩|留|看|呆))"  # 지금 있는 곳
OF_PLAN = r"(?:보낼|가\s*볼|들를|들릴)\s*만한|일정|코스|여행|전부|모두|총|합(?:쳐|계)|다\s*(?:해서|합)|\b(?:in total|total|altogether|the (?:day|trip|plan|itinerary|course|tour)|whole)\b|行程|一共|总共|全部|总"  # 한 곳이 아니라 일정 전체를 묻는 말
OTHER_MEAL_AFTER = r"^\s*(?:집|식당|음식점|밥집|장소|메뉴|먹을\s*거)?\s*(?:은|는|을|를|도)?\s*(?:좀\s*)?(?:먹을\s*(?:데|곳)\s*)?(?:을|를|은)?\s*(?:다른|딴|바꿔|바꾸|교체|변경)|^[^.!?,]{0,12}\b(?:somewhere else|something else|elsewhere|place instead)\b|^\s*(?:place|spot|restaurant|stop)?\s*(?:to )?(?:be )?(?:changed|swapped|different)\b|^[^，。]{0,3}(?:换|改)(?!成|到|在)"
OTHER_MEAL_BEFORE = r"(?:다른|딴|새로운)\s*$|\b(?:different|another)\s+(?:place for |restaurant for |spot for )?$|\b(?:change|swap|switch|replace)\s+(?:the |our |my )?$|换(?:一?[个家顿])?\s*$"
UNDO = (
    r"되돌려|되돌리|원래대로|원래\s*일정|(?:아까|방금|이전|직전)\s*(?:일정|대로|걸로|것으로|거로)|\bundo\b|\brevert\b|(?:go )?back to the (?:previous|last|old) (?:plan|itinerary|one|version)|撤销|恢复(?:之前|原来|刚才)|(?:之前|刚才|原来)的(?:行程|安排|计划)"
    r"|(?:아까|방금|이전|직전|전에|먼저|처음|첫\s*(?:번째)?|원래)\s*(?:그\s*)?(?:일정|코스|거|게|것|걸|안|계획|루트)[^.!?,]{0,4}\s*(?:더\s*)?(?:좋|낫|나아|나은|나았|돌아|돌려|할래|할게|하자|갈래|해\s*줘)|^\s*(?:방금\s*(?:거|건|것)?\s*)?취소(?:해\s*(?:줘|주세요))?[\s.!~]*$"
    r"|^\s*cancel(?: (?:that|it))?[\s.!]*$|^\s*(?:oh,?\s+|no,?\s+|actually,?\s+)?never ?mind\s*[.!]*\s*$|(?:back|return) to the (?:first|original|earlier|previous|last|old)\b(?! (?:stop|place|day|hotel))|\bthe (?:first|previous|earlier|original|last) (?:one|plan|course|itinerary)(?: was| is)? (?:better|nicer)|prefer(?:red)? the (?:first|previous|earlier|original)\b|bring back the (?:first|previous|earlier|original)\b"
    r"|还是(?:刚才|之前|第一个|原来|前面)|返回上|回到(?:之前|刚才|原来|上一|第一)(?![^，。]{0,4}(?:酒店|地方|住))|^\s*取消[。！\s]*$"
)
FRESH = r"推倒重来|重来吧|처음부터|새로\s*시작|리셋|다\s*엎|start over|from scratch|(?:scrap|forget|ditch|bin) (?:all|everything|this|the whole)|重新开始|从头|推翻"  # 조건까지 모두 잊고 새로
RATHER = r"말고|대신|\b(?:instead|rather)\b|不要|不想|而不是|换成"  # '노을 말고 숲이 좋겠어'
OTHER_THAN = r"\b(?:something|anything|somewhere|anywhere|places?) (?:other than|but|except|besides)\s+(?:the |a |an |more )?(\w+?)(e?s)?\b"  # 'something other than waterfalls'
REPLAN = r"다시\s*(?:짜|세워|만들)|새로\s*(?:짜|만들)|\bnew (?:plan|itinerary)\b|重新(?:安排|规划|排)|另外(?:再)?(?:给|排|安排|做|弄)|再(?:给我)?排一个"  # 조건은 지키고 일정만 다시
SAME_TRIP = r"(?:이|지금|그|같은|똑같은)\s*(?:일정|코스|계획)|(?:이|그)대로|똑같이|\b(?:plan|do|make|schedule) (?:it|this|that|the same)\b|\bsame (?:plan|itinerary|course|trip|thing)\b|\binstead\b|(?:这个|同样的?|一样的?)(?:行程|安排|路线|计划)|照(?:这个|原|旧)|原样"  # 지금 일정을 다른 날로 옮기는 말
SHOW_PLAN = r"일정(?:표)?\s*(?:을|를|좀)?\s*(?:다시\s*|한\s*번\s*(?:더\s*)?)*(?:보여|알려|말해|요약|정리|설명)|일정(?:이|은)?\s*(?:뭐|어떻게|어떤)|(?:show|tell|give|read) me (?:the |our |my )?(?:whole |full )?(?:plan|itinerary|schedule)|what(?:'s| is| does) (?:the|our|my|today'?s) (?:plan|itinerary|schedule)|行程(?:是什么|是怎么|怎么安排|给我看|说一下|有哪些|再?看)|(?:看看?|给我看)(?:一下)?(?:我们?的?|当前的?|现在的?)?行程"
OTHER = r"다른\s*(?:코스|일정|루트|계획)|another (?:plan|course|route|itinerary)|different (?:plan|course|route|itinerary)|换(?:一?[个条]|条)?(?:路线|行程|计划)|别的(?:路线|行程)"
OTHER_IF_ALONE = r"(?:코스|일정|루트|계획|동선)\s*(?:을|를|좀|이|은)?\s*(?:바꿔|다른\s*(?:걸|거|것)|별로|마음에\s*안|맘에\s*안)|change the (?:course|plan|route|itinerary)\s*[.!]?\s*$|(?:don'?t|do not) (?:really )?like (?:this|the) (?:plan|course|route|itinerary)|(?:这个)?(?:行程|路线)(?:不好|不行|不喜欢)|不喜欢(?:这个)?(?:行程|路线)|(?:여기|이런\s*(?:데|곳|거)|이거|이것|이건)(?:들)?\s*(?:말고|빼고)\s*(?:좀\s*)?(?:다른|딴)\s*(?:데|곳|거|걸|것|장소)|\bsomewhere else\b|换(?:个|些|几个)?(?:别的)?地方|不想去这(?:些|里|几个)"  # 달리 바꿀 말이 없을 때만 다른 코스로
FOCUS = r"위주로|중심으로|(?<![가-힣]좀)(?<![가-힣]금)(?<!잠깐)(?<!하나)(?<!좀)(?<!번)만\s*(?:보|볼|돌|둘러|구경|다니)|\bfocus(?:ed|ing)?\b|\bmostly\b|\b(?:only|just) (?:want|see|the)\b|以[^，。]{1,12}为主|主要(?:看|想)|只(?:想)?(?:看|逛|去)"  # 다른 취향은 접어 두라는 말
WHY_THESE = r"왜\s*(?:이렇게|여기|이곳|이\s*(?:장소|일정|코스|곳))|(?:추천|고른|짠)\s*(?:이유|까닭)|\bwhy (?:these|this|did you (?:pick|choose|recommend|plan))\b|为什么(?:推荐|选|这样|这么)"  # 지금 일정을 이렇게 짠 까닭을 묻는 말
ASK = (
    r"\?|？|(?:갈|할|볼)까\s*(?:말까|하는데)|얼마(?:나|예|에|인|\s*(?:해|하|걸|드))|몇\s*(?:시|분|개|명|살)[^.!?]{0,8}(?:까지|부터|에|예|이|인|있)?[^.!?]{0,6}(?:요|야|나|지|까)\s*$|왜\s|무엇|뭐(?:야|예요|에요|지\s*$)|어때|어떤가|있(?:나요|을까|니\s*$|냐)|되(?:나요|나\s*$|니\s*$)|될까|됩니까|(?:은|는|ㄴ|할|한|인|운)지(?:요|도|\s*(?:궁금|알|모르))|까요\s*$|나요\s*$|알려\s*(?:줘|주)|궁금|설명|어디가\s*(?:더|나)"
    r"|(?:^|[.!?,]\s*|\b(?:and|so|but|also|btw|hi|hey|hello|ok|just wondering)\s*,?\s*)(?:how (?:much|long|far|many|do|is|are|about)|what(?:'s| is| time| are| do)|where(?:'s| is| are| can| do)|when (?:is|are|do|does|can)|why|which|is (?:it|there|the)|are (?:there|the|they)|do (?:i|we|they|you|the|cafes|places|people|\w+s)|does|did (?:i|you)|can i\b|will (?:it|the|there)|would (?:it|the)|should (?:i|we))\b|\bor should (?:we|i)\b|(?:^|[.!?]\s*)is \d|\btell me about\b"
    r"|多少|几点|哪(?:里|个|儿|家|种|边)|为什么|为啥|什么时候|怎么(?:去|走|样|办|买|坐)|可以吗|能不能|有没有|是不是|要不要|吗(?:$|[，。！\s])|呢\s*$|介绍"
)
PLEASE = r"(?:면|도)\s*안\s*(?:될까|되나|돼요?\s*\?|되겠)|[가-힣]자(?=[\s.!~ㅋㅎ]*$)|ㄱㄴ|가능할까|\b(?:could|shall) we\b|\bis (?:it )?possible\b|\bcan (?:we|i|you) (?:add|swap|drop|skip|change)\b|(?:换|加|排|去|改|安排)[^，。！？]{0,12}(?:可以|行|好)吗|(?:能不能|可不可以|可以)[^，。！？]{0,3}(?:换(?!钱|外币|外汇|韩币|韩元|人民币|美元)|加|排|改|去掉|安排)|(?:짜|추천(?:해)?|넣어|빼|바꿔|고쳐|맞춰|찾아|찾아봐|잡아|채워|미뤄|밀어|늘려|줄여|끼워|나눠|정해|해|붙여|(?<!들여)보내|골라|추려|만들어|부탁)\s*(?:줘|주(?:세요|실|시|셨|라|소|십|면|죠|었)|줄래|달라|드려)|부탁(?:해|드|이|요|할)|빼죠|건너뛰|으면\s*(?:합니다|해요|좋겠)|(?<!말|만)\s*instead\?|\b(?:please|kindly|can (?:we|everything|it all) (?:do|go|have|get|see|be|start|finish|eat|try|stay|leave)|can you|could you|can (?:plan|adjust|do|make|arrange)|i'?d (?:love|like)|we'?d (?:love|like|rather)|let'?s|must let)\b|帮我(?![姐妈爸哥弟妹朋])|给我|安排一下|调(?:整)?一下|就(?:好|行)|想(?!问|知道|说)|呗|吧(?:$|[，。！])"
WISH = r"싶(?:어|습|음|네|다(?!면)|은데|구)|(?:으|았)면\s*(?:합니다|해요|좋겠)|\b(?:i|we)(?:'d| would) (?:love|like|rather)\b|\bwe want\b|\bi want\b"
MUSING = r"기분(?:이|은|도)?\s*(?:너무\s*|참\s*|정말\s*)?(?:좋|최고|짱)|\b(?:in a (?:good|great) mood|feel(?:ing)? (?:great|good|happy))\b|心情(?:很|真|特别|非常)?好|눌러앉|(?:여기|제주)(?:에서|에|도)?\s*(?:그냥\s*|걍\s*)?살(?:고\s*싶|까|았으면)|(?:집에?|서울|회사)\s*(?:돌아)?가기\s*싫|\bwish (?:i|we) (?:could|lived|didn'?t)\b|\bnever want to leave\b|不想(?:回(?:家|去)|走了|上班)"  # 부탁이 아니라 혼잣말
ANOTHER = r"하나\s*더\s*(?:짜|만들|추천)|따로\s*(?:하나|짜|만들)|새로\s*(?:하나|짜)|\b(?:a separate one|another one|one more|a new one|do us (?:a|one))\b|(?:另外|再)(?:再)?(?:给|帮)?[^，。]{0,6}(?:排|安排|做|弄|来)(?:一?(?:个|份|条))"  # 지금 일정과 따로 하나 더
SHIFT = r"미뤄|미루|옮겨|옮기|늦춰|밀어|바꿔|바꾸|변경|고쳐|맞춰|당겨|改到|改成|改为|改从|换到|推迟|延后|挪|\b(?:move|push|shift|postpone|change|switch)\b"
JUST_ASK = r"비\s*(?:도|가)?\s*(?:와|오나|올까|온대|오니|와요|올지|오나요)\s*[?？]|날씨|몇\s*시|언제|얼마나|how far|is it far|will it (?:rain|be)|(?:what|which) time|\bwhen\b|会下雨|几点|多远|远吗|多久"  # 알아보기만 하는 말
ANYWHERE = r"제주\s*(?:도)?\s*(?:전체|어디든|한\s*바퀴)|anywhere (?:in|on) jeju|whole island|around the island|环岛|全岛"
WHERE_GO = (  # 누구와 언제 가는지는 말하지 않고 갈 만한 곳만 묻는 말
    r"어디\s*(?:를\s*)?(?:가|보)(?:면|야|는\s*(?:게|것이))\s*(?:좋|돼|되|하|재미|괜찮)|어디가\s*(?:좋|괜찮|재미)|(?:갈|볼|놀)\s*만한\s*(?:곳|데)[^.!?]{0,8}(?:어디|있|뭐)|\bwhere (?:should|can|could|do|to) (?:(?:i|we|you) )?(?:go|visit)\b|\bwhat (?:is|are) (?:the |some )?(?:best|good|nice|great) (?:places?|spots?|things)\b|去哪|哪(?:里|儿)[^，。？]{0,3}(?:好|值得|可以(?:去|玩|逛|看))|有(?:什么|哪些)(?:好玩|地方|景点|可以)"
)
WHAT_TO_DO = r"어디가\s*(?:제일|가장)|뭐\s*(?:하|보)면\s*(?:좋|재미)|\bwhat else (?:is there|can|could|should)\b|\bwhat (?:should|can|could|to) (?:(?:we|i|you) )?(?:do|see|visit)\b|\b(?:which|what) (?:places?|spots?|attractions?|sights?)\b|(?:哪些|什么)(?:地方|景点)"  # WHERE_GO보다 넓다. 갈래를 물음으로 정한 뒤에 갈 곳을 찾는 말인지 볼 때만 쓴다
NO_RETURN = r"안\s*(?:돌아|들어)|돌아(?:오|가)지\s*않|don'?t (?:need to|have to|want to|bring us|take us) (?:come|go|get )?\s*back|not (?:coming|going) back|不(?:用|回|需要)[^，。]{0,3}回|不回"
PLAN = r"추천(?!했|받)|(?:뭐|머)\s*(?:하(?:죠|지|면)|할)|어디\s*(?:갈까|가지|가면\s*좋)|짜\s*(?:줘|주|봐)|하루\s*(?:부탁|보내)|부탁(?:드려|드립|드릴|해요|할게)|코스|일정|계획|루트|동선|(?:갈|볼|놀)\s*만한|\b(?:plan|itinerary|course|route|recommend|suggest|schedule)\b|推荐|安排|规划|行程|路线|计划"
NOT_FOR_US = r"^\s*(?:place|spot|restaurant|stop)?\s*(?:is|are|'s)?\s*(?:not possible|impossible|no good|won'?t work|doesn'?t work|not (?:an option|suitable|ok))\b"  # 'the lunch place is not possible for us'
PROPOSE = r"추천(?!했|받)|(?:뭐|머|뭘)\s*(?:하(?:죠|지|면)|할)|어디\s*(?:갈까|가지|가면|를?\s*갈)|짜\s*(?:줘|주|봐|야)|(?:갈|볼|놀)\s*만한|하면\s*좋|\b(?:recommend|suggest)\b|\b(?:what|where) (?:should|can|could|shall) (?:we|i)\b|推荐|安排|规划|(?:做|玩|干)什么|去哪"  # 새로 권해 달라는 말
TRIP = r"코스|일정|계획|루트|동선|\b(?:plan|itinerary|route|trip|schedule)\b|安排|规划|行程|路线|计划"
CHAT = r"^\s*(?:안녕(?:하세요)?|반가워|고마워|고맙습니다|감사(?:합니다|해요)?|ㅎㅇ|하이|hi|hello|hey|thanks?|thank you|你好|您好|哈喽|谢谢|多谢)[\s.!~?？！。]*$"
LOOKING_BACK = r"上次你[^，。]{0,4}(?:排|安排|推荐)|(?:지난번|저번)에\s*(?:짜|추천)|夸(?:到|了)|(?:다녀|갔다)\s*(?:왔|와서|오니)|다녔|좋아하셨|좋아했|재밌었|재미있었|즐거웠|흡족|\bhad a (?:great|good|lovely|wonderful)\b|\b(?:loved|enjoyed) (?:it|the|every)|玩(?:儿)?得|走了一圈|很喜欢|特别喜欢|回来了|下次(?:来)?还"  # 다녀온 뒤의 인사
THANKS = r"감사(?:합|해|드|했)|고마(?:워|웠)|고맙|\bthank(?:s| you)\b|\bcheers\b|谢谢|谢啦|谢了|多谢|感谢"
_AGAIN = r"\s*(?:다시\s*|한\s*번\s*(?:더\s*)?|좀\s*|또\s*|이거\s*|이걸\s*)*(?:말|답|알려|해|설명|바꿔|보여|들려|번역|부탁|요\b)"
SPEAK = [
    ("en", rf"영어로{_AGAIN}|^\s*(?:영어(?:로)?|english|英文|英语)\s*요?[\s.!?？。~]*$|\bin english\b|\b(?:in)?to english\b|\benglish,? please\b|(?:用|换成|翻译成|翻成|改成)英(?:文|语)"),
    ("zh", rf"중국어로{_AGAIN}|^\s*(?:중국어(?:로)?|chinese|中文|汉语)\s*요?[\s.!?？。~]*$|\bin chinese\b|\b(?:in)?to chinese\b|\bchinese,? please\b|(?:用|换成|翻译成|翻成|改成)(?:中文|汉语)"),
    ("ko", rf"한국어로{_AGAIN}|^\s*(?:한국어(?:로)?|korean|韩语|韩文)\s*요?[\s.!?？。~]*$|\bin korean\b|\b(?:in)?to korean\b|\bkorean,? please\b|(?:用|换成|翻译成|翻成|改成)韩(?:文|语)"),
]
LAST_DAY = r"체크\s*아웃|퇴실|(?:공항|비행기)[^.!?]{0,8}전에|check(?:ing)?[- ]?out|before (?:the |our |my |going to the )?(?:airport|flight)|退房|走之前|去机场(?:之)?前|上飞机(?:之)?前"  # 떠나는 날에 돌아본다는 말
SEASON = r"^\s*(?:早安|午安|晚安|早上好|下午好|晚上好|좋은\s*(?:아침|하루|저녁)|good (?:morning|afternoon|evening))|merry christmas|happy (?:new year|holidays)|메리\s*크리스마스|새해\s*복|圣诞快乐|新年快乐|元旦快乐"  # 철 인사
ABOUT_BOT = r"(?:너는?|넌|당신은?)\s*(?:도대체\s*)?누구|누구(?:세요|신가요|십니까)|\bwho are you\b|\bjokes?\b|농담|笑话|(?:깔아|설치해)\s*(?:줘서|주셔서|줬)|처음\s*(?:들어와|써|사용)\s*(?:봤|봅|보)|진짜\s*사람|사람이(?:야|에요|세요|신)|로봇이|챗봇|(?:ai|에이아이)\s*(?:야|예요|인가|세요)|(?:영어|중국어|한국어|일본어)(?:도|로)?\s*(?:돼|되|할\s*(?:수|줄)|가능)|real person|\ba bot\b|are you (?:an? )?(?:ai|human|robot|real)|(?:speak|talk in) (?:english|chinese|korean)|你是(?:机器人|真人|ai|谁)|会(?:说|讲)?(?:中文|英文|韩语|普通话|英语)"


OUTING = f"{WHERE_GO}|{WHAT_TO_DO}|{TRIP}|{PROPOSE}|{WISH}" + r"|\bwhat (?:can|could|should|to)\b[^.!?]{0,20}\b(?:do|see|visit)\b"  # 다닐 곳을 정해 달라는 말
EATING_OUT = EAT_ASK + r"|저녁(?:에|엔|에는)?\s*(?:뭐|뭘|무엇)\s*먹|\beat\b|吃什么"


def this_evening(text: str) -> bool:
    """오늘 저녁에 다닐 일정을 부탁하는 말인가. 저녁에 먹을 것이나 떠나는 비행기, 밤 날씨를 말한 것은 아니다."""
    has = lambda rx: bool(re.search(rx, text, re.I))  # noqa: E731
    return has(TONIGHT) and not has(NOT_TONIGHT) and not has(EATING_OUT) and (not has(ASK) or has(OUTING))


def half_day(text: str, going: bool, named: bool) -> int:
    """오전을 비우고 나서는 시각(분). 하루를 다 다니면 0이다. 일정이 있거나 갈 곳을 짚어 말했으면 오후만이라고 분명히 말할 때만 줄인다."""
    has = lambda rx: bool(re.search(rx, text, re.I))  # noqa: E731
    if has(ONLY_AFTERNOON) or not going and not named and has(AFTERNOON) and not has(NOT_AFTERNOON):
        return 780
    return 720 if has(MORNING_OFF) else 0


def morning_only(text: str) -> bool:
    """오전에만 둘러보겠다는 말인가."""
    return bool(re.search(ONLY_MORNING, text, re.I))


def busy_afternoon(text: str, going: bool) -> bool:
    """오후에 다른 일이 있다는 말인가. 숙소에서 쉬겠다는 말은 짜 둔 일정이 있을 때만 그렇게 본다."""
    return bool(re.search(AFTERNOON_BUSY, text, re.I) or going and re.search(AFTERNOON_REST, text, re.I)) and not re.search(ARRIVING, text, re.I)


NOT_SO = r"(?:\bnot\b|n'?t\b|\bnever\b)[^.!?,]{0,24}$|(?:不|不是|不算|不会|没|没有|会不会|是不是)$|안\s*$"
DEAR_BASE = r"호텔|숙소|펜션|리조트|비행기|항공|렌터카|렌트카|주차|물가|\b(?:hotel|flights?|airfare|rental|car|parking|airbnb|taxi)\b|酒店|民宿|机票|租车|停车|物价"  # 이 일정의 비용이 아닌 것
DEAR_OK = r"^(?:면|도)|^[^.!?。！？]{0,6}(?:\b(?:but|though)\b[^.!?]{0,14}\b(?:fine|ok(?:ay)?|worth|good)\b|괜찮|(?:可以接受|还行|没关系|值得))|^[^.!?]{0,4}지만"
DEAR_ASK = r"^\s*(?:is|are|isn'?t|will|would)\b|会不会|是不是|吗|비싼가|비쌀까"


def too_dear(text: str) -> bool:
    """지금 일정이 비싸니 줄여 달라는 말인가. '비싸지만 괜찮아'나 '호텔이 너무 비싸요'는 아니다."""
    if re.search(DEAR_BASE, text, re.I):
        return False
    for m in re.finditer(TOO_DEAR, text, re.I):
        before, after = text[: m.start()], text[m.end() :]
        if re.match(r"for less", m.group(), re.I) and re.match(r" (?:people|time|persons?|days?|hours?)\b", after, re.I):
            continue
        asked = re.search(r"[?？]", text) and re.search(DEAR_ASK, text, re.I)
        if re.search(r"비싸|expensive|pric|cost?ly|贵", m.group(), re.I) and (asked or re.search(NOT_SO, before, re.I) or re.search(DEAR_OK, after, re.I)):
            continue
        return True
    return False


def too_far(text: str) -> bool:
    """가는 길이 멀다는 불평인가. '생각보다 멀지 않네'나 '너무 멀면'은 아니다."""
    for m in re.finditer(TOO_FAR, text, re.I):
        if not re.search(NOT_SO + r"|\bthought (?:it|that|this) (?:would|might) be\s*$", text[: m.start()], re.I) and not re.match(r"진|지는|면|리\s*(?:왔|갔)", text[m.end() :]):
            return True
    return False


OTHER_NOT_PLAN = r"(?:somewhere else|地方|다른\s*(?:데|곳))[^.!?。！？]{0,12}(?:\beat|\bpark|\bif\b|\byesterday|nearby|停车|吃饭|가\s*(?:봤|본))|\bpark somewhere else|\bwent somewhere else|\bif it rains\b"  # 일정을 새로 짜 달라는 말이 아니다
REMARK = r"(?:노을|일몰|석양|전망|풍경|경치)\s*(?:이|가|은|는|도)?\s*(?:너무|정말|참|진짜)?\s*(?:좋(?:네|아요|다|았)|예쁘(?:네|다)|예뻐|멋지|멋있|아름)|싶었는데[^.!?]{0,8}(?:아쉽|못)|\b(?:views?|sunsets?|scenery) (?:is|are|was|were) \w+|\bwhat an? \w+ (?:view|sunset)\b|(?:日落|夕阳|晚霞|风景)[^，。？]{0,3}(?:美|漂亮|好看)"  # 본 것을 두고 하는 감탄
KIN = (  # 같은 사람을 가리키는 말과, 그 사람을 이미 품은 말
    (r"엄마|어머니|어머님|\b(?:mom|mum|mother)\b|妈|母亲", r"부모님|\bparents\b|父母|爸妈"), (r"아빠|아버지|아버님|\b(?:dad|father)\b|爸|父亲", r"부모님|\bparents\b|父母|爸妈"),
    (r"남편|\bhusband\b|老公|丈夫", r"부부|\bcouple\b|夫妻"), (r"아내|와이프|\bwife\b|老婆|妻子", r"부부|\bcouple\b|夫妻"),
)


def known_kin(text: str, before: str) -> bool:
    """함께 간다고 한 가족이 앞의 말에 이미 있었는가. 있었으면 사람이 늘어난 것이 아니다."""
    return any(re.search(one, text, re.I) and re.search(f"{one}|{both}", before, re.I) for one, both in KIN)
