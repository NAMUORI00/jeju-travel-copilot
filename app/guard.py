"""모델이 쓴 문장을 사실과 맞춰 본다.

모델의 답을 한 문장씩 끊어 시각, 금액, 시간 길이, 장소 이름을 사실과 대조하고, 근거가 없는 문장은 화면에 내보내지 않는다.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator

from . import claims, prompts, rules
from .clock import sun_times
from .facts import NOT_TIME, Facts, read_money, read_spans, readings
from .store import Store, norm
from .wording import polite

POLITE = re.compile(r"(?:니다|니까|세요|시오|까요|어요|아요|에요|예요|해요|네요|지요|죠)[.?~]*$")
COMMON = {"용암동굴", "熔岩洞", "熔岩洞窟", "lavatube", "곶자왈", "gotjawal"}  # 한 곳의 다른 이름이지만 보통 낱말로도 쓰는 것
RETOLD = re.compile(r"뺐(?:습|어|는)|줄였|늘렸|不再(?:包含|安排|去)|已去掉|\b(?:removed|left out)\b|去掉了|(?:추가|변경|대체|조정)(?:했|하였|됐|되었)|넣(?:었|어\s*(?:주|드|줬))|바꿨|바꾸었|옮겼|\b(?:added|replaced|swapped|changed|moved)\b|(?:换成|替换|新增|加入|调整)了?")
MY_DOING = re.compile(r"\bI(?:['’]ve| have|['’]ll| will)? (?:remove|add|replace|swap|move|change|skip|drop|exclude)d?\b|(?:제가|저는)[^.]{0,30}(?:뺐|넣|바꿨|바꾸|추가|제외)|我(?:已|把|将)?[^，。]{0,10}(?:去掉|加上|换成|删)", re.I)  # 일정을 바꾸는 것은 프로그램이다
BLACK_PORK = re.compile(r"흑돼지|\bblack[- ]pork\b|黑猪", re.I)
SUMMARY = re.compile(r"(?:일정|코스)(?:입니다|이에요|을 (?:구성|준비|마련|짰|계획))|^(?:we|i)(?:['’]ve| have)? (?:planned|included|put together|arranged|prepared)\b|\b(?:itinerary|plan|schedule) (?:includes?|starts?|begins?|covers?|has|takes)\b|行程(?:包括|包含|安排|从|共|有|是)|共(?:有|计)?\s*\d+\s*(?:处|个)|最后一站", re.I)
BARE = re.compile(r"추천(?:합니다|드립니다|해\s*드립니다)|\b(?:I|we) (?:recommend|suggest)\b|推荐|[,，.。、\s]|(?:을|를|과|와|은|는|이|가)(?=$)|\band\b|\bthe\b|和|以及|及|您", re.I)
OUTSIDE = re.compile(r"야외|실외|바깥|\boutdoors?\b|\boutside\b|户外|室外")
NOT_OUTSIDE = re.compile(r"피하|피해|대신|빼|뺐|말고|아닌|없|제외|avoid|instead|rather|\bnot\b|n't|\bno\b|skip|left out|避开|而不|代替|不去|没有|未安排")
WEATHER = {
    "rain": re.compile(r"(?<![가-힣])비(?:가|를|에|는| 오)|우천|\brain(?:y|s|ing)?\b|\bwet\b|雨", re.I),
    "wind": re.compile(r"바람|강풍|\bwind(?:y|s)?\b|(?:大|强|有|刮)风|风(?:大|力|很)", re.I),
}
TWICE = re.compile(r"(비가 와도|비가 오는 날|even in the rain|in the rain|雨天|下雨).*\1", re.I)  # 한 문장에서 같은 말을 되풀이함
FINE = re.compile(r"괜찮|안전|안정|가능(?!성)|\bstable\b|稳定|잘 (?:찍|보(?!호))|安全|\bsafe(?:ly)?\b|좋|적합|알맞|편하|편안|안심|즐길|즐기|(?:볼|갈|다닐|할|머물|걸을|실) 수 있|상관없|걱정 ?없|문제 ?없|\b(?:suit\w*|fine|enjoy\w*|great|perfect|good|ideal|comfortabl\w*|works?|whatever|no problem)\b|\bcan (?:still )?(?:visit|see|walk|explore|go)\b|适合|可以|也能|能够|安心|方便|不受|没问题|不影响", re.I)
CARE = re.compile(r"않|말고|마세요|피하|어렵|어려|힘들|위험|미끄|불편|못|우산|비옷|챙기|\bnot\b|n't|avoid|umbrella|raincoat|slippery|unless|不建议|不适合|不能|不宜|避|难|不便|雨伞|雨衣|带", re.I)
ABSENT = re.compile(r"빼|뺐|뺀|제외|못|없|않|아니|어렵|어려|대신|피하|피해|닫|휴관|휴무|쉬|마감|모자라|부족|left out|\bnot\b|n't|\bno\b|closed|instead|avoid|skip|没|未|不|避|关|代替", re.I)
OPENING = re.compile(r"\b(?:cannot|can't|can not) (?:go|visit|enter|get)\b[^.,]*\bbefore\b|전에는\s[^.]{0,14}(?:수\s*없|못)|(?:之前|前)不能|문(?:은|을|이)\s[^,.]{0,14}(?:열|닫)|까지(?:는|만|도)?\s*(?:입장|들어)|(?:get in(?:to)?|enter)\b[^.,]*\b(?:until|till|by|before|as late as)\b|\bshuts?\b|最晚|(?:之前|前|截止)[^，。]{0,4}(?:入场|入园|进)|开馆|운영|영업|개장|폐장|문을?\s*(?:열|닫)|입장\s*(?:마감|가능)|\bopen(?:s|ing)?\b(?!-)|\bclos(?:e|es|ing|ed)\b(?!-)|last (?:admission|entry)|营业|开放|闭馆|关门|停止入场|开门", re.I)
NOT_MISS = re.compile(r"놓치지\s*(?:않|말|마)|놓칠\s*수\s*없|(?:won't|will not|don't|do not|not to|not)\s+(?:be\s+)?miss(?:ed)?|(?:不会|不容|不可|不要|别)错过", re.I)  # 빠졌다는 말이 아니다
LATER = re.compile(r"(?:그친|갠|개인|맑은|다른)\s*날|다음에|다음\s*기회|\banother (?:day|time)\b|\bnext time\b|(?:rain|weather) has (?:stopped|cleared)|\bclear day\b|晴天|改天|下次|雨停", re.I)  # 오늘 간다는 말이 아니다
PROMISE = re.compile(r"(?:예매|예약|발권|결제|주문|전화|연락|문의)[^.]{0,14}(?:두었|뒀|두겠|놓았|놓겠|드렸|드리겠|했습니다|하겠습니다)|(?:그치면|바뀌면|되면|나면|열리면)[^.]*알려\s*드리|확인해\s*(?:두었|뒀|두겠)|\bI(?:'ve| have)?\s+(?:already\s+)?(?:booked|reserved|called|phoned|ordered|bought)\b|\bI(?:'ll| will)\s+(?:book|reserve|call|phone|order|buy|let you know (?:when|as soon as|if)|notify)\b|(?:帮|替|为)[您你][^，。]{0,6}(?:预订|预约|订|购买)(?:好|了|到)|我[^，。]{0,8}(?:打电话|预约好|预订了|订好)|会[^，。]{0,6}通知您|(?:预订|预约|订)好了", re.I)
PAST = re.compile(r"(?:관람|방문|이동|도착|구경|식사|감상|체험)(?:을|를)?\s*(?:했|하였)습니다")
SPOT_RX = re.compile(r"[가-힣A-Za-z0-9]{2,12}(?:박물관|미술관|기념관|해변|해수욕장|폭포|오름|수목원|공원|시장|뮤지엄|갤러리|전시관|테마파크|아쿠아리움|도서관|식물원|동물원|정원)|(?:[A-Z][a-z]+\s){1,4}(?:Museum|Beach|Falls|Park|Market|Garden|Gallery|Cave|Aquarium|Library)|[一-鿿]{2,8}(?:博物馆|美术馆|海滩|海水浴场|瀑布|公园|市场|植物园|水族馆|图书馆)")
LINK = re.compile(r"^(?:그래서|따라서|그러므로|그러니|또한|그리고|(?:So|Therefore|Also|And)\b|所以|因此|另外|而且)[,，]?\s*")
INSIDE = re.compile(r"\[\s*(?:사실|질문|말|이미 한 말|FACTS?|QUESTION|MESSAGE|ALREADY SAID|事实|问题|话|已经说过的话)\s*\]|\b(?:the|provided|given)(?: provided| given)? facts\b|(?:주어진|제공된|위의?) 사실|(?:提供|给出)的事实", re.I)  # 지시문에만 있는 말
ENTRY = re.compile(r"입장|들어|매표|admission|entry|\benter\b|get in|ticket (?:sales|desk)|check-in|入场|入园|售票|进", re.I)
SHUT = re.compile(r"닫|운영|영업|폐장|\bclos(?:e|es|ing)\b|\bopen\b|闭馆|关门|营业|开放", re.I)
FAME = re.compile(r"유명|소문난|이름난|맛집|인기|원조|\b(?:famous|renowned|popular|well[- ]known|award\w*|best)\b|有名|出名|著名|知名|人气|受欢迎|网红|老字号", re.I)
TASTY = re.compile(r"맛있|맛[을이]\s*(?:느|즐|볼|나)|일품|별미|진한|깊은\s*맛|담백|구수|푸짐|신선|싱싱|정성|\btaste of\b|\b(?:delicious|tasty|flavou?rful|savou?ry|hearty|authentic|fresh\w*|rich)\b|好吃|美味|可口|浓郁|鲜美|新鲜|地道|正宗", re.I)
PAYING = re.compile(r"현금|(?:신용|체크)?카드(?:로|를|도|만|는|\s*결제)|\bcash\b|\b(?:credit|debit) cards?\b|\bcards? (?:payments?|or\b|are|is)|\b(?:accept|take)s? cards?\b|\bdigital payments?\b|现金|刷卡|移动支付|信用卡", re.I)  # 자료에 없는 결제 방법
EVERY_STOP = re.compile(r"모든\s*(?:장소|곳|관광지)|(?:장소|곳)\s*모두|\b(?:every|all)(?: of)?(?: the| these)? (?:stops?|places?|sights?)\b|(?:所有|每个|全部)(?:的)?(?:景点|地方|地点)|(?:景点|地方|地点)(?:都|全部)", re.I)
ACCESS = re.compile(r"유모차|휠체어|주차|\bstrollers?\b|\bwheelchairs?\b|\bparking\b|婴儿车|轮椅|停车", re.I)
UNSOURCED = re.compile(r"대표하는\s*맛|버스로|대중교통|\bby (?:public )?(?:bus|transit|transport)\b|坐公交|乘公交|公共交通|교통이\s*편|교통편이\s*좋|버스\s*정류장|\bbus stops?\b|公交站|\bconveniently located\b|交通(?:很|十分|非常)?(?:便利|方便)", re.I)
SUNSET = re.compile(r"노을|일몰|석양|해넘이|\bsun ?sets?\b|日落|晚霞|夕阳", re.I)
SUNRISE = re.compile(r"일출(?!봉)|해돋이|\bsun ?rises?\b|日出(?!峰)", re.I)
NIGHT = re.compile(r"야경|밤\s*풍경|밤\s*경치|밤까지|밤에도?\s|밤늦|\bnight[- ]?(?:time|views?|scenery|scape)\b|\b(?:at|into the|late|until) night\b|夜景|夜间|夜晚", re.I)
WIND_PROOF = re.compile(r"바람이?\s*(?:많이\s*)?(?:불어|세|강해|거세)도|바람을?\s*(?:막|피할)|\bwind[- ]?(?:resistant|proof|free)\b|\bsheltered\b|\bcalm\b.*\bwinds?\b|\bwinds?\b.*\bcalm\b|\beven (?:in|with|when)\b[^.,]{0,16}\bwind|避风|无风|(?:在|迎着)风中|(?:风大|刮风|有风)(?:也|时也)", re.I)  # 바람을 타는 곳에 붙일 수 없는 말
THREE_FALLS = re.compile(r"(?:세|3)\s*(?:개의?|곳의?|단|단계)?\s*폭포|\bthree (?:\w+ )?(?:waterfalls|falls|tiers|cascades)\b|三(?:个|座|段|层|级)[^，。]{0,3}瀑布", re.I)
CLUMSY = re.compile(r"역사감|외부를\s*걱정|지역\s*(?:동부|서부|남부|북부|제주시)|곳이라서\s*좋습니다|(?:강풍|흐림)\s*날|실내\s*외부|안정감|실내가 아니기|외부 활동|관심을 끌고|아니므로")  # 한국어로 어색한 말
TOO_LONG = 75  # 한국어 한 문장의 글자 수. 이보다 길면 까닭을 이어 붙이다 어긋난 문장이 많다
EMOJI = re.compile("[\U0001f000-\U0001faff☀-➿️‍]")
ADMISSION = re.compile(r"요금|입장료|\badmission\b|\b(?:entrance|entry) fee\b|门票|票价", re.I)
ENTER_FREE = re.compile(r"(?:요금|입장료|입장)(?:은|는|이|가|도)?\s*(?:모두\s*)?(?:무료|공짜)|(?:은|는)\s*(?:무료|공짜)(?:입니다|이고|로\s*(?:들어|입장|볼|관람))|(?:무료|공짜)(?:로)?\s*(?:입장|들어)|\b(?:is|are) free\b(?!\s+(?:qr|audio|wi-?fi|parking))|free (?:to enter|entry|admission|of charge)|무료로\s*(?:방문|이용|구경|둘러|즐길|보실|다닐|갈)|\bfor free\b|\bno (?:admission|entry|entrance) (?:fee|charge)\b|免费(?:入场|入园|参观|开放|进)|(?:门票|是|都)\s*免费|不收门票", re.I)
BESIDE = re.compile(r"입구|근처|옆|가까|안에|안의|맞은편|건너|사이|둘레|\bnear\b|next to|close to|beside|at the (?:neck|foot|entrance|edge) of|across from|\bin\b|\bon\b|minutes (?:from|away)|入口|旁|附近|对面|脚下|步行", re.I)
FREE = re.compile(r"무료|공짜|\bfree\b(?!\s*(?:time|of|from|to (?:ask|tell|change|let)))|\bno (?:admission|entry|entrance) (?:fee|charge)\b|免费|不收", re.I)
FEE_WORD = re.compile(r"요금|입장료|가격|원(?:입니다|이|을|씩|,|$)|\b(?:admission|fee|costs?|tickets?|price)\b|门票|票价|韩元", re.I)
CHARGED = re.compile(r"무료(?:가|는)?\s*(?:아니|아닙)|\bnot free\b|n't free|不(?:是)?免费|유료", re.I)
PARKING = re.compile(r"주차|셔틀|와이파이|park(?:ing)?\b(?! jeju)|shuttle|wi-?fi|停车|班车", re.I)
CHILD = re.compile(r"어린이|아이|유아|\bchild(?:ren)?\b|\bkids?\b|儿童|孩子", re.I)
ADULT = re.compile(r"어른|성인|\badults?\b|成人|大人", re.I)


ORDERED = re.compile(r"라고\s*(?:만\s*)?(?:말|답|대답)?(?:하|쓰)세요[.]?$")  # 여행자에게 하는 말이 아니라 모델에게 시킨 말
ORDERS = {lang: [x for row in (prompts.STYLE, *prompts.TASK.values()) for x in re.split(r"(?<=[.。!?])\s*|\n", re.sub(r"'[^']*'|“[^”]*”|exactly: .*", "", row[lang])) if x and not re.search(r"니다\.$", x)] for lang in prompts.STYLE}


def ordered(sentence: str, lang: str) -> bool:
    """지시문을 그대로 옮긴 문장인가. '제주 여행 일정만 도울 수 있습니다.'처럼 여행자에게 해도 되는 말은 뺀다."""
    mine = _bits(sentence)
    return bool(ORDERED.search(sentence)) or any(len(old) >= 5 and len(mine & old) >= 0.8 * len(old) for old in map(_bits, ORDERS[lang]))


def wrong_light(store: Store, facts: Facts, ids: set[str], sentence: str) -> bool:
    """낮에 들르는 곳에서 노을이나 야경을, 해가 뜬 뒤에 들르는 곳에서 해돋이를 본다고 했는가."""
    if NIGHT.search(sentence) and not ABSENT.search(sentence):  # 밤에 불을 밝힌다고 적힌 곳을 해가 진 뒤에 들를 때만 할 수 있는 말이다
        dark = sun_times(facts.day)[1] if facts.day else 0
        lit = {i for i in ids or facts.visit.keys() | facts.topic if i in store.places and store.lit_at_night(i)}
        if not any(facts.asked or max(facts.visit.get(i, {0})) > dark for i in lit):
            return True
    times = [t for i in ids for t in facts.visit.get(i, ())]
    if not times or not facts.day or facts.asked:  # 물음에 답할 때는 그곳을 두고 하는 말이다
        return False
    rise, down = sun_times(facts.day)
    return bool(SUNSET.search(sentence)) and max(times) < down - 60 or bool(SUNRISE.search(sentence)) and min(times) > rise + 30


def objection(store: Store, facts: Facts, sentence: str, lang: str) -> str | None:
    """문장이 사실과 어긋나는 까닭. 문제가 없으면 None."""
    if INSIDE.search(sentence) or ordered(sentence, lang):
        return "prompt"
    if lang == "ko" and (re.search(r"[一-鿿]", sentence) or any(w not in facts.text for w in re.findall(r"[가-힣]+[a-z]{2,}[가-힣]+", sentence))):
        return "script"
    if lang == "ko" and not POLITE.search(sentence.rstrip("\"' )")):
        return "tone"
    if lang == "zh" and re.search(r"[가-힣]", re.sub(r"[(（][^)）]*[)）]", "", sentence)):
        return "script"
    if lang == "en" and re.search(r"[가-힣一-鿿]", re.sub(r"\([^)]*\)", "", sentence)):
        return "script"
    if lang == "ko" and (len(sentence) > TOO_LONG or CLUMSY.search(sentence)):
        return "tone"
    if UNSOURCED.search(sentence) or any(m.group().lower() not in facts.text.lower() for m in PAYING.finditer(sentence)):
        return "claim"
    if EVERY_STOP.search(sentence) and ACCESS.search(sentence) and not every_stop(store, facts, sentence):
        return "claim"
    if prompts.EXAMPLE_NAMES.search(sentence):
        return "place"
    if PROMISE.search(sentence) or MY_DOING.search(sentence):
        return "promise"
    if any(re.search(rx, sentence, re.I) for rx in facts.away):
        return "place"  # 자료에 없는 유명한 곳
    times = [readings(t) for t in rules.read_times(NOT_TIME.sub(" ", sentence))]
    if any(not t & facts.times for t in times):
        return "time"
    amounts = read_money(sentence)
    if any(n not in facts.money for n in amounts):
        return "money"
    if any(s not in facts.spans for s in read_spans(sentence)):
        return "span"
    named = [m for m in store.find_names(sentence, every=True) if m["kind"] != "hub" and norm(sentence[m["a"] : m["b"]]) not in COMMON]
    here = {m["id"] for m in named} & facts.ids - facts.left
    eat = [m["id"] for m in named if m["kind"] == "restaurant"]
    if eat and BLACK_PORK.search(_unnamed(store, sentence)) and not NOT_OUTSIDE.search(sentence) and not any("black-pork" in store.restaurants[i]["tags"] for i in eat):
        return "claim"  # 흑돼지를 팔지 않는 집이다
    beside = {m["id"] for m in named if any(m["id"] in facts.near.get(i, ()) for i in here) and BESIDE.search(sentence[max(0, m["a"] - 24) : m["b"] + 24])}  # 소개에 나오는 이웃 장소를 자리를 밝히려고 꺼냈다
    if any(m["id"] not in facts.ids | beside for m in named):
        return "place"
    if any(m["id"] in facts.left - beside for m in named) and not (ABSENT.search(NOT_MISS.sub(" ", sentence)) or LATER.search(sentence)):
        return "place"  # 뺀 곳을 들르는 곳처럼 말했다
    one = {m["id"] for m in named} - beside or (facts.topic & facts.fees.keys() if len(facts.topic & facts.fees.keys()) == 1 else set())
    if len(one) == 1 and (fee := facts.fees.get(next(iter(one)))) and not PARKING.search(sentence):
        child = CHILD.search(sentence)
        if FREE.search(sentence) and ENTER_FREE.search(sentence) and not CHARGED.search(sentence) and (min(fee) or fee[0] and not child):
            return "money"  # 돈을 받는 곳을 무료라고 했다
        if ADMISSION.search(sentence) and amounts and not set(amounts) <= set(fee):
            return "money"
        if FEE_WORD.search(sentence) and len(amounts) == 2 and fee[0] != fee[1] and child and (adult := ADULT.search(sentence)) and amounts != ([fee[0], fee[1]] if adult.start() < child.start() else [fee[1], fee[0]]):
            return "money"  # 어른과 어린이 요금을 바꿔 말했다
    stops = {m["id"] for m in named}
    if wrong_light(store, facts, stops, sentence):
        return "time"
    if THREE_FALLS.search(sentence) and "cheonjeyeon-waterfall" not in stops | facts.topic:
        return "claim"  # 세 폭포가 이어지는 곳은 천제연뿐인데 천지연과 자주 헷갈린다
    if WIND_PROOF.search(sentence) and not CARE.search(sentence) and not LATER.search(sentence) and exposed(store, stops - beside or facts.topic, "wind"):
        return "weather"
    if times and len(stops) == 1 and stops <= facts.visit.keys() and not OPENING.search(sentence):
        i = next(iter(stops))
        if any(not t & facts.visit[i].union(facts.around, *(facts.hours.get(j, ()) for j in {i} | facts.topic)) for t in times):
            return "time"  # 다른 곳의 시각이다
    if times and facts.hours and OPENING.search(sentence):
        # 들르는 시각을 문 여는 시각으로 잘못 말하지 않았는지 본다
        desk = set().union(*(facts.hours[i] for i in ({m["id"] for m in named} or facts.hours)))
        if any(not t & desk for t in times):
            return "hours"
        for i in {m["id"] for m in named} or (facts.topic & facts.desk.keys() if len(facts.topic) == 1 else {*facts.desk} if len(facts.desk) == 1 else ()):
            last, close = facts.desk.get(i, (0, 0))
            said = set().union(*times)
            if last != close and (last in said and not ENTRY.search(sentence) or close in said and not SHUT.search(sentence)):
                return "hours"  # 입장 마감과 문 닫는 시각을 바꿔 말했다
    if named and {m["kind"] for m in named} == {"restaurant"} and TASTY.search(sentence):
        return "claim"
    for clause in re.split(r"[,，;；]|그리고|\band\b", sentence):
        kinds = {m["kind"] for m in named if m["a"] < sentence.index(clause) + len(clause) and sentence.index(clause) < m["b"]} if FAME.search(clause) or TASTY.search(clause) else set()
        if kinds == {"restaurant"}:
            return "claim"  # 음식점은 지어낸 곳이라 이름났다거나 맛있다고 말할 수 없다
    if facts.settings == {"indoor"} and OUTSIDE.search(sentence) and not NOT_OUTSIDE.search(sentence) and not any(m["id"] in facts.ids and store.places.get(m["id"], {}).get("setting") == "outdoor" for m in named):
        return "place"
    for clause in re.split(r"[,，;；]", sentence):
        for kind, rx in WEATHER.items():
            if rx.search(clause) and FINE.search(clause) and not CARE.search(clause) and not LATER.search(clause):
                near = {m["id"] for m in store.find_names(clause, every=True) if m["kind"] != "hub"} - beside
                if exposed(store, near or {m["id"] for m in named} - beside or facts.topic, kind):
                    return "weather"  # 비를 맞거나 바람을 타는 곳을 괜찮다고 했다
    if lang == "ko" and PAST.search(sentence):
        return "tone"
    known = norm(facts.text)
    for m in SPOT_RX.finditer(sentence):
        key = norm(m.group(0))
        if key not in known and not any(m.start() < n["b"] and n["a"] < m.end() for n in named) and not _generic(m.group(0)):
            return "place"
    return claims.wrong(store, facts, sentence, {m["id"] for m in named} - beside, lang)


def every_stop(store: Store, facts: Facts, sentence: str) -> bool:
    """'모든 장소에 유모차로 다닐 수 있다'가 맞는 말인가. 휠체어와 주차는 곳마다 적힌 말이 달라 한데 묶어 말하지 못하게 한다."""
    spots = [store.places[s["id"]] for s in (facts.plan or {}).get("stops", []) if s["kind"] == "place"]
    return bool(re.search(r"유모차|stroller|婴儿车", sentence, re.I)) and bool(spots) and all(p["stroller"] == "ok" for p in spots)


def exposed(store: Store, ids: set[str], kind: str) -> set[str]:
    """비를 맞거나 바람을 타서 그 날씨에는 권하기 어려운 곳."""
    return {i for i in ids if i in store.places and (store.places[i]["rain"] == "bad" if kind == "rain" else store.places[i]["wind_sensitive"])}


def _generic(word: str) -> bool:
    if re.search(r"[一-鿿]", word):
        # 중국어는 띄어쓰기가 없어 앞말까지 잡히므로 이름만 남기고 본다
        word = re.split(r"参观|安排|适合|喜欢|[去在和的到把为是逛看来从往与及有或等]", word)[-1]
        if re.fullmatch(r"(?:儿童|室内|免费)?(?:博物馆|美术馆|海滩|海水浴场|瀑布|公园|市场|植物园|水族馆|图书馆)", word):
            return True
    return bool(re.match(r"(?:실내|야외|근처|다른|여러|이런|그런|모든|주변|가까운|제주|어린이|해안|자연|미디어아트|전통|The |An? |This |室内|户外|附近|这个|其他|当地)", word))


ABBREV = re.compile(r"(?:\b(?:vs|e\.g|i\.e|approx|St|Mt|Dr|No)|\b[ap]\.m)$", re.I)


def split_sentences(buffer: str) -> tuple[list[str], str]:
    """끝난 문장들과 아직 끝나지 않은 나머지. 소수점, 목록 번호, a.m. 같은 마침표에서는 끊지 않는다."""
    out, start, i = [], 0, 0
    while i < len(buffer):
        ch, i = buffer[i], i + 1
        if ch not in "\n.!?。！？":
            continue
        if ch in ".!?":
            following = buffer[i : i + 2]
            if not following:
                break  # 다음 글자를 봐야 안다
            before = buffer[start : i - 1]
            if ch == "." and (re.match(r"[0-9A-Za-z.,)]", following) or re.fullmatch(r"\s*\d{1,2}", before)):
                continue
            if ch == "." and ABBREV.search(before) and not following.strip()[:1].isupper():
                continue
        while i < len(buffer) and buffer[i] in "\"'”’)」":
            i += 1
        out.append(buffer[start:i].strip())
        start = i
    return [x for x in out if x], buffer[start:]


FIX_KO = [(re.compile(r"에 대한 (?=입장료|요금|운영|관람)"), "의 "), (re.compile(r"걷을"), "걸을"), (re.compile(r"끌일 수"), "끌 수"), (re.compile(r"걷으(?=[며면시니])"), "걸으"), (re.compile(r"(아이|어린이)(들)?께"), r"\1\2에게"), (re.compile(r"비가 오면(?= (?:볼|갈|즐길|다닐|관람할|둘러볼) 수 있)|비가 오면도|비가 와면도"), "비가 와도")]  # 작은 모델이 자주 틀리는 활용
RAISE_KO = [(re.compile(r"(있|없|좋|많|적|같|괜찮|높|낮|싶|않)(?:어|아)(?=\.?$)"), r"\1습니다"), (re.compile(r"돼(?=\.?$)"), "됩니다"), (re.compile(r"이?야(?=\.?$)"), "입니다"), (re.compile(r"(?<=[가-힣])해(?=\.?$)"), "합니다")]  # 반말로 끝난 문장을 존댓말로
FORMAL_KO = [(re.compile(r"(있|없|좋|많|적|같|괜찮|높|낮|싶|않|넓|짧)(?:어요|아요)(?=\.?$)"), r"\1습니다"), (re.compile(r"([까쉬려거다러벼서두로추더])워요(?=\.?$)"), lambda m: chr(ord(m[1]) + 17) + "습니다"), (re.compile(r"아니에요(?=\.?$)"), "아닙니다"), (re.compile(r"(?:이에요|예요)(?=\.?$)"), "입니다"), (re.compile(r"돼요(?=\.?$)"), "됩니다"), (re.compile(r"걸려요(?=\.?$)"), "걸립니다"), (re.compile(r"(?<=[가-힣 ])해요(?=\.?$)"), "합니다")]  # '~해요'를 프로그램이 쓴 문장의 '~합니다'에 맞춘다


def clean(sentence: str) -> str:
    s = EMOJI.sub("", sentence)
    s = re.sub(r"\*\*|__|^#+\s*|^[-*•]\s+|^\d+\.\s+", "", s.strip())
    s = re.sub(r"\s*·\s*", ", ", s)
    s = re.sub(r"!+", ".", s).replace("！", "。").replace("..", ".")
    for rx, right in FIX_KO + RAISE_KO + FORMAL_KO:
        s = rx.sub(right, s)
    return polite(s.strip())


def _unnamed(store: Store, sentence: str) -> str:
    """장소 이름을 뺀 나머지 글."""
    for m in sorted(store.find_names(sentence, every=True), key=lambda m: -m["a"]):
        sentence = sentence[: m["a"]] + sentence[m["b"] :]
    return sentence


def _bare(store: Store, sentence: str) -> bool:
    """장소 이름을 늘어놓고 추천한다고만 한 문장인가."""
    rest = _unnamed(store, sentence)
    return rest != sentence and len(BARE.sub("", rest)) <= 3


def _bits(text: str) -> set[str]:
    """겹침을 볼 조각. 영어는 낱말, 한국어와 중국어는 두 글자씩."""
    if re.search(r"[가-힣一-鿿]", text):
        key = norm(text)
        return {key[i : i + 2] for i in range(len(key) - 1)}
    return set(re.findall(r"[a-z]{3,}", text.lower())) - {"the", "and", "you", "for", "are", "has", "with", "that", "this", "can"}


def repeats(store: Store, sentence: str, before: list[str]) -> bool:
    """앞에서 한 말과 절반 넘게 겹치는가. 장소 이름은 다시 나와도 되므로 빼고 견준다. 곳마다 다른 숫자를 댄 말('A는 5,000원입니다. B는 7,000원입니다.')은 되풀이가 아니다."""
    mine, about = _bits(_unnamed(store, sentence)), _told(store, sentence)
    for b in before:
        old, other = _bits(_unnamed(store, b)), _told(store, b)
        if len(old) >= 5 and len(mine & old) >= 0.7 * min(len(mine), len(old)) and not (about[0] and other[0] and about[1] and other[1] and not about[0] & other[0] and about[1] != other[1]):
            return True
    return False


def _told(store: Store, sentence: str) -> tuple[set[str], list[str]]:
    """문장에 나온 곳과 숫자."""
    return {m["id"] for m in store.find_names(sentence, every=True)}, re.findall(r"\d[\d,:]*", _unnamed(store, sentence))


async def speak(store: Store, llm, model: str, kind: str, facts: Facts, message: str, lang: str, dropped: list[dict], before: list[str]) -> AsyncIterator[str]:
    """모델의 답을 한 문장씩 대조해 통과한 것만 내보낸다. 막은 문장은 dropped에 쌓는다. before는 이미 내보낸 첫머리다."""
    limit = {"plan": 3, "change": 2, "ask": 4, "chat": 3}[kind]
    buffer, said = "", []

    def judge(raw: str) -> str | None:
        s = clean(raw)
        if not said:
            s = LINK.sub("", s)
            s = s[:1].upper() + s[1:]
        if len(s) < 4 or norm(s) in {norm(x) for x in [*before, *said]}:
            return None
        # 무엇이 바뀌었는지, 어디를 몇 시까지 도는지는 프로그램이 이미 말했다
        again = (norm(message) and norm(s) in norm(message)) or repeats(store, s, [*before, *said]) or (kind == "change" and RETOLD.search(s)) or (kind == "plan" and (SUMMARY.search(s) or _bare(store, s)))
        again = again or TWICE.search(s)
        bad = "echo" if again else objection(store, facts, s, lang)
        if bad:
            dropped.append({"text": s, "why": bad})
            return None
        said.append(s)
        return s

    async for piece in llm.chat_stream(model, prompts.messages(kind, lang, facts.text, message, " ".join(before))):
        buffer += piece
        ready, buffer = split_sentences(buffer)
        for raw in ready:
            s = judge(raw)
            if s:
                yield s
            if len(said) >= limit:
                return
    if buffer.strip():
        s = judge(buffer)
        if s:
            yield s
