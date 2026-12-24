"""장소와 일정을 두고 지어내기 쉬운 말을 자료와 맞춰 본다.

시각, 금액, 이름처럼 숫자와 글자로 견줄 수 있는 것은 guard가 보고, 여기서는 실내외, 쉬는 날, 뺀 까닭, 지역, 시설, 머무는 시간, 요일, 인원, 차례를 본다.
"""

from __future__ import annotations

import re

from . import rules
from .facts import Facts, read_spans
from .store import Store

NEGATED = re.compile(r"않|아니|아닌|아닙|없|못|\bnot\b|n't|\bno\b|\bnever\b|不|没|无|非", re.I)
INDOOR = re.compile(r"실내|\bindoors?\b|\binside\b|室内|屋内", re.I)
NOT_THERE = re.compile(r"(?:실내|야외|실외)(?:가|는|도|인\s*곳이)?\s*(?:아니|아닌|아닙)|\bnot (?:an? )?(?:indoors?|inside|outdoors?)\b|n't (?:an? )?(?:indoors?|inside|outdoors?)|(?:不|并非)(?:是|在)?(?:室内|户外|室外)", re.I)
OUTDOOR = re.compile(r"야외|실외|\boutdoors?\b|\bopen[- ]air\b|户外|室外|露天", re.I)
SHUT_DAY = re.compile(r"쉬(?:는|고|어|며|니)|쉽니다|휴관|휴무|닫|\bclosed?\b|\bcloses\b|休息|闭馆|关门|休馆", re.I)
ON_DAY = re.compile(r"오늘|그날|\btoday\b|\bthat day\b|今天|当天", re.I)
EVERY_DAY = re.compile(r"연중\s*무휴|쉬는\s*날\s*(?:이|은)?\s*없|매일\s*(?:문을?\s*)?(?:엽니다|열|운영|개방)|\bopen (?:every ?day|daily|all year|year[- ]round)\b|\bevery day of the (?:week|year)\b|全年无休|每天(?:都)?(?:开放|营业)|没有休息日", re.I)
LEFT = re.compile(r"뺐|뺀|빼|제외|넣지|\bleft (?:it )?out\b|\bskipped\b|\bnot included\b|\bcouldn'?t (?:be )?(?:include|fit)|没有安排|未安排|去掉|没安排", re.I)
TAKEN_OUT = re.compile(r"뺐(?:습|어|고)|제외(?:했|하였|됐|되었)|넣지\s*(?:않았|못했)|\bleft (?:it )?out\b|\b(?:was|were|been|have|had) (?:removed|excluded|skipped|dropped)\b|没有安排|未安排|去掉了|没安排", re.I)  # 일정에서 뺐다고 잘라 말한 것
SIGHTS = [(re.compile(x, re.I), tags) for x, tags in (  # 볼거리와, 그것이 있다고 볼 수 있는 갈래
    (r"바다|바닷|해변|해안|파도|\bseas?(?:ide)?\b|\bocean\b|\bbeach|\bcoast|\bwaves\b|大海|海边|海景|海滩|海浪|看海", {"sea"}),
    (r"카페|커피|\bcaf[eé]s?\b|\bcoffee\b|咖啡", {"cafe"}),
    (r"꽃|\bflowers?\b|\bblossoms?\b|鲜花|花海|赏花|花朵", {"plants"}),
    (r"(?<![가-힣])숲|\bforests?\b|\bwoods\b|森林|树林|林间", {"nature", "plants"}),
    (r"동굴|\bcaves?\b|洞窟|溶洞", set()), (r"폭포|\bwaterfalls?\b|瀑布", set()), (r"노을|일몰|석양|\bsunsets?\b|日落|晚霞|夕阳", set()), (r"일출|해돋이|\bsunrises?\b|日出", set()),
    (r"동물|물고기|\banimals?\b|\bfish\b|动物|鱼类", {"animals"}),
)]
CAUSES = {  # 뺀 까닭을 말하는 낱말과, 그 까닭에 맞는 부호
    r"예산|비용|비싸|\bbudget\b|\bexpensive\b|\bcosts?\b|预算|太贵|费用": {"budget"},
    r"(?<![가-힣])비(?:가|를|에|는| 오)|우천|\brain|\bwet\b|雨": {"rain", "indoor_only", "partly"},
    r"바람|강풍|\bwind|风(?:大|力|很)|[大强]风": {"wind"},
    r"휴관|휴무|쉬는|쉬어|닫|\bclosed\b|休息|闭馆|关门": {"closed_now", "closed_weekday", "closed_monthly", "closed_holiday", "hours"},
    r"시간이?\s*(?:모자|부족|없|안)|멀어|\b(?:not enough|no) time\b|\btoo far\b|时间(?:不够|不足|来不及)|太远": {"time", "no_room", "clash", "hours"},
    r"계단|걷기|\bsteps\b|\bstairs\b|\bhard to walk\b|台阶|不好走": {"steps"},
}
DIRECTION = {
    "east": r"동부|제주(?:도|섬)?의?\s*동쪽|\b(?:the east|east(?:ern)? (?:part|side|coast|jeju|of (?:the island|jeju)))\b|东部|济州(?:岛)?(?:的)?东(?:边|侧)|东海岸",
    "west": r"서부|제주(?:도|섬)?의?\s*서쪽|\b(?:the west|west(?:ern)? (?:part|side|coast|jeju|of (?:the island|jeju)))\b|西部|济州(?:岛)?(?:的)?西(?:边|侧)|西海岸",
    "south": r"남부|제주(?:도|섬)?의?\s*남쪽|\b(?:the south|south(?:ern)? (?:part|side|coast|jeju|of (?:the island|jeju)))\b|南部|济州(?:岛)?(?:的)?南(?:边|侧)|南海岸",
    "jeju-si": r"북부|제주(?:도|섬)?의?\s*북쪽|\b(?:the north|north(?:ern)? (?:part|side|coast|jeju|of (?:the island|jeju)))\b|北部|济州(?:岛)?(?:的)?北(?:边|侧)|北海岸",
}
ALL = re.compile(r"모두|모든\s*곳|전부|(?<![가-힣])다\s|\ball\b|\bevery (?:place|stop)\b|\bboth\b|都|全部", re.I)
NO_FEE = re.compile(r"무료|공짜|입장료가?\s*(?:없|들지)|\bfree\b(?!\s*time)|\bno (?:admission|entry|entrance) (?:fee|charge)|免费|不收门票|不用门票|没有门票", re.I)
STAY = re.compile(r"머무|머물|관람(?:하|시간)|둘러보(?:는|시)|보내|\bspend\b|\bstay\b|\bvisit (?:lasts|takes|is)\b|停留|参观时间|游览时间", re.I)
MOVE = re.compile(r"이동|가는\s*데|까지\s*(?:차로\s*)?[^.]{0,10}걸|차로|운전|\bdrive\b|\bdriving\b|\bget there\b|车程|开车|路上", re.I)
HEADS = {
    "adults": rf"(?:어른|성인)\s*(?P<a>{rules.KO_N})(?:\s*(?:명|분)|(?<=[둘셋넷섯])(?=이|과|은|의|도|\s))|\b(?P<b>\d{{1,2}}|one|two|three|four|five|six)\s+adults?\b|(?P<c>{rules.ZH_N})\s*(?:位|个|名)\s*(?:大人|成人)|(?:大人|成人)\s*(?P<d>{rules.ZH_N})\s*(?:位|个|名)",
    "children": rf"(?:아이|어린이|자녀)\s*(?P<a>{rules.KO_N})(?:\s*(?:명|분)|(?<=[둘셋넷섯])(?=이|과|은|의|도|\s))|\b(?P<b>\d{{1,2}}|one|two|three|four|five|six)\s+(?:children|kids|child|kid)\b|(?P<c>{rules.ZH_N})\s*(?:位|个|名)\s*(?:孩子|儿童|小孩)|(?:孩子|儿童|小孩)\s*(?P<d>{rules.ZH_N})\s*(?:位|个|名)",
}
ENDS = re.compile(r"끝|마치|마침|돌아|출발|\bfinish|\bends?\b|\bstarts?\b|\breturn|\bback (?:at|to)\b|\bleav(?:e|ing)\b|结束|返回|回到|出发", re.I)
THEN = re.compile(r"(?:그\s*)?다음(?:에|으로)|이어서?|그\s*뒤에|\bthen\b|\bafter that\b|\bfollowed by\b|然后|接着|之后", re.I)
BEFORE = re.compile(r"전에|앞서|먼저|\bbefore\b|\bfirst\b|之前|以前|先", re.I)
FACILITY = [re.compile(x, re.I) for x in (
    r"엘리베이터|승강기|\belevators?\b|\blifts?\b|电梯", r"케이블카|곤돌라|리프트|\bcable cars?\b|\bgondola\b|缆车", r"수유실|\bnursing room\b|母婴室|哺乳室",
    r"유모차[^.]{0,6}(?:대여|빌)|\bstroller (?:rental|hire)|(?:rent|borrow) (?:a )?stroller|(?:租|借)[^，。]{0,4}婴儿车", r"휠체어|\bwheelchairs?\b|轮椅", r"와이파이|\bwi-?fi\b|无线网",
    r"기념품|\b(?:gift|souvenir) shop\b|纪念品", r"놀이터|\bplayground\b|游乐场|游乐设施", r"돌고래|\bdolphins?\b|海豚", r"공연|쇼(?=[가-힣\s]|$)|\bshows\b|\bperformances?\b|表演|演出",
    r"셔틀|\bshuttle\b|班车|摆渡车", r"오디오\s*가이드|\baudio guide\b|语音导览", r"에펠탑|\beiffel tower\b|埃菲尔铁塔", r"수영장|\bswimming pool\b|游泳池", r"조식|\bbuffet\b|自助餐|뷔페",
    r"원화|진품|\boriginal (?:works?|paintings?)\b|真迹|原作", r"백록담|\bbaengnokdam\b|白鹿潭",
)]
UNKNOWN = re.compile(r"정보|자료|확인|\binformation\b|\bdata\b|\bknow\b|信息|资料|确认", re.I)


def weekdays(text: str) -> set[int]:
    """글에 나온 요일. 월요일이 1이다."""
    return {i for i, rx in enumerate(rules.WEEKDAYS, 1) if re.search(rx, text, re.I)}


def shut_days(place: dict) -> set[int]:
    return {*place.get("closed_weekdays", []), *(m["weekday"] for m in place.get("closed_monthly", []))}


def own_text(place: dict, lang: str) -> str:
    """그 장소의 자료에 적힌 글."""
    notes = [place[k] for k in ("summary", "tip", "rain_note", "kids_note", "walking_note", "closed_note", "kids_care", "caution", "status_note") if place.get(k)]
    return " ".join([*(n[lang] for n in notes), place["fee"]["note"][lang] if place["fee"].get("note") else ""])


def wrong(store: Store, facts: Facts, sentence: str, named: set[str], lang: str) -> str | None:
    """자료와 어긋난 까닭. 문제가 없으면 None. named는 문장에 이름이 나온 곳이다."""
    if not facts.lines:
        return None
    known, plan = " ".join([facts.text, *(own_text(store.places[i], lang) for i in facts.ids & store.places.keys())]), facts.plan
    if lang != "en":
        latin = [w for w in re.findall(r"[A-Za-z]{2,}", sentence) if w.lower() not in known.lower()]
        if len(latin) >= 4 and sum(map(len, latin)) > len(re.findall(r"[가-힣一-鿿]", sentence)):
            return "script"
    if not weekdays(sentence) <= weekdays(known):
        return "time"
    if not UNKNOWN.search(sentence) and any(rx.search(sentence) and not rx.search(known) for rx in FACILITY):
        return "claim"
    who = named or (facts.topic if len(facts.topic) == 1 else set())
    if len(who) == 1 and (i := next(iter(who))) in store.places:
        if bad := _place(store, facts, sentence, i, lang):
            return bad
    planned = [s["id"] for s in plan["stops"] if s["kind"] == "place"] if plan else []
    spots = named & store.places.keys() or (set(planned) if ALL.search(sentence) else set())
    if spots:
        said = {r for r, rx in DIRECTION.items() if re.search(rx, sentence, re.I)}
        if said and not said & {store.region_of(i) for i in spots} and not any(re.search(DIRECTION[r], own_text(store.places[i], lang), re.I) for r in said for i in spots):
            return "place"
        if ALL.search(sentence) and NO_FEE.search(sentence) and not NEGATED.search(NO_FEE.sub(" ", sentence)) and any(facts.fees.get(i, (0, 0))[0] for i in spots):
            return "money"
    return _trip(store, facts, sentence, named) if plan else None


def _place(store: Store, facts: Facts, sentence: str, pid: str, lang: str) -> str | None:
    """한 곳을 두고 한 말."""
    p, own, plan = store.places[pid], own_text(store.places[pid], lang), facts.plan
    denied = NEGATED.search(sentence)
    if not denied and any(rx.search(sentence) and not tags & {*p["interests"]} and not rx.search(f"{own} {' '.join(p['name'].values())} {facts.text}" if pid in facts.topic and len(facts.topic) == 1 else f"{own} {' '.join(p['name'].values())}") for rx, tags in SIGHTS):
        return "claim"  # 그곳에 없는 볼거리를 있다고 했다
    for here, rx in (("outdoor", INDOOR), ("indoor", OUTDOOR)):
        if p["setting"] == here and rx.search(sentence) and not rx.search(own) and not NOT_THERE.search(sentence) and not LEFT.search(sentence):
            return "place"
    if SHUT_DAY.search(sentence) and not denied:
        if (days := weekdays(sentence)) and not days & (shut_days(p) | weekdays(own)):
            return "hours"  # 쉬지 않는 요일에 쉰다고 했다
        if ON_DAY.search(sentence) and facts.day and not days and not re.search(r"\d", sentence) and not store.closed_reason(p, facts.day) and re.search(r"쉬|휴관|휴무|\bclosed\b|休|闭馆", sentence, re.I):
            return "hours"  # 여는 날에 쉰다고 했다
    if EVERY_DAY.search(sentence) and not EVERY_DAY.search(own) and (shut_days(p) or p.get("closed_dates")):
        return "hours"
    code = next((r["code"] for r in plan["excluded"] if r["id"] == pid), None) if plan else None
    if code and LEFT.search(sentence):
        given = [codes for rx, codes in CAUSES.items() if re.search(rx, sentence, re.I)]
        if given and not any(code in codes for codes in given):
            return "claim"  # 뺀 까닭을 다르게 말했다
    stop = next((s for s in plan["stops"] if s["id"] == pid), None) if plan else None
    lengths = read_spans(sentence)
    if stop and lengths:
        near, k = set(read_spans(own)), plan["stops"].index(stop)
        if STAY.search(sentence) and not MOVE.search(sentence) and any(n not in near | {stop["end"] - stop["start"], p["minutes"][1]} for n in lengths):
            return "span"
        legs = {stop["leg"]["min"], stop["leg"]["min"] + stop["leg"]["buffer"], plan["stops"][k + 1]["leg"]["min"] if k + 1 < len(plan["stops"]) else plan["finish"]["min"]}
        if MOVE.search(sentence) and not STAY.search(sentence) and any(n not in near | legs for n in lengths):
            return "span"
    return None


def _trip(store: Store, facts: Facts, sentence: str, named: set[str]) -> str | None:
    """일정 전체를 두고 한 말."""
    cond, plan = facts.cond, facts.plan
    for who, rx in HEADS.items():
        for m in re.finditer(rx, sentence, re.I):
            if rules.num(next(x for x in m.groups() if x)) != getattr(cond, who):
                return "claim"  # 인원이 다르다
    if ENDS.search(sentence):
        ends = {cond.start_place, cond.finish, plan["start"]["id"], plan["finish"]["id"]}
        if any(m["id"] not in ends and store.name(m["id"], "ko") not in facts.text and sentence[m["a"] : m["b"]] not in facts.text for m in store.find_names(sentence, every=True) if m["kind"] == "hub"):
            return "place"
    order = [s["id"] for s in plan["stops"]]
    if named and named <= {*order} and TAKEN_OUT.search(sentence):
        return "claim"  # 넣은 곳을 뺐다고 했다
    seen = [m["id"] for m in sorted(store.find_names(sentence, every=True), key=lambda m: m["a"]) if m["id"] in order]
    if len(set(seen)) >= 2 and THEN.search(sentence) and not BEFORE.search(sentence) and [order.index(i) for i in seen] != sorted(order.index(i) for i in seen):
        return "claim"  # 차례가 거꾸로다
    return None
