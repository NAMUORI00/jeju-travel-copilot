"""서버가 직접 쓰는 문장 조각(한국어, 영어, 중국어). 모델에게 줄 사실과, 모델 없이 답할 때의 문장에 쓴다."""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date

from .clock import hhmm
from .models import Conditions
from .sky import mood, source
from .store import REGIONS, Store

DAYS = {
    "ko": ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "zh": ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"],
}
SETTING = {
    "indoor": {"ko": "실내", "en": "indoor", "zh": "室内"},
    "outdoor": {"ko": "야외", "en": "outdoor", "zh": "户外"},
    "mixed": {"ko": "실내와 야외", "en": "indoor and outdoor", "zh": "室内外"},
}
WALKING = {
    "easy": {"ko": "걷기 편함", "en": "easy to walk around", "zh": "路好走"},
    "some": {"ko": "걷기 힘든 구간이 조금 있음", "en": "a few harder stretches", "zh": "有少量不好走的路段"},
    "hard": {"ko": "걷기 힘든 곳", "en": "hard to walk around", "zh": "不好走"},
}
INTEREST = {
    "kids": ("아이와 가기 좋은 곳", "good for children", "适合孩子"), "nature": ("자연 풍경", "natural scenery", "自然风光"), "sea": ("바다", "the sea", "大海"),
    "walk": ("산책", "a walk", "散步"), "hiking": ("오름과 등산", "hiking", "登山徒步"), "history": ("역사", "history", "历史"), "culture": ("문화", "culture", "文化"),
    "art": ("미술", "art", "艺术"), "media-art": ("미디어아트", "media art", "媒体艺术"), "science": ("과학", "science", "科学"), "animals": ("동물", "animals", "动物"),
    "plants": ("꽃과 식물", "flowers and plants", "花草植物"), "food": ("먹거리", "food", "美食"), "cafe": ("차와 카페", "tea and cafes", "茶和咖啡"), "shopping": ("시장과 쇼핑", "markets and shopping", "市场购物"),
    "photo": ("사진", "photos", "拍照"), "activity": ("몸으로 하는 체험", "hands-on activities", "动手体验"), "healing": ("조용한 휴식", "quiet rest", "安静休息"), "local-life": ("현지 분위기", "local life", "当地生活"),
}
AVOID = {
    "museum": ("박물관과 전시관", "museums and galleries", "博物馆和展馆"), "walk": ("많이 걷는 곳", "long walks", "需要多走路的地方"), "hiking": ("오름과 등산", "hiking", "登山徒步"),
    "outdoor": ("야외", "outdoor places", "户外"), "sea": ("바다", "the sea", "海边"), "shopping": ("시장과 쇼핑", "markets and shopping", "市场购物"), "activity": ("몸으로 하는 체험", "active rides", "体验项目"),
}
FOOD = {
    "pork": ("흑돼지", "black pork", "黑猪肉"), "seafood": ("해산물", "seafood", "海鲜"), "noodle": ("국수", "noodles", "面条"),
    "vegetarian": ("채식", "vegetarian food", "素食"), "chicken": ("닭고기", "chicken", "鸡肉"), "beef": ("소고기", "beef", "牛肉"),
}
MEAL = {"lunch": ("점심", "lunch", "午餐"), "dinner": ("저녁", "dinner", "晚餐")}
_IX = {"ko": 0, "en": 1, "zh": 2}

WHY = {
    "asked": ("가고 싶다고 한 곳", "you asked for it", "您点名想去"),
    "food": ("먹고 싶다고 한 메뉴", "the food you asked for", "您想吃的菜"),
    "kids_food": ("아이가 먹기 좋은 메뉴", "easy for children to eat", "适合孩子吃"),
    "rain_ok": ("비가 와도 볼 수 있음", "works in the rain", "下雨也能参观"),
    "wind_ok": ("바람이 불어도 볼 수 있음", "sheltered from the wind", "不受大风影响"),
    "before_rain": ("비가 오기 전에 야외부터", "outdoors before the rain starts", "赶在下雨前先去户外"),
    "easy_walk": ("걷기 편함", "easy to walk around", "路好走"),
    "kids": ("아이에게 맞음", "suits children", "适合孩子"),
    "near": ("앞 장소에서 가까움", "close to the previous stop", "离上一站近"),
    "popular": ("제주에 처음 오면 많이 찾는 곳", "a first-visit favourite", "初访济州的热门去处"),
}
WHY_SAY = {  # 문장 안에 넣는 꼴: (이을 때, 맺을 때, 영어, 중국어)
    "asked": ("가고 싶다고 하셨고", "가고 싶다고 하셔서", "you asked for it", "您点名想去"),
    "food": ("드시고 싶다는 음식을 내고", "드시고 싶다는 음식을 내어", "it serves the food you asked for", "有您想吃的菜"),
    "kids_food": ("아이가 먹기 좋고", "아이가 먹기 좋아", "children can eat there easily", "适合孩子吃"),
    "rain_ok": ("비가 와도 볼 수 있고", "비가 와도 볼 수 있어", "it works in the rain", "下雨也能参观"),
    "wind_ok": ("바람이 불어도 볼 수 있고", "바람이 불어도 볼 수 있어", "it is sheltered from the wind", "不受大风影响"),
    "before_rain": ("비가 오기 전에 볼 수 있고", "비가 오기 전에 볼 수 있어", "you can see it before the rain starts", "可以赶在下雨前参观"),
    "easy_walk": ("걷기 편하고", "걷기 편해", "it is easy to walk around", "路好走"),
    "kids": ("아이에게 맞고", "아이에게 맞아", "it suits children", "适合孩子"),
    "near": ("앞 장소에서 가깝고", "앞 장소에서 가까워", "it is close to the previous stop", "离上一站近"),
    "popular": ("제주에 처음 오면 많이 찾는 곳이고", "제주에 처음 오면 많이 찾는 곳이라", "first-time visitors often go there", "初访济州的人常去"),
}
WHY_NOT = {
    "closed_now": ("그 기간에는 문을 닫음", "closed during that period", "该期间闭馆"),
    "closed_weekday": ("그날은 정기 휴관일", "closed on that weekday", "当天是固定休息日"),
    "closed_monthly": ("그날은 이달의 휴무일", "closed on that day of the month", "当天是每月休息日"),
    "closed_holiday": ("명절이나 공휴일 휴관", "closed for the holiday", "节假日闭馆"),
    "user": ("빼 달라고 한 곳", "you asked to leave it out", "您要求去掉"),
    "hours": ("그 시간에는 문을 닫거나 입장이 끝남", "closed or past last admission by then", "那个时间已关门或停止入场"),
    "rain": ("비가 오면 보기 어려운 야외", "outdoors, not good in the rain", "户外景点，下雨不便参观"),
    "wind": ("바람이 강하면 위험하거나 막히는 곳", "unsafe or shut in strong wind", "大风时危险或关闭"),
    "dark": ("그 시간에는 해가 져서 어두움", "it is dark by then", "那个时间天已经黑了"),
    "indoor_only": ("실내만 원해서 뺀 야외", "outdoors, and you wanted indoor places", "您只想去室内"),
    "partly": ("실내만 원해서 뺀, 일부가 야외인 곳", "partly outdoors, and you wanted indoor places", "有一部分在户外，而您只想去室内"),
    "steps": ("걷기 힘든 곳", "hard to walk around", "不好走"),
    "avoid": ("싫다고 한 종류의 장소", "a kind of place you want to avoid", "属于您不想去的类型"),
    "kids": ("어린아이에게 맞지 않음", "not suitable for small children", "不适合小孩"),
    "budget": ("예산을 넘음", "over the budget", "超出预算"),
    "time": ("다녀올 시간이 모자람", "not enough time to get there and back", "时间不够往返"),
    "no_room": ("시간 안에 들를 틈이 없음", "no time left for it", "时间排不下"),
    "less_fit": ("조건에 더 맞는 곳이 있음", "other places fit your trip better", "有更符合要求的地方"),
    "region": ("둘러보기로 한 지역 밖", "outside the area you chose", "不在您选择的区域内"),
    "clash": ("다른 일정과 시간이 겹침", "clashes with the other stops", "与其他行程时间冲突"),
}

BECAUSE = {  # 문장 안에 넣는 꼴. 중국어는 WHY_NOT을 그대로 쓴다
    "closed_now": ("그 기간에 문을 닫아", "it is closed during that period"),
    "closed_weekday": ("그날이 정기 휴관일이라", "it is closed on that weekday"),
    "closed_monthly": ("그날이 이달의 휴무일이라", "it is closed on that day of the month"),
    "closed_holiday": ("그날 명절이나 공휴일로 쉬어", "it is closed for the holiday"),
    "user": ("빼 달라고 하셔서", "you asked to leave it out"),
    "hours": ("그 시간에는 문을 닫거나 입장이 끝나", "it is closed or past last admission by then"),
    "rain": ("비가 오면 보기 어려운 야외라", "it is outdoors and hard to enjoy in the rain"),
    "wind": ("바람이 강하면 위험하거나 막히는 곳이라", "it is unsafe or shut in strong wind"),
    "dark": ("그 시간에는 해가 져서 어두워", "it is dark by then"),
    "indoor_only": ("야외라", "it is outdoors"),
    "partly": ("일부가 야외라", "part of it is outdoors"),
    "steps": ("걷기 힘든 곳이라", "it is hard to walk around"),
    "avoid": ("피하고 싶다고 하신 종류의 장소라", "it is the kind of place you want to avoid"),
    "kids": ("어린아이에게 맞지 않아", "it does not suit small children"),
    "budget": ("예산을 넘어", "it goes over the budget"),
    "time": ("다녀올 시간이 모자라", "there is not enough time to get there and back"),
    "no_room": ("시간 안에 들를 틈이 없어", "there is no time left for it"),
    "less_fit": ("조건에 더 맞는 곳이 있어", "other places fit your trip better"),
    "region": ("둘러보기로 한 지역 밖이라", "it is outside the area you chose"),
    "clash": ("다른 일정과 시간이 겹쳐", "it clashes with the other stops"),
}
TODAY = {  # 여행하는 날이 오늘이면 '그날' 대신 쓰는 꼴
    "closed_weekday": ("오늘이 정기 휴관일이라", "it is closed today", "今天是固定休息日"),
    "closed_monthly": ("오늘이 이달의 휴무일이라", "it is closed today", "今天是每月休息日"),
    "closed_holiday": ("오늘 명절이나 공휴일로 쉬어", "it is closed today for the holiday", "今天因节假日闭馆"),
}


def pick(row: tuple[str, str, str], lang: str) -> str:
    return row[_IX[lang]]


def why(code: str, lang: str) -> str:
    if code.startswith("interest:"):
        return pick(INTEREST[code.split(":")[1]], lang)
    return pick(WHY[code], lang)


def why_not(code: str, lang: str) -> str:
    return pick(WHY_NOT[code], lang)


LEFT_OUT = {  # 먼저 알려 줄 때, 넣어 달라고 한 곳일 때, 왜 없는지 물었을 때
    "gone": ("뺐습니다", "is left out", "没有安排"), "wanted": ("넣지 못했습니다", "could not be included", "无法安排"), "absent": ("넣지 않았습니다", "is not in the itinerary", "不在当前行程中"),
}


def left_out(name: str, code: str, lang: str, kind: str = "gone", today: bool = False) -> str:
    """장소를 넣지 않은 까닭을 말하는 한 문장. today는 여행하는 날이 오늘이라는 뜻이다."""
    how = pick(LEFT_OUT[kind], lang)
    why = pick(TODAY[code] if today and code in TODAY else (*BECAUSE[code], WHY_NOT[code][2]), lang)
    return {"ko": f"{josa(name, '은', '는')} {why} {how}.", "en": f"{name} {how} because {why}.", "zh": f"{name}{how}：{why}。"}[lang]


def chosen(name: str, codes: list[str], lang: str) -> str:
    """장소를 고른 까닭을 말하는 한 문장. name에는 까닭이 같은 여러 곳을 늘어놓아도 된다."""
    rows = [WHY_SAY[c] if c in WHY_SAY else ((x := INTEREST[c.split(":")[1]]) and (f"원하신 {x[0]}에 맞고", f"원하신 {x[0]}에 맞아", f"it fits your wish for {x[1]}", f"符合您想要的{x[2]}")) for c in codes]
    if lang == "ko":
        return f"{josa(name, '은', '는')} {' '.join([*(r[0] for r in rows[:-1]), rows[-1][1]])} 골랐습니다."
    if lang == "en":
        why = listing((r[2] for r in rows), "en")
        if " and " in name or ", " in name:  # 여러 곳이면 it을 they로
            why = re.sub(r"\bit\b", "them", re.sub(r"\bit (\w+?)s\b", r"they \1", why.replace("it is ", "they are ")))
        return f"I chose {name} because {why}."
    return f"选择{name}，是因为{'，'.join(r[3] for r in rows)}。"


def listing(items: Iterable[str], lang: str) -> str:
    """이름을 늘어놓는다. 영어는 마지막 앞에 and를 넣는다."""
    items = list(items)
    if lang != "en" or len(items) < 2:
        return {"ko": ", ", "en": ", ", "zh": "、"}[lang].join(items)
    comma = "," if len(items) > 2 or any(" and " in x for x in items) else ""
    return ", ".join(items[:-1]) + f"{comma} and {items[-1]}"


def josa(word: str, with_final: str, without: str) -> str:
    """받침에 맞는 조사를 붙인다. josa('만장굴', '은', '는') -> '만장굴은'"""
    ch = word.rstrip(")]\"' ")[-1:]
    if "가" <= ch <= "힣":
        has = (ord(ch) - 0xAC00) % 28
        if with_final == "으로" and has == 8:
            has = 0
        return word + (with_final if has else without)
    return word + (with_final if ch.lower() in "lmnr0136780" else without)


STEMS = {"하": "합", "르": "릅", "되": "됩", "니": "닙", "싸": "쌉"}  # 받침 없이 끝나는 동사와 형용사


def polite(text: str) -> str:
    """'~다.'로 끝난 문장을 모두 '~니다.'로 바꾼다. 받침 없이 끝나면 정해 둔 말이 아닌 한 명사로 본다."""
    return re.sub(r"([가-힣]*)([가-힣])다\.(?=\s|$)", _polite, text)


def _polite(m: re.Match) -> str:
    head, ch = m.groups()
    final = (ord(ch) - 0xAC00) % 28
    if ch == "니" and head and (ord(head[-1]) - 0xAC00) % 28 == 17:
        return m.group(0)  # 이미 '~ㅂ니다'
    if ch == "는":
        return head + "습니다."
    if final == 4:  # 준다 -> 줍니다
        return head + chr(ord(ch) + 13) + "니다."
    if final == 8:  # 힘들다 -> 힘듭니다
        return head + chr(ord(ch) + 9) + "니다."
    if final:
        return head + ch + "습니다."
    if ch in STEMS:
        return head + STEMS[ch] + "니다."
    if ch == "크" and not head:
        return "큽니다."
    return head + ("입니다." if ch == "이" else ch + "입니다.")


def day_text(iso: str, lang: str) -> str:
    d = date.fromisoformat(iso)
    w = DAYS[lang][d.weekday()]
    return {"ko": f"{d.month}월 {d.day}일 {w}", "en": f"{w}, {d:%B} {d.day}", "zh": f"{d.month}月{d.day}日{w}"}[lang]


def won(n: int, lang: str) -> str:
    if n == 0:
        return {"ko": "무료", "en": "free", "zh": "免费"}[lang]
    return {"ko": f"{n:,}원", "en": f"{n:,} won", "zh": f"{n:,}韩元"}[lang]


def span(minutes: int, lang: str) -> str:
    h, m = divmod(minutes, 60)
    if lang == "ko":
        return " ".join(x for x in (f"{h}시간" if h else "", f"{m}분" if m or not h else "") if x)
    if lang == "en":
        return " ".join(x for x in (f"{h} hour{'s' if h > 1 else ''}" if h else "", f"{m} minute{'s' if m != 1 else ''}" if m or not h else "") if x)
    return (f"{h}小时" if h else "") + (f"{m}分钟" if m or not h else "")


def party(adults: int, children: int, lang: str) -> str:
    if lang == "ko":
        return f"어른 {adults}명" + (f", 아이 {children}명" if children else "")
    if lang == "en":
        return f"{adults} adult{'s' if adults != 1 else ''}" + (f", {children} child{'ren' if children != 1 else ''}" if children else "")
    return f"大人{adults}位" + (f"，孩子{children}位" if children else "")


def region_text(regions: list[str], lang: str) -> str:
    if not regions:
        return {"ko": "제주", "en": "Jeju", "zh": "济州"}[lang]
    names = [REGIONS[r][lang] for r in regions]
    if lang == "ko" and len(names) == 2 and not any("와 " in n for n in names):
        return f"{josa(names[0], '과', '와')} {names[1]}"
    return listing(names, lang)


def fee_text(p: dict, lang: str, day: date | None = None) -> str:
    """요금. day를 주면 누구나 무료인 요일인지도 본다."""
    fee = p["fee"]
    if day and day.isoweekday() in fee.get("free_weekdays", []):
        return pick(("그날은 누구나 무료", "free for everyone that day", "当天所有人免费"), lang)
    if fee.get("label"):
        return fee["label"][lang]
    if fee["adult"] is None:
        return {"ko": "요금 확인되지 않음", "en": "admission fee not confirmed", "zh": "门票未确认"}[lang]
    if not fee["adult"] and not fee["child"]:
        return {"ko": "무료", "en": "free", "zh": "免费"}[lang]
    a, c = won(fee["adult"], lang), won(fee["child"] or 0, lang)
    return {"ko": f"어른 {a}, 어린이 {c}", "en": f"adult {a}, child {c}", "zh": f"成人{a}，儿童{c}"}[lang]


def hours_text(store: Store, p: dict, day: date, lang: str) -> str:
    code = store.closed_reason(p, day)
    if code:
        return why_not(code, lang)
    h = store.season(p, day)
    if not h:
        return {"ko": "운영하지 않는 철", "en": "out of season", "zh": "非开放季节"}[lang]
    if h["open"] == "00:00" and h["close"] == "24:00":
        return {"ko": "늘 열려 있음", "en": "always open", "zh": "全天开放"}[lang]
    last = ""
    if h["last_entry"] and h["last_entry"] != h["close"]:
        last = {"ko": f", 입장 마감 {h['last_entry']}", "en": f", last admission {h['last_entry']}", "zh": f"，{h['last_entry']}停止入场"}[lang]
    return f"{h['open']}-{h['close']}{last}"


def weather_text(store: Store, cond: Conditions, lang: str) -> str:
    if source(store, cond) == "none":
        return pick(("예보 없음", "no forecast yet", "暂无预报"), lang)
    return store.weather[mood(store, cond)][lang]


def at(t: int) -> str:
    return hhmm(t)
