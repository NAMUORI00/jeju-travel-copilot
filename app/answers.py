"""물음에 답하는 문장. 시각, 요금, 거리처럼 자료나 일정표에 답이 있는 물음은 모델이 있어도 여기서 그대로 읽어 답한다."""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING

from . import prompts, rules
from .changes import change_lines, now_lines
from .clock import sun_times
from .models import Conditions
from .narrate import cost_line, finish_line, start_line
from .sky import daytime, main_region, source
from .store import Store
from .trip import compare
if TYPE_CHECKING:
    from .understand import Parsed
from .wording import DAYS, MEAL, at, chosen, day_text, fee_text, josa, listing, party, pick, polite, span, weather_text, won

# 장소에 대한 물음 ------------------------------------------------------------

ASPECT = {  # 물어본 것
    "why": r"왜|어째서|이유|까닭|\bwhy\b|为什么|怎么没",
    "travel": r"까지[^.!?]{0,10}(?:얼마나|몇\s*분|멀|거리)|(?:얼마나|많이)\s*(?:멀|떨어)|(?:차|택시|버스|렌터카)(?:로|\s*타고)[^.!?]{0,8}(?:얼마나|몇\s*분)|거리가|머나|멀어|멀까|\bhow far\b|\bfar (?:is|from|away)\b|how long (?:does it take |is it |is the drive )?(?:to (?:get|drive|go)|from)|多远|远吗|(?:开车|打车|过去)[^，。]{0,4}多久",
    "rain": r"비\s*(?:가|와|오|올|맞)|우천|우산|\brain|\bwet\b|雨",
    "stay": r"얼마나\s*(?:걸|머|있|봐)|몇\s*(?:시간|분)|소요|how long|多久|多长时间|几个小时",
    "fee": r"얼마(?!나)|요금|입장료|가격|비용|무료|공짜|돈\s*(?:내|드|받)|how much|\bfees?\b|price|\bcosts?\b|ticket|admission|\bfree\b|\bpay\b|门票|多少钱|价格|免费|费用|收费",
    "hours": r"몇\s*시|(?:여는|닫는|문\s*여는|문\s*닫는)\s*(?:시간|시각)|언제|운영|영업|마감|(?:문|몇\s*시에)\s*(?:을\s*)?(?:열|닫)|쉬는|휴무|휴관|열려|\bopen|\bclos|hours|what time|\bwhen\b|几点|开门|关门|营业|开放|休息|闭馆",
    "stroller": r"유모차|stroller|pram|婴儿车",
    "walking": r"무릎|다리가|계단|경사|가파|비탈|걷기|많이\s*걸|거동|knee|\bsteps\b|stairs|steep|\bwalk|膝盖|腿脚|台阶|楼梯|陡|走路|好走",
    "kids": r"아이|애들|애기|아기|어린이|유아|\bkids?\b|child|toddler|baby|孩|宝宝|儿童",
}
FACILITY = {  # 물음과 자료의 글에서 함께 찾는 말과 그 이름
    "stroller_rental": (r"(?:유모차|유아차)[^.!?]{0,12}(?:빌[리릴려]|대여|렌트|가격|요금|얼마)|(?:빌[리릴려]|대여)[^.!?]{0,8}(?:유모차|유아차)|\b(?:rent|borrow|hire|rental)\b[^.!?]{0,20}\b(?:strollers?|prams?|pushchairs?)|\b(?:strollers?|prams?|pushchairs?)\b[^.!?]{0,16}\b(?:rent(?:al)?s?|borrow|hire|available)\b|[租借][^，。]{0,4}(?:婴儿车|推车)|婴儿车[^，。]{0,4}[租借]", ("유모차 대여", "stroller rental", "婴儿车租借")),
    "parking": (r"주차|(?<![가-힣])차\s*(?:를|는|은)?\s*(?:어디(?:에|다|에다)?\s*)?(?:세우|세워|세울|대(?=[?\s]|야|요|$)|댈)|\bwhere (?:can|do|should) (?:we|i) (?:leave|put) (?:the|our|my) car\b|车[^，。]{0,3}停|\bparking\b|\bcar park\b|\bpark (?:the|my|our|a) car\b|\b(?:we|i|you|to) park\b|停车", ("주차", "parking", "停车")),
    "toilet": (r"화장실|\b(?:toilets?|restrooms?|bathrooms?)\b|洗手间|厕所|卫生间", ("화장실", "restroom", "洗手间")),
    "booking": (r"예약|예매|(?:표|티켓|입장권)[^.!?]{0,6}미리|미리\s*(?:표|티켓|입장권|사|끊)|\b(?:tickets?|buy|pay)\b[^.!?]{0,20}\b(?:in advance|beforehand|ahead of time)\b|(?:提前|事先|先)[^，。]{0,2}(?:买|购|订)|\bbook(?:ed|ing)?\b|\breserv\w+|预约|预订|订票", ("예약", "booking", "预约")),
    "pets": (r"반려|강아지|애견|고양이|\b(?:pets?|dogs?)\b|宠物|狗", ("반려동물", "pet", "宠物")),
    "boat": (r"배편|(?<![가-힣])배\s*(?:시간|표|가\s|는\s|를\s|몇|언제|타)|(?:마지막|첫)\s*배(?![가-힣])|여객선|\b(?:ferr(?:y|ies)|boats?)\b|渡轮|船", ("배편", "ferry", "渡轮")),
    "cafe": (r"카페|찻집|매점|\bcaf[eé]s?\b|咖啡", ("카페", "cafe", "咖啡馆")),
    "photo": (r"사진(?!전)|촬영|\bphotos?\b|\bpictures?\b|拍照|摄影(?!展)", ("사진 촬영", "photography", "拍照")),
    "locker": (r"짐|물품\s*보관|보관함|\b(?:lockers?|luggage)\b|行李|寄存", ("짐 보관", "luggage storage", "行李寄存")),
    "wifi": (r"와이파이|\bwi-?fi\b|无线网", ("와이파이", "Wi-Fi", "无线网络")),
    "wheelchair": (r"휠체어|\bwheel ?chairs?\b|轮椅", ("휠체어 이용", "wheelchair access", "轮椅通行")),
    "cash": (r"현금|\bcash\b(?! ?(?:back|cow))|现金", ("현금 결제", "paying in cash", "现金支付")),
    "card": (r"(?:신용|체크)\s*카드|카드\s*(?:로|도|는)?\s*(?:결제|계산|돼|되|받|가능)|알리페이|위챗\s*페이|\b(?:credit|debit) cards?\b|\b(?:accept|take|pay (?:by|with)) (?:a )?cards?\b|\b(?:alipay|wechat pay)\b|信用卡|银行卡|刷卡|支付宝|微信(?:支付|付款)|银联", ("카드 결제", "card payment", "刷卡和移动支付")),
    "halal": (r"할랄|\bhalal\b|清真", ("할랄 음식", "halal food", "清真餐饮")),
    "language": (  # 거기서 외국어가 통하는지. '영어 할 줄 알아?'처럼 이 서비스에 묻는 말은 넣지 않는다
        r"(?:영어|중국어|일본어|외국어)\s*(?:로\s*(?:된|적힌|쓰인)\s*)?(?:메뉴|안내|가이드|해설|설명|직원)|(?:직원|식당|음식점|가게|박물관|미술관)[^.!?]{0,14}(?:영어|중국어|일본어|외국어)|\b(?:english|chinese|japanese)[- ](?:menus?|signs?|guides?|audio|speaking|speakers?)\b|\b(?:staff|they|anyone|someone|people|restaurants?|waiters?)\b[^.!?]{0,16}\bspeak \w+|\bmenus? in (?:english|chinese|japanese)\b"
        r"|(?:中文|英文|英语|日语|日文|汉语)(?:菜单|服务|导游|讲解|说明|解说|语音)|(?:餐[厅馆]|饭店|店[员家里]|服务员|工作人员|员工|老板|当地人|有人|他们|她们|那[里儿边])[^，。！？]{0,6}(?:会|能|懂|可以)(?:不(?:会|能|懂))?(?:说|讲|听)?(?:中文|英文|英语|汉语|普通话)", ("외국어 안내", "foreign-language service", "外语服务"),
    ),
}
ALWAYS_HERE = ("parking", "toilet", "locker", "wifi", "stroller_rental")  # 어디인지 물어도 지금 들르는 곳을 두고 하는 말
ANYWHERE = ("cash", "card", "halal", "language")  # 곳마다 적힌 자료가 없어 한마디로 답하는 것
SEEK = r"추천|갈\s*만한|볼\s*만한|놀\s*만한|좋은\s*(?:곳|데)|어디|\bwhere\b|recommend|suggest|things to|\b(?:places?|spots?)\b|哪里|哪儿|哪些|推荐|好去处"  # 들르는 곳이 아니라 새로 갈 곳을 찾는 물음
SEEK_NEW = r"추천|갈\s*만한|볼\s*만한|놀\s*만한|좋은\s*(?:곳|데)|recommend|suggest|things to|推荐|好去处"  # '예약이 필요한 곳은 어디야?'는 들르는 곳 가운데 어디냐는 말이다
SEEK_EATERY = r"(?:식당|음식점|밥집|맛집)[^.!?]{0,6}(?:추천|알려|찾아)|(?:식당|음식점|밥집|맛집)\s*(?:은|이|도|좀)?\s*(?:있|없|어디)|\b(?:recommend|suggest|find|any|is there an?|are there)\b[^.!?]{0,20}\b(?:restaurants?|places? to eat)\b|\b(?:which|what) restaurants?\b|(?:推荐|有没有|哪[家些里])[^。]{0,10}(?:餐厅|餐馆|饭店)|(?:餐厅|餐馆|饭店)[^，。]{0,2}(?:推荐|有吗)"  # 일정에 있는 음식점이 아니라 새로 갈 음식점을 찾는 말
EATERY = r"식당|음식점|밥집|\b(?:the|our|that|this) restaurants?\b|餐厅|餐馆|饭店"  # 일정에 있는 음식점을 이름 없이 부르는 말
NO_ANSWER = (  # 모델이 답을 찾지 못했다는 말. 말마다 다르게 쓰니 정해 둔 한 문장으로 바꾼다
    r"(?:자료|정보|내용)(?:에|에는|에서는?|가|이|는|은|를|을|도)?\s*(?:나와\s*)?(?:없|있지\s*않|확인(?:되지|하지|할\s*수\s*없)|찾(?:지|을\s*수\s*없)|포함되(?:어\s*있)?지)|(?:자료|정보|내용)(?:만?으?로는?)\s*(?:알|답)[^.!?]{0,6}없"
    r"|\b(?:do not|don't|does not|doesn't) (?:have|contain|include|provide|give) (?:(?:that|this|any|the|such|enough|specific|detailed) ){0,2}(?:information|details?)\b|\b(?:information|data|facts)\]? (?:does not|doesn't|do not|don't) (?:say|mention|specify|include|cover|contain)\b|\bno (?:specific )?(?:information|details?|mention)\b|\bnot (?:mentioned|specified|provided|available|included) in the (?:data|facts|information)\b"
    r"|(?:资料|信息|事实)(?:中|里)?(?:并|暂)?(?:没有|未|无)(?:提[到及供]|说明|记载|包含|[^。！？]{0,14}(?:信息|资料|内容|说明))|(?:没有|暂无|未提供)(?:这方面|这个|该|相关|具体|任何)?的?(?:信息|资料)"
)
ASIDE = {  # 말은 나오지만 그것을 알려 주는 문장은 아닌 것. 주차장이 걸음의 시작일 뿐이거나 카페거리 옆 주차장 이야기다
    "parking": r"주차장에서|(?:to and )?from the parking lot|(?:从|往返)停车场", "cafe": r"카페\s*거리|\bcaf[eé] street\b|咖啡街",
}
TELLS = {"photo": r"사진[^.!?]{0,8}(?:찍|촬영|자리)|촬영|\bphoto spots?\b|\bphotograph(?:y|ing)?\b(?! exhibition)|\bphotos? (?:are|is) allowed\b|\b(?:for|take|taking) (?:\w+ )?(?:photos?|pictures?)\b|拍照|拍摄"}  # 물을 때보다 좁게 찾는 말. 'The pictures move'는 사진 촬영 이야기가 아니다
CAFE_NEAR = 30  # 차로 이만큼(분) 안에 있는 카페만 권한다
HAS_CAFE = r"카페(?!\s*거리)|찻집"
AT_STOPS = r"거기|거긴|그곳|들르는\s*(?:곳|데)|\bthere\s*[?.!]?\s*$|\bat (?:the|our|these|those) (?:stops?|places?)\b|那里|那儿"
NOTES = ("tip", "caution", "status_note", "rain_note", "kids_note", "kids_care", "walking_note", "closed_note", "summary")  # 자료에서 문장이 든 칸
RAIN_SAY = {"fine": ("비가 와도 볼 수 있습니다.", "works in the rain.", "下雨也能参观。"), "partial": ("비가 오면 일부만 보기 좋습니다.", "is only partly sheltered from the rain.", "下雨时只有一部分适合参观。"), "bad": ("비를 맞는 야외라 비가 오면 권하지 않습니다.", "is outdoors, so I would not suggest it in the rain.", "在户外，下雨时不建议去。")}
STROLLER_SAY = {"ok": ("유모차로 다닐 수 있습니다.", "is fine with a stroller.", "可以推婴儿车。"), "partial": ("유모차로는 일부 구간만 다닐 수 있습니다.", "is only partly accessible with a stroller.", "婴儿车只能走部分路段。"), "no": ("유모차로 다니기 어렵습니다.", "is not suitable for a stroller.", "不方便推婴儿车。"), "unknown": ("유모차로 다닐 수 있는지 확인하지 못했습니다.", "has no confirmed stroller information.", "能否推婴儿车尚未确认。")}
WALKING_SAY = {"easy": ("걷기 편한 곳입니다.", "is easy to walk around.", "路比较好走。"), "some": ("걷기 힘든 구간이 조금 있습니다.", "has a few harder stretches.", "有少量不好走的路段。"), "hard": ("걷기 힘든 곳이라 무릎이 불편하면 권하지 않습니다.", "is hard to walk around, so I would not suggest it for anyone with bad knees.", "不好走，膝盖不好的话不建议去。")}
RENTAL_SAY = {"yes": ("유모차를 빌릴 수 있습니다.", "has strollers to borrow.", "可以借用婴儿车。"), "free": ("유모차를 무료로 빌릴 수 있습니다.", "has free strollers to borrow.", "可以免费借用婴儿车。"), "no": ("유모차를 빌려주지 않습니다.", "has no strollers to borrow.", "不提供婴儿车租借。")}
RENTAL_FEE = ("빌리는 요금은 자료에 없습니다.", "The data does not say how much it costs.", "资料中没有租借费用。")
NO_BOOKING = ("예약 없이 갈 수 있습니다.", "can be visited without booking.", "无需预约。")
KIDS_SAY = [("어린아이에게는 맞지 않습니다.", "does not suit small children.", "不适合小孩。"), ("큰 아이라면 괜찮습니다.", "is fine for older children.", "适合大一点的孩子。"), ("아이와 함께 가기 좋습니다.", "is good for children.", "适合带孩子去。"), ("아이가 특히 좋아할 만합니다.", "is a favourite with children.", "孩子会特别喜欢。")]
FREE_ASK = r"무료|공짜|할인|아이|애들|아기|어린이|경로|도민|\d+\s*(?:살|세|개월)|\bfree\b|child|kids?\b|senior|discount|免费|孩|儿童|老人|优惠"
WHY_MISSING = r"왜\s*(?:없|빠|뺐|안\s*(?:넣|들어|가|보))|\bwhy (?:isn'?t|is(?: \S+){1,4} (?:not|missing)|did you (?:leave out|remove|drop|skip)|no\b|not\b)|为什么(?:没|不|去掉)|怎么没"
DAY_OFF = r"쉬는|휴무|휴관|\bclosed\b|day off|休息|闭馆"
FIND = r"갈\s*만한|볼\s*만한|놀\s*만한|추천|어디|뭐\s*(?:하|있|볼)|뭐가\s*있|있(?:어|나|을까|니)|좋은\s*(?:곳|데)|where\b|recommend|suggest|things to|(?:any|some) (?:good )?(?:places?|spots?)|哪里|哪儿|推荐|有什么|有没有"  # 갈 곳을 찾는 물음


def unknown_line(lang: str) -> str:
    return pick(("안내 자료에 없는 내용입니다.", "I do not have that information.", "资料中没有这方面的信息。"), lang)


def hotline(lang: str) -> str:
    return pick(("관광통역안내 전화 1330에 물어보세요.", "You can ask the Korea Travel Hotline, 1330.", "可以拨打韩国旅游咨询热线1330询问。"), lang)


def service(message: str) -> list[str]:
    """주차나 카드 결제처럼 시설과 편의를 물은 말인가. 배편은 따로 답한다."""
    return [k for k, (rx, _) in FACILITY.items() if k != "boat" and re.search(rx, message, re.I)][:2]


def service_answer(store: Store, plan: dict | None, message: str, lang: str) -> tuple[list[str], list[str]]:
    """이름을 대지 않고 시설이나 걷기 편한지를 물었을 때의 답과 그 답이 나온 곳. 일정이 있으면 지금 들르는 관광지를 두고 묻는 말로 본다."""
    has = lambda rx: bool(re.search(rx, message, re.I))  # noqa: E731
    asks = [k for k in service(message) if k != "cafe"] or [k for k in ("stroller", "walking") if has(ASPECT[k])][:1]
    if anywhere := [k for k in asks if k in ANYWHERE]:
        what = listing((pick(FACILITY[k][1], lang) for k in anywhere), lang)
        return [pick((f"{what} 정보는 자료에 없습니다.", f"The data has no information on {what}.", f"资料中没有{what}方面的信息。"), lang), hotline(lang)], []
    spots = [store.places[s["id"]] for s in plan["stops"] if s["kind"] == "place"] if plan else []
    if not spots or not all(k in ALWAYS_HERE or not has({"photo": FIND, "booking": SEEK_NEW}.get(k, SEEK)) for k in asks):
        return [], []
    out, ids = [], []
    for k in asks:
        lines, found = _over_plan(spots, k, lang)
        out, ids = out + lines, ids + found
        if k == "stroller_rental" and has(ASPECT["fee"]) and any(p.get(k) == "yes" for p in spots):
            out.append(pick(RENTAL_FEE, lang))
    return out, list(dict.fromkeys(ids))


AROUND_TOWN = rf"{rules.EATERY}|카페|\bcafes?\b|咖啡|택시|버스|근처|\b(?:taxi|cab|bus|near|around|shops?|hotels?)\b|出租车|打车|公交|巴士|附近"  # 'How much is a taxi to Seongsan?'의 성산은 동네다
FREE_ENTRY = r"무료|공짜|입장료\s*(?:가|는|도)?\s*(?:없는|안\s*(?:내|받))|\bfree\b(?! (?:time|parking|wi-?fi|day|afternoon|morning|evening|hours?|for (?:kids|children)|of (?!charge)))|\bno (?:entrance|entry|admission) fees?\b|免费|不(?:用|要)(?:门票|买票)"
WHICH = r"어디|어느|어떤|뭐|(?:곳|데|장소|관광지)\s*(?:은|는|이|가|도|만)?\s*(?:있|알려|없|어디|뭐|추천|\?|？|$)|\b(?:which|what|any|where|are there)\b|哪|有没有|什么"
BEST = r"제일|가장|최고|좋(?:은|아|을|지)|잘\s*(?:나오|나올)|\b(?:best|better|great|good|most|nicest|prettiest)\b|最|适合|好(?!吗)"
NOT_BEST = r"가능|되나|돼|허용|allowed?|permit|可以|能不能|能拍"  # 사진을 찍어도 되느냐는 물음
FOR_WHOM = {
    "photo": (r"사진(?!전)|인생\s*샷|\bphotos?\b|\bpictures?\b|\bphotogenic\b|拍照|出片", ("사진 찍기 좋은 곳", "best for photos", "适合拍照")),
    "kids": (r"아이|애들|아기|어린이|\bkids?\b|\bchild(?:ren)?\b|\btoddlers?\b|\bbab(?:y|ies)\b|\binfants?\b|孩子|小朋友|宝宝|小孩", ("아이와 가기 가장 좋은 곳", "best for children", "最适合带孩子去")),
}


WORST = r"(?:위험한|별로인|나쁜|안\s*좋은|안\s*맞는|힘든|지루한)\s+(?:곳|데|장소)(?!\s*(?:은|는)?\s*(?:말고|빼|제외))|\b(?:worst|least (?:suitable|good|fun)|most (?:dangerous|boring)|dangerous (?:stop|place|sight)s?)\b|\bbest way\b|最(?:不适合|不好|危险|差|无聊)"
NOT_BEST_OF = (  # 가장 나쁜 곳을 묻거나, 곳이 아니라 때나 방법이나 메뉴를 묻는 말. 좋은 곳을 대면 엉뚱한 답이 된다
    r"위험|별로|나쁜|나빠|안\s*(?:좋|맞)|힘든|힘들|못\s*(?:갈|가|들)|지루|\b(?:worst|dangerous|least|worse|risky|boring|bad)\b|不适合|不好|危险|最差|无聊"
    r"|\bbest (?:time|season|month)\b|시간|언제|점심|저녁|아침|(?<![가-힣])밥|메뉴|먹|\b(?:lunch|dinner|eat|food|menu)\b|几点|什么时候|吃"
)
PRICE_TOP = {  # 들르는 곳 가운데 요금이 가장 비싸거나 싼 곳을 묻는 말
    "dear": r"(?:제일|가장|최고로)\s*비싼|\b(?:most expensive|priciest|costliest)\b|最贵",
    "cheap": r"(?:제일|가장)\s*(?:싼|저렴)|\b(?:cheapest|least expensive)\b|最便宜",
}
ELDERS = r"부모님|어르신|할머니|할아버지|엄마|아빠|어머니|아버지|장모|장인|\b(?:parents|mom|mum|mother|dad|father|grand(?:ma|pa|parents|mother|father)|seniors?|elderly)\b|老人|父母|爸妈|妈妈|爸爸|爷爷|奶奶|长辈"
SUITS = r"만한|좋아하실|좋아할|맞는|어울|편한|\b(?:suit\w*|enjoy|like|love|easiest)\b"
SENIOR = r"어르신|경로|65\s*세|시니어|\bseniors?\b|老人|长者"
CHILD_TICKET = r"(?<![가-힣])표(?=\s|는|를|값|가|도|$)|티켓|요금|입장료|\b(?:tickets?|pay|fees?|charged?|cost)\b|门票|买票|收费|票"


NOT_ENTRY = r"짐|화장실|리필|셔틀|시식|보관|\b(?:luggage|bags?|toilets?|restrooms?|refills?|water|shuttle|samples?)\b|行李|厕所|洗手间|续杯|班车"
BUY_WHERE = r"(?:어디|어떻게)[^.!?]{0,8}(?:사|구매|끊|예매)|\b(?:where|how)\b[^.!?]{0,16}\b(?:buy|get|book|purchase)\b|(?:哪里|哪儿|怎么)[^，。]{0,4}买"
NOT_SIGHT_PRICE = r"메뉴|음식|방법|\b(?:menu|dish(?:es)?|way|transport\w*)\b|菜|怎么去"


def pick_answer(store: Store, cond: Conditions, plan: dict | None, message: str, lang: str, p: Parsed | None = None) -> tuple[list[str], list[str]]:
    """'무료인 곳은 어디야?', 'which stop is best for photos?'처럼 들르는 곳 가운데서 골라 달라는 물음. 일정이 없거나 다른 지역을 물었으면 무료로 들어가는 곳만 답한다."""
    has = lambda rx: bool(re.search(rx, message, re.I))  # noqa: E731
    if has(FACILITY["parking"][0]) or has(FACILITY["wifi"][0]):
        return [], []
    stops = [s["id"] for s in plan["stops"] if s["kind"] == "place"] if plan else []
    ages = [int(x) * 12 if i < 3 else int(x) for row in re.findall(rules.AGE, message, re.I) for i, x in enumerate(row) if x]
    if (has(FOR_WHOM["kids"][0]) or ages and min(ages) < 13 * 12) and (has(FREE_ENTRY) or has(CHILD_TICKET)) and not has(BUY_WHERE):
        if not stops and not has(WHICH) and not has(SEEK_NEW):
            return [pick(("어린이 요금과 무료로 들어가는 나이는 곳마다 다릅니다. 어느 곳이 궁금하신지 이름을 말씀해 주세요.", "Child fees and the age for free entry differ from place to place. Tell me which place you have in mind.", "儿童票价和免费年龄因景点而异，请告诉我您想了解哪个景点。"), lang)], []
        return _child_fees(store, stops, min(ages) if ages else None, lang) if stops else ([], [])
    if has(SENIOR) and has(FREE_ENTRY) and stops:
        return _senior_fees(store, stops, lang)
    if top := next((k for k, rx in PRICE_TOP.items() if has(rx)), None) if plan and not has(NOT_SIGHT_PRICE) else None:
        return _price_top(store, cond, plan, top, has(EATERY) or has(FOOD_COST), lang)
    for_baby = has(r"\banything\b[^.?!]{0,16}\bfor\b") and has(FOR_WHOM["kids"][0])  # 'Is there anything for the baby?'
    if not for_baby and not has(WHICH) or has(EATERY):
        return [], []
    if has(WORST) and not has(FREE_ENTRY):
        return [unknown_line(lang)], []  # 자료에는 어디가 나쁜지가 없다. 찾아본 곳을 대면 그곳이 나쁘다는 말이 된다
    if has(FREE_ENTRY) and not has(NOT_ENTRY):
        day = p.fields.get("day", cond.day) if p else cond.day
        regions = (p.fields.get("regions") or [m.value if m.kind == "area" else store.region_of(m.value) for m in p.mentions if m.kind in ("area", "town") and m.role != "avoid"]) if p else []
        free = lambda i: not store.places[i]["fee"]["adult"] and store.places[i]["fee"]["adult"] is not None or store.free_day(store.places[i], day)  # noqa: E731
        if stops and not regions and not has(SEEK_NEW):
            ids = [i for i in stops if free(i)]
            n = listing((store.name(i, lang) for i in ids), lang)
            if not ids:
                return [pick(("이 일정에는 요금 없이 들를 수 있는 관광지가 없습니다.", "No sight in this itinerary is free of charge.", "当前行程中没有免费的景点。"), lang)], []
            return [pick((f"이 일정에서 입장료가 없는 곳은 {n}입니다.", f"In this itinerary, {n} {'have' if len(ids) > 1 else 'has'} no entrance fee.", f"当前行程中，{n}免费入场。"), lang)], ids
        inside = regions or cond.regions
        ids = [i for i, q in store.places.items() if free(i) and (regions or i not in stops) and q["status"] == "open" and not store.closed_reason(q, day) and (not inside or store.region_of(i) in inside)]
        ids = sorted(ids, key=lambda i: -store.places[i]["popularity"])[:4]
        n = listing((store.name(i, lang) for i in ids), lang)
        return ([pick((f"입장료가 없는 곳으로는 {josa(n, '이', '가')} 있습니다.", f"Places with no entrance fee: {n}.", f"免费入场的地方有{n}。"), lang)], ids) if ids else ([], [])
    if has(NOT_BEST_OF) or not stops or has(NOT_BEST):
        return [], []
    kind = next((k for k, (rx, _) in FOR_WHOM.items() if has(rx)), None)
    them = has(r"他们|她们|\bthem\b")
    if not kind and (has(ELDERS) or them and not cond.children) and (has(BEST) or has(SUITS)) and not has(r"다른|새로|추천|\b(?:other|else|recommend|suggest)\b|别的|推荐"):
        kind = "easy"
    elif not kind and them and cond.children and has(BEST):
        kind = "kids"
    if not kind or kind != "easy" and (not has(BEST) and not for_baby or has(SEEK_NEW.replace("좋은\\s*(?:곳|데)|", "") + r"|대표|유명|\bfamous\b|有名|著名")):
        return [], []
    fits = {"photo": lambda q: "photo" in q["interests"], "kids": lambda q: q["kids_fit"] == 3, "easy": lambda q: q["walking"] == "easy"}[kind]
    ids = [i for i in stops if fits(store.places[i])]
    row, n = EASIEST if kind == "easy" else FOR_WHOM[kind][1], listing((store.name(i, lang) for i in ids), lang)
    if not ids:
        return [pick((f"이 일정에는 {josa(row[0], '으로', '로')} 꼽을 만한 데가 없습니다.", f"No stop in this itinerary stands out as {row[1]}.", f"当前行程中没有特别{row[2]}的地方。"), lang)], []
    return [pick((f"들르는 곳 가운데 {josa(row[0], '은', '는')} {n}입니다.", f"Of your stops, {n} {'are' if len(ids) > 1 else 'is'} {row[1]}.", f"行程中{row[2]}的是{n}。"), lang)], ids


EASIEST = "걷기 편한 곳", "easiest to walk around", "走起来最轻松"


def _child_fees(store: Store, stops: list[str], months: int | None, lang: str) -> tuple[list[str], list[str]]:
    """아이가 무료인 곳과, 요금을 내는 곳의 어린이 요금. months는 말한 나이를 달로 센 것이다."""
    fee = lambda i: store.places[i]["fee"]  # noqa: E731
    rows = [i for i in stops if fee(i)["child"] is not None]
    free = [i for i in rows if not fee(i)["child"] or months is not None and (fee(i).get("free_under") or 0) * 12 > months]
    out, n = [], listing((store.name(i, lang) for i in free), lang)
    if free:
        out.append(pick((f"이 일정에서 아이가 무료로 들어가는 곳은 {n}입니다.", f"In this itinerary, children enter {n} for free.", f"当前行程中，孩子可以免费进入{n}。"), lang))
    else:
        out.append(pick(("이 일정에는 아이가 무료로 들어가는 곳이 없습니다.", "No sight in this itinerary is free for children.", "当前行程中没有孩子免费的景点。"), lang))
    for i in [i for i in rows if i not in free][:4]:
        n, t, k = store.name(i, lang), won(fee(i)["child"], lang), fee(i).get("free_under")
        if k and months is None:
            out.append(pick((f"{josa(n, '은', '는')} 어린이 {t}이고 {k}살 미만은 무료입니다.", f"{n} costs {t} for a child and is free under age {k}.", f"{n}儿童票{t}，未满{k}岁免费。"), lang))
        else:
            out.append(pick((f"{josa(n, '은', '는')} 어린이 {t}입니다.", f"{n} costs {t} for a child.", f"{n}儿童票{t}。"), lang))
    return out, free


def _senior_fees(store: Store, stops: list[str], lang: str) -> tuple[list[str], list[str]]:
    """어르신 요금. 자료에는 요금 안내 글로만 있어 그 문장을 그대로 옮긴다."""
    out, ids = [], []
    for i in stops:
        note = (store.places[i]["fee"]["note"] or {}).get(lang) or ""
        if said := next((x for x in re.split(r"(?<=\.)\s+|(?<=。)", note) if re.search(r"65|경로|어르신|\bsenior|长者|老人", x)), None):
            n = store.name(i, lang)
            out.append(pick((f"{n} 요금 안내입니다. {said}", f"At {n}: {said}", f"{n}：{said}"), lang))
            ids.append(i)
    return out or [pick(("이 일정에 있는 곳의 어르신 요금은 자료에 없습니다. 매표소에서 확인해 주세요.", "My data has no senior prices for the stops in this itinerary. Please ask at the ticket office.", "资料中没有当前行程各景点的老年票价，请在售票处确认。"), lang)], ids


def _price_top(store: Store, cond: Conditions, plan: dict, top: str, meals: bool, lang: str) -> tuple[list[str], list[str]]:
    """들르는 곳 가운데 어른 한 사람 값이 가장 비싸거나 싼 곳."""
    kind = "meal" if meals else "place"
    each = {s["id"]: store.cost(s["id"], 1, 0, cond.day) for s in plan["stops"] if s["kind"] == kind}
    if not each:
        return [], []
    t = (max if top == "dear" else min)(each.values())
    ids = [i for i, v in each.items() if v == t]
    n, cost = listing((store.name(i, lang) for i in ids), lang), won(t, lang)
    word = pick({"dear": ("비싼", "most expensive", "最贵"), "cheap": ("저렴한", "cheapest", "最便宜")}[top], lang)
    be = "are" if len(ids) > 1 else "is"
    if not t:
        return [pick((f"들르는 곳 가운데 {n}에는 요금이 들지 않습니다.", f"Of your stops, {n} {be} free.", f"行程中{n}免费。"), lang)], ids
    return [pick((f"들르는 곳 가운데 가장 {word} 곳은 {n}입니다. 어른 한 사람에 {cost}입니다.", f"Of your stops, {n} {be} the {word}, at {cost} per adult.", f"行程中{word}的是{n}，大人每位{cost}。"), lang)], ids


def sun_answer(message: str, day: date, lang: str) -> list[str]:
    """해가 뜨고 지는 시각을 물었을 때."""
    rise, down = sun_times(day)
    d, out = day_text(day.isoformat(), lang), []
    if re.search(rules.SUNRISE_ASK, message, re.I):
        out.append(pick((f"{d}에 제주에서는 해가 {at(rise)}쯤 뜹니다.", f"On {d}, the sun rises in Jeju at about {at(rise)}.", f"{d}济州日出约在{at(rise)}。"), lang))
    if re.search(rules.SUNSET_ASK, message, re.I):
        out.append(pick((f"{d}에 제주에서는 해가 {at(down)}쯤 집니다.", f"On {d}, the sun sets in Jeju at about {at(down)}.", f"{d}济州日落约在{at(down)}。"), lang))
    return out


def cafe_answer(store: Store, cond: Conditions, plan: dict | None, message: str, lang: str) -> tuple[list[str], list[str]]:
    """일정이 있을 때 카페가 있느냐는 물음. 들르는 곳에 있으면 그곳을, 없으면 차로 가까운 곳을 댄다. 카페 이야기는 한국어 소개에 가장 많이 적혀 있어 어느 말로 물어도 그 글을 본다."""
    if not plan or not re.search(FACILITY["cafe"][0], message, re.I):
        return [], []
    serves = lambda p: p["interests"][0] == "cafe" or bool(re.search(HAS_CAFE, " ".join([p["fee"]["note"]["ko"], p["detail_ko"], *(p[k]["ko"] for k in NOTES if p.get(k))])))  # noqa: E731
    name = lambda i: store.name(i, lang)  # noqa: E731
    stops = [s["id"] for s in plan["stops"] if s["kind"] == "place"]
    if here := [i for i in stops if serves(store.places[i])]:
        n = listing(map(name, here), lang)
        return [pick((f"{n}에 카페가 있습니다.", f"There is a cafe at {n}.", f"{n}有咖啡馆。"), lang)], here
    none = pick(("들르는 곳의 카페 정보는 자료에 없습니다.", "The data has no cafe information for the stops in this itinerary.", "资料中没有行程各站的咖啡馆信息。"), lang)
    away = {i: min(store.minutes(s["id"], i) for s in plan["stops"]) for i, p in store.places.items() if i not in stops and p["status"] == "open" and serves(p) and not store.closed_reason(p, cond.day)}
    near = sorted((i for i, m in away.items() if m <= CAFE_NEAR), key=lambda i: (away[i], i))[:3]
    if not near or re.search(AT_STOPS, message, re.I):
        return [none], []
    n = listing((pick((f"{name(i)}({span(away[i], lang)})", f"{name(i)} ({span(away[i], lang)})", f"{name(i)}（{span(away[i], lang)}）"), lang) for i in near), lang)
    return [none, pick((f"차로 가까운 곳 가운데 카페가 있는 곳은 {n}입니다.", f"Places with a cafe a short drive away: {n}.", f"开车不远、有咖啡馆的地方有{n}。"), lang)], near


def eat_lines(store: Store, ids: list[str], lang: str) -> list[str]:
    """먹고 싶은 음식을 내는 곳이 어디냐는 물음에. 메뉴와 값과 여는 시각을 자료에서 그대로 읽는다."""
    out = []
    for i in ids[:3]:
        r = store.restaurants[i]
        n, menu, a = r[lang], r["menu"][lang], won(r["adult"], lang)
        out.append(pick((f"{n}의 대표 메뉴는 {menu}이고 1인 {a}입니다. {r['open']}부터 {r['close']}까지 엽니다.", f"{n} is known for {menu}, {a} per person, and is open from {r['open']} to {r['close']}.", f"{n}的招牌菜是{menu}，每人{a}，营业时间为{r['open']}至{r['close']}。"), lang))
        out += [pick((f"주소는 {r['address_ko']}입니다.", f"The address is {r['address_ko']}.", f"地址是{r['address_ko']}。"), lang)] * (len(ids) == 1)
    return out


def eatery_facility_line(message: str, lang: str) -> str:
    """음식점 자료에는 주차나 반려동물 칸이 없다."""
    what = listing((pick(FACILITY[k][1], lang) for k in service(message)), lang)
    return pick((f"음식점의 {what} 정보는 자료에 없으니 가기 전에 전화로 확인하세요.", f"The data has no {what} information for restaurants, so please call ahead.", f"资料中没有餐厅的{what}信息，去之前请先电话确认。"), lang)


def _over_plan(spots: list[dict], ask: str, lang: str) -> tuple[list[str], list[str]]:
    """들르는 곳마다 자료에 적힌 것 하나씩. 값이 같은 곳은 한 문장으로 묶고, 적힌 것이 없는 곳은 없다고 한 번만 밝힌다."""
    alike: dict[tuple, list[dict]] = {}  # 칸에 값이 있는 것: 유모차, 걷기, 예약이 필요 없는 곳
    out, ids = [], []
    for p in spots:
        if ask in ("stroller", "walking"):
            alike.setdefault((STROLLER_SAY if ask == "stroller" else WALKING_SAY)[p[ask]], []).append(p)
        elif ask == "stroller_rental":
            if p.get(ask):
                alike.setdefault(RENTAL_SAY[p[ask]], []).append(p)
        elif ask == "booking" and p["reservation"] == "none":
            alike.setdefault(NO_BOOKING, []).append(p)
        elif said := _sentences(p, ask, lang):
            n = p["name"][lang]
            out.append(said[0] if n in said[0] else pick((f"{n}: {said[0]}", f"{n}: {said[0]}", f"{n}：{said[0]}"), lang))
            ids.append(p["id"])
    for row, ps in alike.items():
        n, en = listing((p["name"][lang] for p in ps), lang), row[1]
        if len(ps) > 1:
            en = re.sub(r"^is ", "are ", re.sub(r"^has ", "have ", en)).replace("suggest it", "suggest them")
        out.append(pick((f"{josa(n, '은', '는')} {row[0]}", f"{n} {en}", f"{n}{row[2]}"), lang))
        ids += [p["id"] for p in ps]
    if ask == "walking":
        out += [p["walking_note"][lang] for p in spots if p["walking"] != "easy"][:2]
    what = pick(FACILITY[ask][1], lang) if ask in FACILITY else ""
    if not ids:
        return [pick((f"들르는 곳의 {what} 정보는 자료에 없습니다.", f"The data has no {what} information for the stops in this itinerary.", f"资料中没有行程各站的{what}信息。"), lang)], []
    if len(ids) < len(spots):
        out.append(pick((f"나머지 곳의 {what} 정보는 자료에 없습니다.", f"The data has no {what} information for the other stops.", f"资料中没有其余各站的{what}信息。"), lang))
    return out, ids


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


def wheelchair_ok(p: dict) -> bool:
    """휠체어로 다닐 수 있다고 적힌 곳."""
    said = p["walking_note"]["ko"]
    return p["walking"] == "easy" and "휠체어" in said and not re.search(r"제한|빌릴 수 없", said)


WHERE = {  # 어디로 가면 좋으냐고 물은 까닭: 첫마디 앞뒤와, 곳마다 붙일 자료의 칸
    "rain": (("비가 와도 볼 수 있는 곳으로", "Places that work even in the rain:", "下雨也能参观的地方有"), "rain_note"),
    "wind": (("모두 실내에 있어 바람을 피할 수 있는 곳으로", "Indoor places out of the wind:", "在室内、可以避风的地方有"), "summary"),
    "cold": (("모두 실내에 있어 추위를 피할 수 있는 곳으로", "Indoor places out of the cold:", "在室内、可以避寒的地方有"), "summary"),
    "hot": (("모두 실내에 있어 더위를 피할 수 있는 곳으로", "Indoor places out of the heat:", "在室内、可以避暑的地方有"), "summary"),
    "wheelchair": (("휠체어로 둘러볼 수 있는 곳으로", "Places you can get around in a wheelchair:", "可以坐轮椅参观的地方有"), "walking_note"),
    "stroller_rental": (("유모차를 빌릴 수 있는 곳으로", "Places with strollers to borrow:", "可以借用婴儿车的地方有"), ""),
    "any": (("많이 찾는 곳으로", "Places many visitors go to:", "很多人去的地方有"), "summary"),
}


def where_kind(message: str, weather: str | None) -> str:
    """갈 곳을 찾는 물음에서 따져야 할 것. 날씨나 휠체어 이야기가 없으면 'any', 갈 곳을 찾는 물음이 아니면 빈 문자열."""
    has = lambda rx: bool(re.search(rx, message, re.I))  # noqa: E731
    if not has(f"{FIND}|{rules.WHERE_GO}|{rules.WHAT_TO_DO}"):
        return ""
    if weather in ("rain", "rain-pm") or has(IF_RAIN + r"|비\s*(?:가|도)?\s*(?:오|온|와|올|내리)|(?<!not )(?<!n't )\brain(?:s|y|ing)?\b|(?<!不)下雨|雨天"):
        return "rain"
    for kind, rx in (("wind", r"바람|강풍|\bwind(?:y)?\b|刮风|大风|风(?:很|太)?大"), ("cold", r"(?<![가-힣])(?:춥|추[우운울워])|\b(?:cold|freezing|chilly)\b|(?<!别)冷"), ("hot", r"(?<![가-힣])(?:덥|더[우운울워])|\b(?:hot|heat)\b(?! (?:spring|chocolate|spot))|(?<!最)(?<!很)热(?!门|闹)")):
        if has(rx):
            return kind
    return next((k for k in ("stroller_rental", "wheelchair") if has(FACILITY[k][0])), "any" if has(f"{rules.WHERE_GO}|{rules.WHAT_TO_DO}") else "")


def where_lines(store: Store, ids: list[str], kind: str, lang: str) -> list[str]:
    """갈 곳을 찾는 물음의 답. 곳마다 그렇게 말할 까닭을 자료에서 붙인다."""
    (ko, en, zh), key = WHERE[kind]
    n, colon = listing((store.name(i, lang) for i in ids[:3]), lang), "：" if lang == "zh" else ": "
    text = lambda i: polite(store.places[i][key]["ko"]) if lang == "ko" else store.places[i][key][lang]  # noqa: E731
    return [pick((f"{ko} {josa(n, '이', '가')} 있습니다.", f"{en} {n}.", f"{zh}{n}。"), lang), *(store.name(i, lang) + colon + text(i) for i in ids[:3] if key and store.places[i].get(key))]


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
    if ask == "wheelchair" and not _sentences(p, ask, lang):  # 휠체어 이야기가 없으면 길이 어떤지라도 알린다
        return [pick((f"{josa(name, '을', '를')} 휠체어로 다닐 수 있는지는 확인하지 못했습니다.", f"Wheelchair access at {name} is not confirmed.", f"{name}能否使用轮椅尚未确认。"), lang), p["walking_note"][lang]]
    if ask == "stroller_rental" and p.get(ask):
        return [head + pick(RENTAL_SAY[p[ask]], lang)] + [pick(RENTAL_FEE, lang)] * (p[ask] == "yes" and bool(re.search(ASPECT["fee"], question, re.I)))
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
    out += [p["caution"][lang]] if p["caution"] else []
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


def _sentences(p: dict, ask: str, lang: str) -> list[str]:
    """주차나 화장실처럼 칸이 따로 없는 것은 자료의 글에서 그 말이 든 문장을 찾는다."""
    texts = [p["fee"]["note"][lang], *(p[k][lang] for k in NOTES if p.get(k))] + [polite(p["detail_ko"])] * (lang == "ko")
    return list(dict.fromkeys(s for t in texts for s in re.split(r"(?<=[.!?])\s+|(?<=。)", t) if s and re.search(TELLS.get(ask, FACILITY[ask][0]), re.sub(ASIDE.get(ask, r"(?!)"), "", s, flags=re.I), re.I)))[:2]


def _facility(p: dict, name: str, ask: str, lang: str) -> list[str]:
    found = _sentences(p, ask, lang)
    if ask == "booking" and p["reservation"] == "none":  # 글에 온라인 예매 이야기가 있어도 예약이 있어야 가는 곳은 아니다
        return [{"ko": josa(name, "은", "는") + " ", "en": name + " ", "zh": name}[lang] + pick(NO_BOOKING, lang), *found]
    if not found:
        what = pick(FACILITY[ask][1], lang)
        return [pick((f"{name}의 {what} 정보는 자료에 없습니다.", f"The data has no {what} information for {name}.", f"资料中没有{name}的{what}信息。"), lang)]
    lead = pick((f"{name} 자료에는 이렇게 적혀 있습니다.", f"Here is what the data says about {name}.", f"资料中关于{name}的说明如下。"), lang)
    return found if name in found[0] else [lead, *found]


def _restaurant(r: dict, head: str, ask: str, lang: str) -> list[str]:
    a, menu = won(r["adult"], lang), r["menu"][lang]
    if ask in FACILITY:  # 음식점 자료에는 시설 칸이 없다. 물어볼 곳을 알려 준다
        n, what = r[lang], pick(FACILITY[ask][1], lang)
        out = [pick((f"{n}의 {what} 정보는 자료에 없습니다.", f"The data has no {what} information for {n}.", f"资料中没有{n}的{what}信息。"), lang)]
        if r["phone"]:
            out.append(pick((f"식당 전화는 {r['phone']}입니다.", f"The restaurant's number is {r['phone']}.", f"餐厅电话是{r['phone']}。"), lang))
        return out + [hotline(lang)] * (lang != "ko" or ask == "language")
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
EACH = r"(?:1\s*인|한\s*(?:사람|명))\s*(?:당|에|앞|몫|[^.!?]{0,8}얼마)|인당|각자|\bper (?:person|head|adult)\b|\b(?:each (?:of us|person|one of us)|apiece|a head)\b|人均|每(?:个)?人|一个人"  # 한 사람 몫
WHOLE = r"전부|모두|합|총|전체|다\s*해서|\btotal\b|altogether|in all\b|everything|whole|总|一共|全部|合计"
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
    r"|(?:如果|要是|万一|假如)?下雨(?:了)?(?:的话|时)?[^。]{0,4}(?:怎么办|去哪|怎么安排|怎么样|能去|(?:能|可以)做什么)"
)
RAIN_ASK = r"(?:비|눈)\s*(?:가|는|도|이)?\s*(?:안\s*)?(?:와|와요|오나요|오나|오니|올까|올까요|온대|온대요|옵니까|내려|내리나요)\s*[?？]?\s*$|\b(?:will|is) (?:it|there) (?:be |going to )?(?:rain\w*|snow\w*)\b(?![^.!?]*\bif\b)|(?:下|有)(?:雨|雪)(?:吗|么|不|没)|会(?:不会)?下(?:雨|雪)"  # 비가 오면 어떻게 하느냐가 아니라 비가 오느냐고 물었다
SKY = r"(?:내일|모레|오늘|주말|그날|이따|오후|저녁|밤)[^.!?]{0,8}(?:비\s*(?:도|가|는)?\s*(?:안\s*)?(?:와|오|올|온)|눈\s*(?:이|도)?\s*(?:와|오|올))|날씨|\bweather\b|(?:will|is) it (?:going to )?rain|(?:明天|后天|今天|下午)[^。]{0,4}下雨|天气"
MEAL_AT = {"lunch": r"점심[^.!?]{0,8}(?:어디|뭐|언제|몇\s*시)|(?:where|what|when)[^.!?]{0,18}lunch|午(?:饭|餐)[^。]{0,4}(?:哪|什么|几点)", "dinner": r"저녁(?:은|은요|밥|식사)?[^.!?]{0,8}(?:어디|뭐\s*먹|언제\s*먹|몇\s*시에\s*먹)|(?:where|what|when)[^.!?]{0,18}dinner|晚(?:饭|餐)[^。]{0,4}(?:哪|什么|几点)"}
WHEN = r"(?:몇\s*시|언제)\s*(?:에|쯤|쯤에)?\s*(?:가(?!면)|도착|들러|들르|갈(?!\s*때)|닿)|몇\s*시\s*까지\s*(?:있|머|봐|보|놀)|(?:what time|when|until when) (?:do|will|are|should) we (?:get to|arrive|visit|go to|going to|reach|leave|at\b|there|be at|see)|几点(?:去|到|离开)"  # 일정에서 언제 들르는지
DRIVE_ASK = r"\bhow (?:long|far|much time)\b[^.!?]{0,24}\b(?:drive|driving|get to|get there|reach)\b|(?:가는\s*데|까지|차로)[^.!?]{0,10}(?:얼마나|몇\s*분|몇\s*시간)|(?:到|去|开车)[^。？?]{0,12}(?:多久|多长时间|几分钟)"  # 그곳까지 차로 얼마나 걸리는지
STAYS_THERE = r"머무|머물|있어|\b(?:stay|spend)\b|待|停留|玩|逛"
LENGTH = r"얼마나\s*(?:머|있|봐|보)|몇\s*시간\s*(?:이나\s*)?(?:머|있|봐|보)|how long (?:do|will|are) we (?:stay|spend|there|be at|at\b|in\b)|(?:待|停留|玩)多(?:久|长)"


def stop_line(store: Store, s: dict, lang: str, inside: bool = False) -> str:
    """언제 도착해 얼마나 머무는지. inside면 일정에 있다는 말부터 한다."""
    n, a, b, t = store.name(s["id"], lang), at(s["start"]), at(s["end"]), span(s["end"] - s["start"], lang)
    if inside:
        return pick((f"{josa(n, '은', '는')} 지금 일정에 있습니다. {a}에 도착해 {b}까지 머뭅니다.", f"{n} is in the itinerary, from {a} to {b}.", f"{n}在当前行程中，{a}到达，{b}离开。"), lang)
    return pick((f"{n}에는 {a}에 도착해 {b}까지 {t} 머뭅니다.", f"You are at {n} from {a} to {b}, {t} in all.", f"{a}到达{n}，停留{t}，{b}离开。"), lang)


def leads(question: str) -> str:
    """주차나 유모차 같은 말이 섞였어도 정작 물은 것은 일정에 대한 것인 물음: 비용(cost), 끝나는 시각(end), 비가 올 때(rain). 아니면 빈 문자열."""
    has = lambda rx: bool(re.search(rx, question, re.I))  # noqa: E731
    if has(IF_RAIN):
        return "rain"
    if has(OF_PLAN["end"]):
        return "end"
    money = has(EACH) and has(f"{HOW_MUCH}|{ASPECT['fee']}") or has(OF_PLAN["cost"])
    return "cost" if money and (has(WHOLE) or has(EACH) or not service(question)) or has(HOW_MUCH) and has(f"{TICKETS}|{FOOD_COST}") else ""


def each_lines(cond: Conditions, plan: dict, kind: str, lang: str) -> list[str]:
    """한 사람에 얼마인지. 아이는 요금이 달라 함께 가면 평균으로 말한다."""
    total, n = plan["totals"][kind], cond.adults + cond.children
    step = 100 if cond.children else 1  # 평균은 어림한 값이니 백 원 단위로 말한다
    who, one, all_in = party(cond.adults, cond.children, lang), won(round(total / n / step) * step, lang), won(total, lang)
    what = {"cost": ("비용", "cost", "费用"), "tickets": ("입장료", "ticket cost", "门票"), "meals": ("식비", "meal cost", "餐费")}[kind]
    if cond.children:
        return [pick((f"아이는 요금이 달라 평균으로 셈하면 {josa(what[0], '은', '는')} 한 사람에 {one}쯤입니다. {josa(who, '이', '가')} 모두 {all_in}입니다.", f"Children pay different prices, so on average the {what[1]} is about {one} per person. For {who}, it is {all_in} in total.", f"孩子的价格不同，平均每人{what[2]}约{one}。{who}一共{all_in}。"), lang)]
    return [pick((f"{josa(what[0], '은', '는')} 한 사람에 {one}입니다. {josa(who, '이', '가')} 모두 {all_in}입니다.", f"The {what[1]} is {one} per person. For {who}, it is {all_in} in total.", f"每人{what[2]}{one}。{who}一共{all_in}。"), lang)]


def plan_answer(store: Store, cond: Conditions, plan: dict, question: str, about: list[str], lang: str, extra: list[str] = [], was: dict | None = None) -> tuple[list[str], list[str]]:
    """일정 자체에 대한 물음이면 일정표에서 읽은 답과 거기 나오는 곳. 아니면 빈 목록. extra는 물어본 곳이 일정에 없는 까닭, was는 바로 앞에 보이던 일정이다."""
    has = lambda rx: bool(re.search(rx, question, re.I))  # noqa: E731
    say = lambda s, *row: ([pick(row, lang)], [s["id"]] if s else [])  # noqa: E731
    stops = {s["id"]: s for s in plan["stops"]}
    here = [stops[i] for i in dict.fromkeys(about) if i in stops]
    if here and has(DRIVE_ASK) and not has(STAYS_THERE):
        return [_drive(store, cond, plan, s["id"], store.name(s["id"], lang), lang) for s in here[:2]], [s["id"] for s in here]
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
    if has(EACH) and cond.adults + cond.children > 1 and has(f"{HOW_MUCH}|{ASPECT['fee']}"):
        part = {(True, False): "tickets", (False, True): "meals"}.get((has(TICKETS), has(FOOD_COST)), "cost")
        if plan["totals"][part]:
            return each_lines(cond, plan, part, lang), []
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


RIGHT_NOW = r"오늘|지금(?!\s*(?:일정|코스))|현재|\btoday\b|\b(?:right )?now\b|今天|现在"


def wind_line(store: Store, cond: Conditions, lang: str) -> list[str]:
    """바람이 센지 물었을 때 예보에 적힌 세기."""
    if source(store, cond) != "forecast":
        return []
    w = [store.sky("forecast", cond.day, main_region(store, cond))["wind"][h] for h in daytime(cond)]
    n = f"{max(w):.0f}"
    if max(w) >= store.wind_ms:
        return [pick((f"바람은 가장 셀 때 초속 {n}m로 강하게 불 것으로 보입니다.", f"Strong wind is expected, up to {n} m/s.", f"预计风较大，最大风速每秒{n}米。"), lang)]
    return [pick((f"바람은 가장 셀 때 초속 {n}m로 강하지 않습니다.", f"The wind is not strong, at most {n} m/s.", f"风不大，最大风速每秒{n}米。"), lang)]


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
    (r"(?:예약|예매)\s*(?:도\s*|을\s*)?(?:좀\s*|대신\s*)*(?:해(?!야)|부탁|가능|돼|되)|\b(?:can you|please|could you)\s+(?:book|reserve)|\bbook (?:me|us|it|a)\b|(?:帮|请)[^。]{0,4}(?:预订|预约|订)", ("예매나 예약은 해 드리지 못하고 일정만 짜 드립니다.", "I cannot make bookings; I only plan the itinerary.", "我不能代为预订，只能安排行程。")),
    (r"(?:숙소|호텔|펜션|게스트하우스|게하|리조트|민박)(?!\s*(?:근처|주변|앞|옆|에서|까지|로|으로))[^.!?]{0,8}(?:추천|알려|찾아|어디|있(?:나|을까|니|어\s*[?？]))|(?:recommend|suggest|find)(?:(?!\b(?:near|close to|around|by)\b)[^.!?]){0,20}(?:hotel|guesthouse|place to stay|accommodation)|where (?:should|can|do) we (?:stay|sleep)|(?:推荐|找)[^。]{0,6}(?:酒店|住宿|民宿)(?!附近|旁边|周围)|(?:酒店|住宿|民宿)(?!附近|旁边|周围)[^。]{0,4}(?:推荐|哪)", ("숙소는 안내하지 않습니다. 관광지와 음식점만 안내합니다.", "I do not cover hotels, only attractions and restaurants.", "暂不提供住宿信息，只介绍景点和餐厅。")),
    (r"(?:렌터카|렌트카|(?<![가-힣])차)(?:는|를|을)?\s*(?:어디서\s*)?(?:빌릴|빌리는|예약|추천|업체|얼마|요금|가격)|(?:버스|택시)\s*(?:시간|노선|번호|요금|비|불러|타는)|(?:버스|대중교통)(?:로|\s*타고)[^.!?]{0,10}(?:얼마나|몇\s*분|걸리|걸려|갈\s*수)|\brental car\b|\brent a car\b|\bbus(?:es)? (?:times?|timetable|schedule|route|run)|\b(?:by|take|catch|ride) (?:a |the )?(?:bus|public transport(?:ation)?)\b|\bcall (?:me |us )?a (?:taxi|cab)|(?<!没)(?<!没有)租车|公交|" + rules.NO_CAR, ("렌터카와 대중교통은 안내하지 않습니다. 이동시간은 자동차 기준입니다.", "I do not cover rental cars or public transport. Travel times are by car.", "暂不提供租车和公共交通信息，车程按自驾计算。")),
    (rf"(?:{PORTS})[^.!?。]{{0,16}}(?:배(?![가-힣])|배[는를가편]|여객선|페리|\bferr|\bboat|船|渡轮)|(?:배편|배로|배는|여객선|페리|\bferr\w+|\bboats?\b|船|渡轮)[^.!?。]{{0,24}}(?:{PORTS})|(?:항공권|항공편|비행기\s*(?:표|편))[^.!?]{{0,10}}(?:얼마|알려|추천|찾아|있|언제|몇\s*시|가격|요금|싼)|(?:how much|find|search|cheap\w*|price)[^.!?]{{0,24}}\b(?:flights?|airfares?|plane tickets?)\b|机票", ("항공편과 육지를 오가는 배편은 안내하지 않습니다.", "I do not cover flights or ferries to the mainland.", "暂不提供航班和往返陆地的船班信息。")),
]
EXPORT = (  # 일정을 내보내는 일. '사진 저장'이나 'save it for last'처럼 다른 뜻으로 쓰는 말은 넣지 않는다
    r"(?:카톡|카카오톡)[^.!?]{0,12}(?:보내|보낼|공유|전송|전달|줘)|(?:일정|코스|계획|이거|이걸|이것)(?:표|을|를|도|좀|\s)*[^.!?]{0,14}(?:공유|저장|인쇄|프린트|출력|다운로드|내보내|캡처)|(?:일정|코스|계획|이거|이걸)(?:표|을|를|도|좀|\s)*(?:\S{1,8}(?:에게|한테|로)\s*)?(?:보내\s*(?:줘|주|줄)|보낼\s*수)|(?:문자|메일)로\s*(?:좀\s*)?보내"
    r"|\b(?:share|save|print(?: out)?|export|download|e-?mail|text|send|forward)\b(?: (?:me|us))?(?: (?:this|the|my|our))? (?:whole |full )?(?:plan|itinerary|schedule)\b|\b(?:send|e-?mail|text|forward) .{0,20}\b(?:plan|itinerary) to\b"
    r"|(?:分享|转发|发送|保存(?!完)|打印|导出|下载)(?!一?(?:个|条|些|份|下))[^，。！？]{0,6}(?:行程|计划|路线)|(?:行程|计划|路线)[^，。！？]{0,6}(?:分享|转发|发给|发到|发送|保存(?!完)|打印|导出|下载|存下)|发(?:到|给)[^，。]{0,4}(?:微信|朋友|邮箱)",
    ("일정을 보내거나 저장하는 기능은 없습니다. 화면을 캡처해 두세요.", "I cannot send or save the itinerary. Please take a screenshot to keep it.", "暂不支持发送或保存行程，请截图留存。"),
)
EXPORT_IT = r"\b(?:share|save|print|export|download|send|forward) (?:this|it)\b(?! (?:place|one|spot|stop|for (?!me\b|us\b|my\b|our\b)|till|until))"
DISHES = r"|".join(rules.FOOD_WORDS.values()) + r"|\b(?:dish(?:es)?|portions?|menu|plates?|meals?|food)\b"  # 'can we share it?'가 음식을 나눠 먹는다는 말인지 본다


def beyond(message: str, lang: str, plan: bool = True) -> list[str]:
    """할 수 없는 일을 부탁했으면 그렇다고 밝힌다. 내보낼 일정이 없으면 '分享一个行程'은 짜 달라는 말이다."""
    has = lambda rx: bool(re.search(rx, message, re.I))  # noqa: E731
    row = next((row for rx, row in BEYOND if has(rx)), None) or (EXPORT[1] if plan and (has(EXPORT[0]) or has(EXPORT_IT) and not has(DISHES)) else None)
    return [pick(row, lang)] if row else []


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


def asking(message: str) -> bool:
    """정말 묻는 말인가. '주차도 편했어 고마워'나 '숙소는 이미 예약했어'는 시설을 물은 것이 아니다."""
    return bool(re.search(r"[?？]", message)) or not courtesy(message) and bool(re.search(rf"{rules.ASK}|정보|알려|좀\s*[.!]?$|\b(?:tell|show|let) (?:me|us)\b|告诉|(?:있|없|돼|되|가능)(?:어|나|니|을까|해)?요?[\s.~]*$", message, re.I))


INTRO = ("제주 하루 일정을 짜 드리는 AI 여행 비서입니다.", "I am an AI travel assistant that plans one-day itineraries in Jeju.", "我是为您安排济州一日行程的AI旅行助手。")
ONLY_JEJU = ("제주의 관광지와 음식점, 하루 일정만 안내합니다.", "I only cover sights, restaurants and one-day itineraries in Jeju.", "我只介绍济州的景点、餐厅和一日行程。")
START = ("누구와, 어느 지역을, 몇 시까지 둘러보실지 알려 주시면 일정을 짜 드리겠습니다.", "Tell me who is travelling, which part of Jeju, and until what time, and I will plan the trip.", "请告诉我和谁同行、想去济州哪个区域、玩到几点，我来为您安排行程。")
ADJUST = ("지금 일정에서 바꾸고 싶은 점이 있으면 말씀해 주세요.", "Tell me if you would like to change anything in the itinerary.", "想调整当前行程的话，请告诉我。")


def off_topic(message: str) -> bool:
    has = lambda rx: bool(re.search(rx, message, re.I))  # noqa: E731
    return not has(rules.JEJU) and (rules.other_city(message) or has(rules.OFF_TOPIC))


def about_me(message: str) -> bool:
    """이 서비스가 누구이고 무엇을 하는지 물었거나 제주 여행과 상관없는 말인가. 늘 같은 말로 답한다."""
    return bool(re.search(f"{rules.CAPABLE}|{rules.WHO_ARE_YOU}", message, re.I)) or off_topic(message)


def template_chat(message: str, lang: str, plan: dict | None = None) -> list[str]:
    """인사와 잡담에 답한다."""
    if about_me(message):
        return [pick(ONLY_JEJU if off_topic(message) else INTRO, lang), pick(ADJUST if plan else START, lang)]
    if re.search(THANKS, message, re.I):
        return [prompts.EXAMPLE["chat"][lang][1]]
    told = beyond(message, lang, bool(plan))
    if told:
        return told
    if plan and re.search(HELLO, message, re.I):
        return [pick(("안녕하세요. 지금 일정에서 바꾸고 싶은 점이 있으면 말씀해 주세요.", "Hello. Tell me if you would like to change anything in the itinerary.", "您好。想调整当前行程的话，请告诉我。"), lang)]
    return [ask_back(lang)] if plan else [pick((
        "누구와, 어느 지역을, 몇 시까지 둘러보실지 알려 주시면 일정을 짜 드리겠습니다.",
        "Tell me who is travelling, which part of Jeju, and until what time, and I will plan the trip.",
        "请告诉我和谁同行、想去济州哪个区域、玩到几点，我来为您安排行程。",
    ), lang)]
