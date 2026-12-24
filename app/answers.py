"""물음에 답하는 문장. 시각, 요금, 거리처럼 자료나 일정표에 답이 있는 물음은 모델이 있어도 여기서 그대로 읽어 답한다."""

from __future__ import annotations

import re
from datetime import date

from . import prompts, rules
from .changes import change_lines, now_lines
from .clock import sun_times
from .models import Conditions
from .narrate import cost_line, finish_line, start_line
from .sky import daytime, main_region, source
from .store import Store
from .trip import compare
from .wording import DAYS, MEAL, at, chosen, day_text, fee_text, josa, listing, party, pick, polite, span, weather_text, won

# 장소에 대한 물음 ------------------------------------------------------------

ASPECT = {  # 물어본 것
    "why": r"왜|어째서|이유|까닭|\bwhy\b|为什么|怎么没",
    "travel": r"까지[^.!?]{0,10}(?:얼마나|몇\s*분|멀|거리)|(?:얼마나|많이)\s*(?:멀|떨어)|(?:차|택시|버스|렌터카)(?:로|\s*타고)[^.!?]{0,8}(?:얼마나|몇\s*분)|거리가|머나|멀어|멀까|\bhow far\b|\bfar (?:is|from|away)\b|how long (?:does it take |is it |is the drive )?(?:to (?:get|drive|go)|from)|多远|远吗|(?:开车|打车|过去)[^，。]{0,4}多久",
    "rain": r"비\s*(?:가|와|오|올|맞)|우천|우산|\brain|\bwet\b|雨",
    "stay": r"얼마나\s*(?:걸|머|있|봐)|몇\s*(?:시간|분)|소요|how long|多久|多长时间|几个小时",
    "fee": r"얼마(?!나)|요금|입장료|가격|비용|무료|공짜|돈\s*(?:내|드|받)|how much|\bfees?\b|price|\bcosts?\b|ticket|admission|\bfree\b|\bpay\b|门票|多少钱|价格|免费|费用|收费",
    "hours": r"몇\s*시|언제|운영|영업|마감|(?:문|몇\s*시에)\s*(?:을\s*)?(?:열|닫)|쉬는|휴무|휴관|열려|\bopen|\bclos|hours|what time|\bwhen\b|几点|开门|关门|营业|开放|休息|闭馆",
    "stroller": r"유모차|휠체어|stroller|pram|wheelchair|婴儿车|轮椅",
    "walking": r"무릎|다리가|계단|경사|가파|비탈|걷기|많이\s*걸|거동|knee|\bsteps\b|stairs|steep|\bwalk|膝盖|腿脚|台阶|楼梯|陡|走路|好走",
    "kids": r"아이|애들|애기|아기|어린이|유아|\bkids?\b|child|toddler|baby|孩|宝宝|儿童",
}
FACILITY = {  # 물음과 자료의 글에서 함께 찾는 말과 그 이름
    "parking": (r"주차|\bparking\b|\bcar park\b|\bpark (?:the|my|our|a) car\b|停车", ("주차", "parking", "停车")),
    "toilet": (r"화장실|\b(?:toilets?|restrooms?|bathrooms?)\b|洗手间|厕所|卫生间", ("화장실", "restroom", "洗手间")),
    "booking": (r"예약|예매|\bbook(?:ed|ing)?\b|\breserv\w+|预约|预订|订票", ("예약", "booking", "预约")),
    "pets": (r"반려|강아지|애견|고양이|\b(?:pets?|dogs?)\b|宠物|狗", ("반려동물", "pet", "宠物")),
    "boat": (r"배편|(?<![가-힣])배\s*(?:시간|표|가\s|는\s|를\s|몇|언제|타)|(?:마지막|첫)\s*배(?![가-힣])|여객선|\b(?:ferr(?:y|ies)|boats?)\b|渡轮|船", ("배편", "ferry", "渡轮")),
    "cafe": (r"카페|찻집|매점|\bcaf[eé]s?\b|咖啡", ("카페", "cafe", "咖啡馆")),
    "photo": (r"사진|촬영|\bphotos?\b|\bpictures?\b|拍照|摄影", ("사진 촬영", "photography", "拍照")),
    "locker": (r"짐|물품\s*보관|보관함|\b(?:lockers?|luggage)\b|行李|寄存", ("짐 보관", "luggage storage", "行李寄存")),
    "wifi": (r"와이파이|\bwi-?fi\b|无线网", ("와이파이", "Wi-Fi", "无线网络")),
}
NOTES = ("tip", "caution", "status_note", "rain_note", "kids_note", "kids_care", "walking_note", "closed_note", "summary")  # 자료에서 문장이 든 칸
RAIN_SAY = {"fine": ("비가 와도 볼 수 있습니다.", "works in the rain.", "下雨也能参观。"), "partial": ("비가 오면 일부만 보기 좋습니다.", "is only partly sheltered from the rain.", "下雨时只有一部分适合参观。"), "bad": ("비를 맞는 야외라 비가 오면 권하지 않습니다.", "is outdoors, so I would not suggest it in the rain.", "在户外，下雨时不建议去。")}
STROLLER_SAY = {"ok": ("유모차로 다닐 수 있습니다.", "is fine with a stroller.", "可以推婴儿车。"), "partial": ("유모차로는 일부 구간만 다닐 수 있습니다.", "is only partly accessible with a stroller.", "婴儿车只能走部分路段。"), "no": ("유모차로 다니기 어렵습니다.", "is not suitable for a stroller.", "不方便推婴儿车。"), "unknown": ("유모차로 다닐 수 있는지 확인하지 못했습니다.", "has no confirmed stroller information.", "能否推婴儿车尚未确认。")}
WALKING_SAY = {"easy": ("걷기 편한 곳입니다.", "is easy to walk around.", "路比较好走。"), "some": ("걷기 힘든 구간이 조금 있습니다.", "has a few harder stretches.", "有少量不好走的路段。"), "hard": ("걷기 힘든 곳이라 무릎이 불편하면 권하지 않습니다.", "is hard to walk around, so I would not suggest it for anyone with bad knees.", "不好走，膝盖不好的话不建议去。")}
KIDS_SAY = [("어린아이에게는 맞지 않습니다.", "does not suit small children.", "不适合小孩。"), ("큰 아이라면 괜찮습니다.", "is fine for older children.", "适合大一点的孩子。"), ("아이와 함께 가기 좋습니다.", "is good for children.", "适合带孩子去。"), ("아이가 특히 좋아할 만합니다.", "is a favourite with children.", "孩子会特别喜欢。")]
FREE_ASK = r"무료|공짜|할인|아이|애들|아기|어린이|경로|도민|\d+\s*(?:살|세|개월)|\bfree\b|child|kids?\b|senior|discount|免费|孩|儿童|老人|优惠"
WHY_MISSING = r"왜\s*(?:없|빠|뺐|안\s*(?:넣|들어|가|보))|\bwhy (?:isn'?t|is(?: \S+){1,4} (?:not|missing)|did you (?:leave out|remove|drop|skip)|no\b|not\b)|为什么(?:没|不|去掉)|怎么没"
DAY_OFF = r"쉬는|휴무|휴관|\bclosed\b|day off|休息|闭馆"
FIND = r"갈\s*만한|볼\s*만한|놀\s*만한|추천|어디|뭐\s*(?:하|있|볼)|뭐가\s*있|있(?:어|나|을까|니)|좋은\s*(?:곳|데)|where\b|recommend|suggest|things to|(?:any|some) (?:good )?(?:places?|spots?)|哪里|哪儿|推荐|有什么|有没有"  # 갈 곳을 찾는 물음


def unknown_line(lang: str) -> str:
    return pick(("안내 자료에 없는 내용입니다.", "I do not have that information.", "资料中没有这方面的信息。"), lang)


def template_ask(store: Store, cond: Conditions, question: str, about: list[str], ids: list[str], extra: list[str], lang: str, plan: dict | None = None) -> list[str]:
    """모델 없이 질문에 답한다. extra는 물어본 곳이 일정에 없는 까닭이다."""
    if not ids:
        return [unknown_line(lang)]
    if not about:
        n = listing((store.name(i, lang) for i in ids[:3]), lang)
        if all(i in store.restaurants for i in ids):
            return [pick((f"갈 만한 음식점은 {n}입니다.", f"Restaurants to consider: {n}.", f"可以考虑的餐厅有{n}。"), lang)]
        return [pick((f"자료에서 찾은 곳은 {n}입니다.", f"Places I found in the data: {n}.", f"资料中找到的地方有{n}。"), lang)]
    told = place_answer(store, cond, plan, question, about, extra, lang)
    return told or [line for i in dict.fromkeys(about[:2]) for line in _fact(store, cond, plan, i, "about", question, lang)] + extra[:1]


def place_answer(store: Store, cond: Conditions, plan: dict | None, question: str, about: list[str], extra: list[str], lang: str) -> list[str]:
    """이름을 대고 물은 것 가운데 자료에 답이 있는 것. '어떤 곳이야?'처럼 풀어 말해야 하는 물음이면 빈 목록."""
    has = lambda rx: bool(re.search(rx, question, re.I))  # noqa: E731
    about = list(dict.fromkeys(about))[:2]
    asks = [k for k, (rx, _) in FACILITY.items() if has(rx)] or [k for k, rx in ASPECT.items() if has(rx)]
    if "boat" in asks and has(ASPECT["fee"]):
        asks = ["fee"]  # '우도 배값은 얼마야?'
    if "why" in asks:
        stops = {s["id"]: s for s in plan["stops"]} if plan else {}
        if not extra and has(WHY_MISSING):  # 일정에 있는데 왜 없느냐고 물었다
            return [stop_line(store, stops[i], lang, True) for i in about if i in stops]
        return extra or [chosen(store.name(i, lang), stops[i]["why"], lang) for i in about if i in stops and stops[i]["why"]]
    if "travel" in asks:
        asks = ["travel"]
    if {"hours", "stay"} <= {*asks} and not has(r"언제|몇\s*시(?!간)|\bwhen\b|what time|几点"):
        asks.remove("hours")  # '몇 시간 걸려?'
    if "fee" in asks or "hours" in asks:
        asks = [k for k in asks if k not in ("kids", "walking")]  # '아이 입장료는 얼마야?'는 아이와 가기 좋은지를 물은 것이 아니다
    return [line for i in about for k in asks[:2] for line in _fact(store, cond, plan, i, k, question, lang)]


def _fact(store: Store, cond: Conditions, plan: dict | None, pid: str, ask: str, question: str, lang: str) -> list[str]:
    """장소 하나에 대해 물어본 것 하나."""
    name = store.name(pid, lang)
    head = {"ko": josa(name, "은", "는") + " ", "en": name + " ", "zh": name}[lang]
    if ask == "travel":
        return [_drive(store, cond, plan, pid, name, lang)]
    if pid in store.restaurants:
        return _restaurant(store.restaurants[pid], head, ask, lang)
    p = store.places[pid]
    if ask == "boat" and p.get("ferry"):
        return _ferry(store, p, cond.day, lang)
    if ask in FACILITY:
        return _facility(p, name, ask, lang)
    if ask == "rain":
        return [head + pick(RAIN_SAY[p["rain"]], lang)]
    if ask == "stroller":
        return [head + pick(STROLLER_SAY[p["stroller"]], lang)]
    if ask == "walking":
        return [head + pick(WALKING_SAY[p["walking"]], lang), p["walking_note"][lang]]
    if ask == "kids":
        return [head + pick(KIDS_SAY[p["kids_fit"]], lang), p["kids_note"][lang]]
    if ask == "stay":
        t = span(p["minutes"][1], lang)
        return [head + pick((f"보통 {t} 머뭅니다.", f"usually takes {t}.", f"一般游览{t}。"), lang)]
    if ask == "fee":
        return _fee(p, name, cond.day, question, lang)
    if ask == "hours":
        return hours_lines(store, p, cond.day, lang, off=bool(re.search(DAY_OFF, question, re.I)))
    return [head + polite(p["summary"]["ko"]) if lang == "ko" else name + pick(("", ": ", "："), lang) + p["summary"][lang]]


def _drive(store: Store, cond: Conditions, plan: dict | None, pid: str, name: str, lang: str) -> str:
    """차로 걸리는 시간. 일정에 있는 곳은 앞 장소에서, 없는 곳은 출발하는 곳에서 잰다."""
    stop = next((s for s in plan["stops"] if s["id"] == pid), None) if plan else None
    a = stop["leg"]["from"] if stop else plan["start"]["id"] if plan else cond.start_place
    n, m = store.name(a, lang), store.minutes(a, pid)
    if not m:
        return pick((f"{josa(name, '은', '는')} 출발하는 곳입니다.", f"{name} is where you start.", f"{name}就是出发地。"), lang)
    return pick((f"{n}에서 {name}까지 차로 {span(m, 'ko')} 걸립니다.", f"It takes {span(m, 'en')} by car from {n} to {name}.", f"从{n}到{name}开车{span(m, 'zh')}。"), lang)


def _fee(p: dict, name: str, day: date, question: str, lang: str) -> list[str]:
    d = day_text(day.isoformat(), lang)
    if p["fee"]["adult"] is None:
        return [pick((f"{name} 요금은 확인하지 못했습니다.", f"The fee for {name} is not confirmed.", f"{name}的费用尚未确认。"), lang)]
    if day.isoweekday() in p["fee"].get("free_weekdays", []):
        return [pick((f"{josa(name, '은', '는')} {d}에 누구나 무료로 들어갈 수 있습니다.", f"{name} is free for everyone on {d}.", f"{name}{d}所有人免费。"), lang)]
    t = fee_text(p, lang)
    note = [p["fee"]["note"][lang]] if re.search(FREE_ASK, question, re.I) else []
    return [pick((f"{name} 요금은 {t}입니다.", f"Fees at {name}: {t}.", f"{name}费用：{t}。"), lang), *note]


def hours_lines(store: Store, p: dict, day: date, lang: str, off: bool = False) -> list[str]:
    """그날 여는 시각. off면 정해진 쉬는 날도 함께 말한다."""
    name, d = p["name"][lang], day_text(day.isoformat(), lang)
    h = None if store.closed_reason(p, day) else store.season(p, day)
    if not h:
        return [pick((f"{josa(name, '은', '는')} {d}에 쉽니다.", f"{name} is closed on {d}.", f"{name}{d}闭馆。"), lang), p["closed_note"][lang]]
    a, b, last = h["open"], h["close"], h["last_entry"] if h["last_entry"] != h["close"] else None
    if (a, b) == ("00:00", "24:00"):
        out = [pick((f"{josa(name, '은', '는')} 늘 열려 있습니다.", f"{name} is always open.", f"{name}全天开放。"), lang)]
        if p["daylight_only"]:
            t = at(sun_times(day, p["lat"], p["lng"])[1])
            out.append(pick((f"해가 지면 어두우니 {t} 전에 둘러보세요.", f"It is dark after sunset, so see it before {t}.", f"日落后很暗，请在{t}前游览。"), lang))
    elif p["caution"]:
        out = [pick((
            f"{name}의 기본 운영시간은 {a}부터 {b}까지" + (f"이고, 입장은 {last}에 마감합니다." if last else "입니다."),
            f"The usual hours of {name} are {a} to {b}" + (f", with last admission at {last}." if last else "."),
            f"{name}的一般开放时间为{a}至{b}" + (f"，{last}停止入场。" if last else "。"),
        ), lang)]
    else:
        out = [pick((
            f"{josa(name, '은', '는')} {d}에 {a}부터 {b}까지 " + (f"열고, 입장은 {last}에 마감합니다." if last else "엽니다."),
            f"{name} is open from {a} to {b} on {d}" + (f", with last admission at {last}." if last else "."),
            f"{name}{d}{a}至{b}开放" + (f"，{last}停止入场。" if last else "。"),
        ), lang)]
    out += [p["caution"][lang]] * bool(p["caution"])
    out += [n[lang] for n in store.notices(p, day) if ("from" in n) == ("to" in n)]  # 기간이 다 적힌 공지는 휴관이나 통제, 끝만 적힌 것은 행사다
    return out + [p["closed_note"][lang]] * off


def _ferry(store: Store, p: dict, day: date, lang: str) -> list[str]:
    """배로 가는 곳의 첫배와 마지막 배. 운영시간이 곧 배가 다니는 시간이다."""
    h, n, port, every = store.season(p, day), p["name"][lang], p["ferry"]["port"][lang], p["ferry"]["every"]
    return [pick((
        f"{port}에서 떠나는 첫배는 {h['open']}, {n}에서 나오는 마지막 배는 {h['close']}입니다. 배는 {every}분마다 다닙니다.",
        f"The first ferry leaves {port} at {h['open']} and the last one back from {n} is at {h['close']}. They run every {every} minutes.",
        f"从{port}出发的首班船是{h['open']}，从{n}返回的末班船是{h['close']}，每{every}分钟一班。",
    ), lang), p["caution"][lang]]


def _facility(p: dict, name: str, ask: str, lang: str) -> list[str]:
    """주차나 화장실처럼 칸이 따로 없는 것은 자료의 글에서 그 말이 든 문장을 찾는다."""
    rx, label = FACILITY[ask]
    texts = [p["fee"]["note"][lang], *(p[k][lang] for k in NOTES if p.get(k))] + [polite(p["detail_ko"])] * (lang == "ko")
    found = list(dict.fromkeys(s for t in texts for s in re.split(r"(?<=[.!?])\s+|(?<=。)", t) if s and re.search(rx, s, re.I)))[:2]
    if ask == "booking" and not found and p["reservation"] == "none":
        return [pick((f"{josa(name, '은', '는')} 예약 없이 갈 수 있습니다.", f"You can visit {name} without booking.", f"{name}无需预约。"), lang)]
    if not found:
        what = pick(label, lang)
        return [pick((f"{name}의 {what} 정보는 자료에 없습니다.", f"The data has no {what} information for {name}.", f"资料中没有{name}的{what}信息。"), lang)]
    lead = pick((f"{name} 자료에는 이렇게 적혀 있습니다.", f"Here is what the data says about {name}.", f"资料中关于{name}的说明如下。"), lang)
    return found if name in found[0] else [lead, *found]


def _restaurant(r: dict, head: str, ask: str, lang: str) -> list[str]:
    a, menu = won(r["adult"], lang), r["menu"][lang]
    if ask == "hours":
        out = [head + pick((f"{r['open']}부터 {r['close']}까지 엽니다.", f"is open from {r['open']} to {r['close']}.", f"营业时间为{r['open']}至{r['close']}。"), lang)]
        if r["break"]:
            x, y = r["break"]
            out.append(pick((f"{x}부터 {y}까지는 브레이크 타임입니다.", f"It closes between {x} and {y}.", f"{x}至{y}中间休息。"), lang))
        for d, (x, y) in r.get("hours_on", {}).items():
            n = DAYS[lang][int(d) - 1]
            out.append(pick((f"{n}에는 {x}부터 {y}까지 엽니다.", f"On {n} it is open from {x} to {y}.", f"{n}营业时间为{x}至{y}。"), lang))
        if r.get("last_order"):
            out.append(pick((f"마지막 주문은 {r['last_order']}입니다.", f"The last order is at {r['last_order']}.", f"最后点餐时间为{r['last_order']}。"), lang))
        if r["closed_weekdays"]:
            n = listing((DAYS[lang][d - 1] for d in r["closed_weekdays"]), lang)
            out.append(pick((f"{josa(n, '은', '는')} 쉽니다.", f"It is closed on {n}.", f"{n}休息。"), lang))
        return out
    out = [head + pick((f"대표 메뉴는 {menu}이고 1인 {a}입니다.", f"is known for {menu}, {a} per person.", f"招牌菜是{menu}，每人{a}。"), lang)]
    if ask == "kids":
        row = ("아이가 먹기 좋은 메뉴가 있습니다.", "Children can eat there easily.", "有适合孩子的菜。") if r["kids_fit"] == 3 else ("아이가 먹을 메뉴는 많지 않습니다.", "It has little for children.", "适合孩子的菜不多。")
        return [*out, pick(row, lang)]
    return [*out, pick((f"주소는 {r['address_ko']}입니다.", f"The address is {r['address_ko']}.", f"地址是{r['address_ko']}。"), lang)]


# 일정에 대한 물음 ------------------------------------------------------------

TICKETS = r"입장료|입장권|관람료|표\s*값|티켓\s*(?:값|가격)?|요금|\btickets?\b|\badmissions?\b|\b(?:entry|entrance) fees?\b|门票|票价|票钱"
FOOD_COST = r"밥\s*값|식비|식대|(?:점심|저녁|식사)\s*(?:값|비)|\b(?:food|meals?|lunch|dinner|eating)\b|餐费|饭钱|吃饭|(?:午|晚)[饭餐]"
HOW_MUCH = r"얼마|알려|합치|합하|합계|총|모두|전부|다\s*(?:해서|하면)|how much|\bprices?\b|\bcosts?\b|\btotal\b|\bfees?\b|多少|总共|一共|合计|^\s*[^\s]{2,6}[은는]?\s*\?+\s*$"
OF_PLAN = {  # 답을 일정표에서 그대로 읽을 수 있는 물음
    "cost": r"(?:다\s*해서|모두|전부|총|합쳐|합계|전체|일정|코스|여행)[^.!?]{0,10}(?:얼마(?!나)|비용|돈|금액)|(?:비용|경비|돈)[^.!?]{0,6}(?:얼마|총|모두|다\s*해서)|^\s*얼마(?:야|예요|에요|인가요|나\s*들)|\btotal\b|altogether|in all\b|how much (?:is|does|will|would) (?:it|this|that|everything|the (?:whole |entire )?(?:plan|trip|day|itinerary)|today)|(?:总共|一共|全部|合计|行程|总)[^。！？]{0,6}(?:多少|钱|费用)|总费用",
    "end": r"(?:몇\s*시에|몇\s*시쯤|언제|몇\s*시)\s*(?:쯤\s*|에\s*)?(?:끝|마치|마쳐|돌아|들어가|도착해)|(?:what time|when) (?:do|will|does|are|would) (?:we|it|this|the (?:plan|trip|day|itinerary)|today) (?:finish|end|be done|done|get back|return|be back|wrap up|over)|几点(?:结束|能?回|回到)|什么时候(?:结束|回)",
    "next": r"다음\s*(?:은|엔|에는|에|장소|목적지|코스|일정|순서)[^.!?]{0,8}(?:어디|뭐|무엇)|where (?:do we go |to |are we going |should we go )?next\b|(?:what'?s|what is|what comes) next|接下来[^。]{0,4}(?:哪|什么)|下一(?:站|个)[^。]{0,4}(?:哪|什么)",
    "first": r"(?:첫|처음)\s*(?:번째)?\s*(?:장소|곳|일정|코스|목적지|에|으로)?[^.!?]{0,6}(?:어디|뭐)|어디(?:부터|를?\s*(?:제일\s*)?먼저)|where (?:do|are|should|will) we (?:go |going )?(?:first|start)|what(?:'s| is) (?:the )?first (?:stop|place)|第一(?:站|个)[^。]{0,4}(?:哪|什么)|先去哪",
    "last": r"마지막[^.!?]{0,8}(?:어디|뭐)|(?:what|where)(?:'s| is) (?:the |our )?(?:last|final) (?:stop|place|one)|最后(?:一站|一个)?[^。]{0,4}(?:哪|什么)",
    "travel": r"이동\s*(?:시간|거리)|(?:운전|(?:차|택시|렌터카|자동차)(?:로|를|\s*타고))[^.!?]{0,8}(?:얼마나|몇\s*(?:분|시간))|how (?:long|much time|far) (?:do|will|are) we (?:drive|driving|spend driving|travel)|how (?:long|much time) (?:is|does|will)?\s*(?:it take |the drive|by )(?:\w+ )?(?:taxi|car|drive)?|路上[^。]{0,4}多久|(?:总)?车程|(?:开车|打车|坐车|坐出租车)[^。]{0,3}(?:多久|多长)",
    "count": r"몇\s*(?:군데|곳|개)(?:나)?\s*(?:들|가|봐|보|돌|야|예)|how many (?:places|stops|sights)|(?:几|多少)(?:个|处)(?:地方|景点)",
    "changed": r"(?:뭐|뭘|뭔가|무엇|어디|어떤\s*(?:게|거|곳))\s*(?:가|이|를|을)?\s*(?:바뀌|바꿨|바꾼|바뀐|달라졌|달라진|변했)|(?:바뀐|바꾼|달라진|변한)\s*(?:게|건|거|것|곳|점|부분)[^.!?]{0,6}(?:뭐|뭔|무엇|어디|있|알려)|\bwhat(?: did you|'s| has| have you| was| is| got)? (?:change[ds]?|different)\b|(?:改|变|换)(?:了|动)?(?:什么|哪些|哪里)|(?:什么|哪些|哪里)(?:变|改|换)",
    "show": rules.SHOW_PLAN,
}
IF_RAIN = (  # '비가 오면 어떡해?'
    r"비\s*(?:가|라도|까지|이)?\s*(?:오면|내리면|온다면|쏟아지면|올\s*(?:경우|때))[^.!?]{0,14}(?:어떡|어떻|어쩌|어디|뭐|뭘|갈\s*데|대신|대안|괜찮|되|돼|바뀌)|\bwhat (?:if|happens if|(?:do|should|can) we do if|about if) it (?:rains|starts (?:raining|to rain)|is raining|should rain)|\b(?:if it rains|in case of rain)\b[^.!?]{0,24}(?:where|what|can)|(?:where|what)[^.!?]{0,28}\bif it rains\b"
    r"|(?:如果|要是|万一|假如)?下雨(?:了)?(?:的话|时)?[^。]{0,4}(?:怎么办|去哪|怎么安排|怎么样|能去)"
)
SKY = r"(?:내일|모레|오늘|주말|그날|이따|오후|저녁|밤)[^.!?]{0,8}(?:비\s*(?:도|가|는)?\s*(?:안\s*)?(?:와|오|올|온)|눈\s*(?:이|도)?\s*(?:와|오|올))|날씨|\bweather\b|(?:will|is) it (?:going to )?rain|(?:明天|后天|今天|下午)[^。]{0,4}下雨|天气"
MEAL_AT = {"lunch": r"점심[^.!?]{0,8}(?:어디|뭐|언제|몇\s*시)|(?:where|what|when)[^.!?]{0,18}lunch|午(?:饭|餐)[^。]{0,4}(?:哪|什么|几点)", "dinner": r"저녁(?:은|은요|밥|식사)?[^.!?]{0,8}(?:어디|뭐\s*먹|언제\s*먹|몇\s*시에\s*먹)|(?:where|what|when)[^.!?]{0,18}dinner|晚(?:饭|餐)[^。]{0,4}(?:哪|什么|几点)"}
WHEN = r"(?:몇\s*시|언제)\s*(?:에|쯤|쯤에)?\s*(?:가(?!면)|도착|들러|들르|갈(?!\s*때)|닿)|몇\s*시\s*까지\s*(?:있|머|봐|보|놀)|(?:what time|when|until when) (?:do|will|are|should) we (?:get to|arrive|visit|go to|going to|reach|leave|at\b|there|be at|see)|几点(?:去|到|离开)"  # 일정에서 언제 들르는지
LENGTH = r"얼마나\s*(?:머|있|봐|보)|몇\s*시간\s*(?:이나\s*)?(?:머|있|봐|보)|how long (?:do|will|are) we (?:stay|spend|there|be at|at\b|in\b)|(?:待|停留|玩)多(?:久|长)"


def stop_line(store: Store, s: dict, lang: str, inside: bool = False) -> str:
    """언제 도착해 얼마나 머무는지. inside면 일정에 있다는 말부터 한다."""
    n, a, b, t = store.name(s["id"], lang), at(s["start"]), at(s["end"]), span(s["end"] - s["start"], lang)
    if inside:
        return pick((f"{josa(n, '은', '는')} 지금 일정에 있습니다. {a}에 도착해 {b}까지 머뭅니다.", f"{n} is in the itinerary, from {a} to {b}.", f"{n}在当前行程中，{a}到达，{b}离开。"), lang)
    return pick((f"{n}에는 {a}에 도착해 {b}까지 {t} 머뭅니다.", f"You are at {n} from {a} to {b}, {t} in all.", f"{a}到达{n}，停留{t}，{b}离开。"), lang)


def plan_answer(store: Store, cond: Conditions, plan: dict, question: str, about: list[str], lang: str, extra: list[str] = [], was: dict | None = None) -> tuple[list[str], list[str]]:
    """일정 자체에 대한 물음이면 일정표에서 읽은 답과 거기 나오는 곳. 아니면 빈 목록. extra는 물어본 곳이 일정에 없는 까닭, was는 바로 앞에 보이던 일정이다."""
    has = lambda rx: bool(re.search(rx, question, re.I))  # noqa: E731
    say = lambda s, *row: ([pick(row, lang)], [s["id"]] if s else [])  # noqa: E731
    stops = {s["id"]: s for s in plan["stops"]}
    here = [stops[i] for i in dict.fromkeys(about) if i in stops]
    if here and (has(WHEN) or has(LENGTH)):
        return [stop_line(store, s, lang) for s in here[:2]], [s["id"] for s in here]
    if about:
        return (extra[:2], about[:1]) if has(WHEN) and not here else ([], [])
    for meal, rx in MEAL_AT.items():
        if has(rx):
            s, word = next((s for s in plan["stops"] if s["meal"] == meal), None), pick(MEAL[meal], lang)
            if not s:
                return say(None, f"이 일정에는 {word} 식사가 없습니다.", f"There is no {word} in this itinerary.", f"当前行程没有安排{word}。")
            n, t, menu = store.name(s["id"], lang), at(s["start"]), store.restaurants[s["id"]]["menu"][lang]
            return say(s, f"{josa(word, '은', '는')} {t}에 {n}에서 먹습니다. 대표 메뉴는 {menu}입니다.", f"You have {word} at {n} at {t}. The main dish is {menu}.", f"{t}在{n}吃{word}。招牌菜是{menu}。")
    if has(HOW_MUCH) and has(TICKETS) != has(FOOD_COST):
        return part_lines(store, cond, plan, "place" if has(TICKETS) else "meal", lang), []
    kind = next((k for k, rx in OF_PLAN.items() if has(rx)), None)
    places = [s for s in plan["stops"] if s["kind"] == "place"]
    if kind == "cost":
        return [cost_line(cond, plan, lang)], []
    if kind == "end":
        return [finish_line(store, plan, lang)], []
    if kind == "travel":
        t, km = span(plan["totals"]["travel"], lang), plan["totals"]["km"]
        return say(None, f"차로 이동하는 시간은 모두 {t}, 거리는 {km:g}km입니다.", f"Driving takes {t} in total, over {km:g} km.", f"路上一共{t}，{km:g}公里。")
    if kind == "count":
        n, m = len(places), len(plan["stops"]) - len(places)
        return say(None, f"관광지 {n}곳" + (f"과 음식점 {m}곳" if m else "") + "에 들릅니다.", f"You visit {n} place{'s' if n != 1 else ''}" + (f" and {m} restaurant{'s' if m != 1 else ''}" if m else "") + ".", f"共去{n}处景点" + (f"和{m}家餐厅" if m else "") + "。")
    if kind == "changed":
        return changed_lines(store, plan, was, lang), []
    if kind == "show":
        rows = [f"{at(s['start'])} {store.name(s['id'], lang)}" for s in plan["stops"]]
        return [start_line(store, plan, lang), pick((f"{', '.join(rows)} 순서로 들릅니다.", f"The stops are {listing(rows, 'en')}.", f"依次前往{'、'.join(rows)}。"), lang), finish_line(store, plan, lang)], []
    if kind == "next":
        s = next((s for s in plan["stops"] if s["status"] == "todo"), None)
        if not s:
            return now_lines(store, plan, cond, lang), []
        n, t = store.name(s["id"], lang), at(s["start"])
        return say(s, f"다음은 {n}입니다. {t}에 도착하는 일정입니다.", f"Next is {n}, due at {t}.", f"下一站是{n}，{t}到达。")
    if kind in ("first", "last"):
        s = plan["stops"][0 if kind == "first" else -1]
        n, a, b = store.name(s["id"], lang), at(s["start"]), at(s["end"])
        if kind == "first":
            return say(s, f"첫 장소는 {n}입니다. {a}에 도착합니다.", f"The first stop is {n}, at {a}.", f"第一站是{n}，{a}到达。")
        return say(s, f"마지막 장소는 {n}입니다. {a}부터 {b}까지 머뭅니다.", f"The last stop is {n}, from {a} to {b}.", f"最后一站是{n}，{a}至{b}。")
    if has(SKY) and not has(FIND):
        return [sky_line(store, cond, lang)], []
    return [], []


def part_lines(store: Store, cond: Conditions, plan: dict, kind: str, lang: str) -> list[str]:
    """입장료나 식비만 물었을 때 들르는 곳마다 얼마인지와 그 합계."""
    word = pick(("입장료", "tickets", "门票") if kind == "place" else ("식비", "meals", "餐费"), lang)
    stops = [s for s in plan["stops"] if s["kind"] == kind]
    total = sum(s["cost"] for s in stops)
    if not total:
        return [pick((f"이 일정에는 {josa(word, '이', '가')} 들지 않습니다.", f"This itinerary has nothing to pay for {word}.", f"当前行程不需要{word}。"), lang)]
    free = pick(("무료", "free", "免费"), lang)
    rows = [(store.name(s["id"], lang), won(s["cost"], lang) if s["cost"] else free) for s in stops]
    who, all_in = party(cond.adults, cond.children, lang), won(total, lang)
    if len(rows) == 1:
        n, m = rows[0]
        return [pick((f"{who}의 {josa(word, '은', '는')} {n} {m}입니다.", f"For {who}, {word} come to {m} at {n}.", f"{who}的{word}：{n}{m}。"), lang)]
    return [
        pick((f"{josa(word, '은', '는')} {', '.join(f'{n} {m}' for n, m in rows)}입니다.", f"{word.capitalize()}: {', '.join(f'{n} {m}' for n, m in rows)}.", f"{word}：{'，'.join(f'{n}{m}' for n, m in rows)}。"), lang),
        pick((f"{josa(who, '이', '가')} 모두 {all_in}입니다.", f"For {who}, that is {all_in} in total.", f"{who}一共{all_in}。"), lang),
    ]


def sky_line(store: Store, cond: Conditions, lang: str) -> str:
    """그날의 날씨. 여행자가 말한 날씨로 짰으면 그렇다고 밝힌다."""
    w, day, src = weather_text(store, cond, lang), day_text(cond.day.isoformat(), lang), source(store, cond)
    if src == "none":
        return pick((f"{day} 예보는 아직 확인할 수 없습니다. 비가 온다고 하시면 그에 맞춰 바꿔 드립니다.", f"There is no forecast for {day} yet. Tell me if you expect rain and I will adjust the plan.", f"{day}的预报暂时无法查询。如果会下雨请告诉我，我会相应调整。"), lang)
    if src == "said":
        return pick((f"지금 일정은 말씀하신 날씨({w})에 맞췄습니다. 다르면 알려 주세요.", f"This plan uses the weather you told me ({w}). Tell me if it changes.", f"当前行程按您说的天气（{w}）安排，如有变化请告诉我。"), lang)
    temp = [round(store.sky("forecast", cond.day, main_region(store, cond))["temp"][h]) for h in daytime(cond)]
    a, b = min(temp), max(temp)
    return pick((f"{day} 예보는 {w}, 기온은 {a}~{b}도입니다.", f"The forecast for {day} is {w.lower()}, {a} to {b}°C.", f"{day}预报：{w}，{a}至{b}度。"), lang)


def changed_lines(store: Store, plan: dict, was: dict | None, lang: str) -> list[str]:
    """'뭐가 바뀌었어?'에 바로 앞 일정과 견준 결과로 답한다."""
    told = change_lines(store, {**plan, "diff": compare(was, plan)}, lang) if was else []
    return told or [pick(("바로 앞 일정과 달라진 것이 없습니다.", "Nothing has changed since the previous itinerary.", "与上一个行程相比没有变化。") if was else ("처음 짠 일정이라 아직 바뀐 것이 없습니다.", "This is the first itinerary, so nothing has changed yet.", "这是第一次安排的行程，还没有改动。"), lang)]


def why_lines(store: Store, plan: dict, lang: str) -> list[str]:
    """고른 까닭. 까닭이 같은 곳은 한 문장으로 묶는다."""
    rows: dict[tuple, list[str]] = {}
    for s in plan["stops"]:
        if s["why"]:
            rows.setdefault(tuple([c for c in s["why"] if c != "near"] or s["why"]), []).append(store.name(s["id"], lang))
    return [chosen(listing(names, lang), [*codes], lang) for codes, names in rows.items()][:4]


# 그 밖의 말 ------------------------------------------------------------------

PORTS = r"목포|완도|여수|부산|진도|녹동|인천|삼천포|육지|\b(?:mokpo|wando|yeosu|busan|jindo|incheon|mainland)\b|木浦|莞岛|丽水|釜山|珍岛|仁川|陆地"
BEYOND = [  # 이 서비스가 하지 못하는 일
    (r"(?:예약|예매)\s*(?:좀\s*)?(?:해|부탁|가능|돼|되)|\b(?:can you|please|could you)\s+(?:book|reserve)|\bbook (?:me|us|it|a)\b|(?:帮|请)[^。]{0,4}(?:预订|预约|订)", ("예매나 예약은 해 드리지 못하고 일정만 짜 드립니다.", "I cannot make bookings; I only plan the itinerary.", "我不能代为预订，只能安排行程。")),
    (r"(?:숙소|호텔|펜션|게스트하우스|게하|리조트|민박)(?!\s*(?:근처|주변|앞|옆|에서|까지|로|으로))[^.!?]{0,8}(?:추천|알려|찾아|어디|있(?:나|을까|니|어\s*[?？]))|(?:recommend|suggest|find)(?:(?!\b(?:near|close to|around|by)\b)[^.!?]){0,20}(?:hotel|guesthouse|place to stay|accommodation)|where (?:should|can|do) we (?:stay|sleep)|(?:推荐|找)[^。]{0,6}(?:酒店|住宿|民宿)(?!附近|旁边|周围)|(?:酒店|住宿|民宿)(?!附近|旁边|周围)[^。]{0,4}(?:推荐|哪)", ("숙소는 안내하지 않습니다. 관광지와 음식점만 안내합니다.", "I do not cover hotels, only attractions and restaurants.", "暂不提供住宿信息，只介绍景点和餐厅。")),
    (r"(?:렌터카|렌트카|차)(?:는|를|을)?\s*(?:어디서\s*)?(?:빌릴|빌리는|예약|추천|업체|얼마|요금|가격)|(?:버스|택시)\s*(?:시간|노선|번호|요금|비|불러|타는)|\brental car\b|\brent a car\b|\bbus(?:es)? (?:times?|timetable|schedule|route|run)|\bcall (?:me |us )?a (?:taxi|cab)|租车|公交", ("렌터카와 대중교통은 안내하지 않습니다. 이동시간은 자동차 기준입니다.", "I do not cover rental cars or public transport. Travel times are by car.", "暂不提供租车和公共交通信息，车程按自驾计算。")),
    (rf"(?:{PORTS})[^.!?。]{{0,16}}(?:배(?![가-힣])|배[는를가편]|여객선|페리|\bferr|\bboat|船|渡轮)|(?:배편|배로|배는|여객선|페리|\bferr\w+|\bboats?\b|船|渡轮)[^.!?。]{{0,24}}(?:{PORTS})|(?:항공권|항공편|비행기\s*(?:표|편))[^.!?]{{0,10}}(?:얼마|알려|추천|찾아|있|언제|몇\s*시|가격|요금|싼)|(?:how much|find|search|cheap\w*|price)[^.!?]{{0,24}}\b(?:flights?|airfares?|plane tickets?)\b|机票", ("항공편과 육지를 오가는 배편은 안내하지 않습니다.", "I do not cover flights or ferries to the mainland.", "暂不提供航班和往返陆地的船班信息。")),
]


def beyond(message: str, lang: str) -> list[str]:
    """할 수 없는 일을 부탁했으면 그렇다고 밝힌다."""
    return next(([pick(row, lang)] for rx, row in BEYOND if re.search(rx, message, re.I)), [])


def ask_back(lang: str) -> str:
    """무엇을 바꿔 달라는지 알아듣지 못했을 때."""
    return pick((
        "무엇을 바꿔 드릴까요? '2번 빼 줘', '한 시간 더 놀 수 있어', '비가 와'처럼 말씀해 주세요. 지금 일정은 그대로 두었습니다.",
        "What would you like to change? You can say things like \"remove the second stop\", \"we have one more hour\" or \"it's raining\". The itinerary stays as it is for now.",
        "想怎么调整呢？可以说“去掉第二站”“可以多玩一个小时”或“下雨了”。当前行程保持不变。",
    ), lang)


THANKS = r"고마|고맙|감사|thank|cheers|谢"
HELLO = r"^\s*(?:안녕|반가|하이|ㅎㅇ|hi\b|hello|hey|你好|您好|哈喽)"


def courtesy(message: str) -> bool:
    """고맙다는 말과 인사. 늘 같은 말로 답한다."""
    return bool(re.search(f"{THANKS}|{HELLO}", message, re.I))


def template_chat(message: str, lang: str, plan: dict | None = None) -> list[str]:
    """인사와 잡담에 답한다."""
    if re.search(THANKS, message, re.I):
        return [prompts.EXAMPLE["chat"][lang][1]]
    told = beyond(message, lang)
    if told:
        return told
    if plan and re.search(HELLO, message, re.I):
        return [pick(("안녕하세요. 지금 일정에서 바꾸고 싶은 점이 있으면 말씀해 주세요.", "Hello. Tell me if you would like to change anything in the itinerary.", "您好。想调整当前行程的话，请告诉我。"), lang)]
    return [ask_back(lang)] if plan else [pick((
        "누구와, 어느 지역을, 몇 시까지 둘러보실지 알려 주시면 일정을 짜 드리겠습니다.",
        "Tell me who is travelling, which part of Jeju, and until what time, and I will plan the trip.",
        "请告诉我和谁同行、想去济州哪个区域、玩到几点，我来为您安排行程。",
    ), lang)]
