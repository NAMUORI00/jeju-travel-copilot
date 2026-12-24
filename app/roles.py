"""찾은 말마다 이 글에서 무슨 뜻으로 썼는지 규칙으로 짐작한다.

뚜렷한 근거가 있으면 sure를 켜고, 근거가 약하면 그 글에서 가장 그럴듯한 쓰임을 고른다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import rules
from .mentions import Mention

# 마디를 끊는 자리. 한국어는 이음 어미 뒤, 영어는 접속사 앞, 중국어는 쉼표에서 끊는다
CUT = re.compile(
    r"(?:\.(?!\d)|[!?。！？…\n;；])|[ㅋㅎㅠㅜ]+|~+(?=\s|$)|[,，、](?!\d)|(?<=[가-힣])(?:는데|은데|인데|한데|던데|지만|거든요?|구요|고요|(?<![하그라최다냐자이])고(?!\s*(?:싶|있|노는|노니|다니|나서|나면|와서))|며|면서)(?=[\s,.~]|$)|(?<=[一-鿿])\s+(?=[一-鿿])"
    r"|(?<!\banywhere)(?<!\banything)(?<!\beverywhere)(?<!\beverything)\s(?=but\b)|\s(?=(?:so|because|since|while|though|although|then|and (?:i|we|the|then|my|our|it|she|he|they|maybe|no|not|absolutely|lunch|dinner))\b)", re.I,
)


@dataclass
class Around:
    """말 하나의 둘레. before와 after는 같은 마디 안, far_before와 far_after는 글 전체다."""

    before: str
    after: str
    far_before: str
    far_after: str


def around(text: str, m: Mention) -> Around:
    begin, end = 0, len(text)
    for c in CUT.finditer(text):
        if c.end() <= m.a:
            begin = c.end()
        elif c.start() >= m.b + (2 if re.match(r"[고며]", c.group()) else 0):
            end = c.end()
            break
    return Around(text[begin : m.a], text[m.b : end], text[: m.a], text[m.b :])


def has(rx: str, s: str) -> bool:
    return bool(re.search(rx, s, re.I))


# 원함과 싫음 ---------------------------------------------------------------

NO_KO = (
    r"못\s*버티|못\s*견디|말고|빼|뺄|싫|별로|제외|질색|관심\s*(?:도\s*)?없|지겨|지겹|질렸|질려|물려|물렸|지루|하품|졸려|졸리|그만|됐(?:고|어|습|네|음)|필요\s*없|없이|없는|없었으면|안\s*(?:좋아|먹|가|드|되|돼|맞|볼|갈|타|하|맵)|못\s*(?:먹|가|걷|걸|타|하|올라|드|봐|참)"
    r"|(?:만|만\s*)?\s*아니면|알러지|알레르기|두드러기|불가|금지|무리|힘들|힘드|부담|결사반대|반대|피하|피해|무서|욕먹|극혐|노잼|재미\s*없|다녀서|빼고|패스|사양|자제|제발\s*그만|질린|신물"
)
YES_KO = r"좋(?!지\s*않|진\s*않)|싶|원해|원하|추천|넣|부탁|가자|갈래|가볼|보고\s*(?:와|오|가|나)|위주|땡|당기|끌리|꼭|최고|가능|괜찮|찾|먹자|먹을래|어때|있는\s*(?:데|곳)|보여|해\s*주|느긋|메인|미쳐|빠져|환장"
NO_EN_BEFORE = r"\b(?:no|not|never|without|hates?|avoid|skip|allerg\w+|sick of|tired of|bored (?:of|by|with|in)|nothing|nobody|none|neither|enough|can'?t|cannot|cant|don'?t|dont|doesn'?t|didn'?t|won'?t|isn'?t|aren'?t|rather not|instead of|rather than|over|except|less|puts? off|fed up with|scared of)\b"
NO_NOT = r"not only|can'?t (?:function|live|do|survive|go|start|leave)[^.!?]{0,20}without|can'?t (?:wait|get enough|stop)|don'?t mind|don'?t (?:want|like) to miss|not to miss|no problem|not sure|why not|wouldn'?t mind|don'?t forget"
NO_EN_AFTER = r"^(?:s|es)?\s*(?:is|are|was|were|'s)?\s*(?:out\b(?! (?:east|west|south|north|of|in|at|on|there|here|and about))|no need|not |isn'?t|aren'?t|bor(?:e|es|ing)|makes? (?:me|us|him|her|them)|puts? (?:me|us|him|her)|kills?|no thanks|can (?:go|wait)|allerg|overrated|not for)|^[^.!?,]{0,6}allerg|^[^.!?,]{0,12}\b(?:no need|not needed|isn'?t|aren'?t|doesn'?t|don'?t)\b"
NO_ZH_BEFORE = r"(?:天天(?:都)?吃|莫|甭|勿|(?<!能)(?<!可)(?<!要)不(?!过|错|仅|光|只|如|管|知)|(?<!特)别|没(?!关系|问题|想到)|讨厌|腻|烦|怕|除了|免|戒|避开|少)[^，。！？]{0,5}$"
NO_ZH_AFTER = r"^[^，。！？]{0,10}?(?:sian|不(?:吃|要|去|想|行|能|可以|用|碰|喜欢|感|爱|排|看|太|合|了)|(?<!特)别|免|算了|腻|烂|过敏|没兴趣|放过|饶|撤|就算|受不了|吃不了|头疼|起疹|疹子|无聊|没意思|拉倒|够了|怕)"
ONCE = r"원래|처음엔|본래|하려다|할까\s*했|볼까\s*했|가려다|本来|原来|原本|was going to|were going to|originally|thought about|used to"
EATEN_AFTER = r"^[^.!?。！？]{0,10}?(?:먹었|먹고\s*(?:왔|나)|먹어\s*봤)|^[^.!?]{0,6}(?:already|yesterday|earlier)|^[^，。]{0,4}(?:吃过|吃完)"
EATEN_BEFORE = r"(?:방금|아까|어제도?|벌써|이미|just (?:had|ate)|already (?:had|ate)|\bhad|\bate)\s*(?:some\s+|a\s+|a bowl of\s+)?$|(?:吃完|吃过|刚吃|吃了|都在吃)[^，。]{0,4}$"


def disliked(m: Mention, c: Around) -> bool | None:
    """싫다고 했으면 True, 바란다고 했으면 False, 어느 쪽도 뚜렷하지 않으면 None."""
    if re.search(r"[가-힣]", c.before[-12:] + m.text + c.after[:12]):
        no, yes = re.search(NO_KO, c.after), re.search(YES_KO, c.after)
        if no and (not yes or no.start() <= yes.start()):
            return True
        return False if yes else None
    if re.search(r"[一-鿿]", m.text + c.before[-4:] + c.after[:4]):
        if re.search(NO_ZH_BEFORE, c.before) or re.search(NO_ZH_AFTER, c.after):
            return True
        return False if has(r"想|要|喜欢|爱|最好|找|看|迷|超|安排|加|好(?!像)", c.before + c.after[:8]) else None
    no = [x for x in re.finditer(NO_EN_BEFORE, c.before, re.I)]
    if no and not has(NO_NOT, c.before) and not has(r"\b(?:but|just|love|want|like|prefer|rather)\b", c.before[no[-1].end() :].replace("rather not", "")):
        return True
    if has(NO_EN_AFTER, c.after):
        return True
    return False if has(r"\b(?:love|like|want|prefer|enjoy|into|keen|fancy|please|must|obsessed|mad|crazy|need|fond|would be|(?:would |will )?suits?|works?|is fine|are fine|(?:is|are) ok(?:ay)?)\b", c.before + c.after) else None


def taste(text: str, m: Mention, c: Around, asked: bool = True) -> tuple[str, bool]:
    if m.value == "vegetarian" and not has(r"^\s*(?:은|는)?\s*(?:말고|싫|아니)", c.after):
        return "want", True  # '채식이라 고기는 안 먹어요'
    if has(r"^[^.!?]{0,60}?(?:그건|그거는?|그런\s*(?:데|건)는?)\s*(?:포기|빼|패스|접|안\s*가|됐)|^[^.!?]{0,24}먹었\S{0,6}\s*(?:오늘은|이제|이번엔)\s*(?:됐|그만|패스|빼|말고)", c.far_after) and has(r"[가-힣]", m.text):
        return "avoid", True  # '박물관을 좋아하는데 … 그건 포기했어요', '흑돼지는 어제 먹었으니까 오늘은 됐고'
    if m.kind == "food" and has(r"(?:점심|저녁)\s*(?:은|엔|에는|:)?\s*$", c.before) and has(r"^\s*(?:집|구이|요리)?\s*(?:[!.~ㅋㅎ]|$)", c.after):
        return "want", True  # '저녁은 흑돼지!'
    if m.kind == "food" and has(r"^\s*(?:이)?면\s*(?:돼|되|충분|괜찮)|^(?:就|也)(?:行|好|可以)", c.after):
        return "want", True  # '그냥 돼지고기면 돼'
    if m.kind == "food" and (re.search(EATEN_AFTER, c.after) or re.search(EATEN_BEFORE, c.before, re.I)):
        return "other", True
    if has(ONCE, c.before):
        return "other", False
    if m.value == "sea" and (has(r"^\s*(?:view|전망|뷰|景)", c.after) or has(r"내려다|창밖", c.before + c.after)) and has(r"호텔|숙소|방|층|hotel|booked|room|floor|酒店|房", c.far_before[-60:] + c.after):
        return "other", False  # 숙소에서 보이는 바다다
    if m.value == "walk" and (has(r"(?:못|잘|오래|많이)\s*$", c.before) or has(r"^걷는\s*(?:건|게|거)[^.!?]{0,10}(?:잘|힘|어려|무리)|^걸(?:으세요|으셔|으시|으니|을\s*수)", m.text + c.after)):
        return "other", True  # 걸을 수 있는지를 말한 것이지 산책을 바란 것이 아니다
    if m.kind == "taste" and (has(r"^[^.!?]{0,14}(?:끝났|봤|보고\s*왔|했었|갔었)", c.after) or has(r"\b(?:sat|sitting|stuck|waiting|now)\b[^.!?]{0,10}\b(?:in|at) (?:a|the|this)\s*$", c.before)):
        return "other", True
    if re.search(r"아니면\s*(?:안|못)", c.after):
        return "want", True
    if has(r"\b(?:other than|anything but)\s+(?:the\s+)?$", c.before):
        return "avoid", True  # 'something other than seafood'
    no = disliked(m, c)
    if no is None and m.kind == "food" and not has(r"^[^.!]{0,40}[?？]", c.far_after) and (
        has(r"(?:점심|저녁)\s*(?:은|엔|에는|:)?\s*$", c.before) and has(r"^\s*(?:집|구이|요리)?\s*,", c.after)
        or has(r"^\s*(?:\w+\s+)?for (?:lunch|dinner|supper)\b", c.after) or has(r"(?:[午晚中][饭餐])\s*(?:就|想|要)?吃?\s*$", c.before) and has(r"^\s*(?:店|吧)?\s*(?:[，、,。！!；;]|$)", c.after)
    ):
        return "want", True  # '점심은 돈가스, 저녁은 흑돼지', 'pork cutlet for lunch', '晚餐吃黑猪肉'
    if no is None:
        return ("want" if asked else "other"), False
    return ("avoid" if no else "want"), True


# 시각 ----------------------------------------------------------------------

FLY = r"비행기|항공편|뱅기|이륙|공항\s*리무진|\bflights?\b|\bplane\b|\bfly(?:ing)?\b|\btake[- ]?off\b|航班|飞机|起飞|机票|飞(?!盘)"
FLY_IN = r"내려온|내려오|온대|온다|오는\s*비행기|도착|착륙|내려|\bland(?:s|ing)?\b(?! back)|\barriv\w+|\bget(?:s|ting)? in\b|落地|抵达|到(?:达)?(?=济州|机场)|下飞机|飞机[^，。]{0,3}(?:到|落)|^\s*(?:左右)?\s*飞机(?:才|就)?到"
WAS_FLIGHT = r"^\s*(?:비행기|항공편|뱅기)\s*(?:였|이었|탔|타고\s*(?:왔|와|온)|로\s*(?:왔|온|와서|도착(?:했|한)))|^\s*(?:flight|plane) (?:was|got|had|landed)\b"  # 이미 타고 온 비행기
MEETING = r"회의|미팅|행사|결혼식|수업|세미나|학회|컨퍼런스|워크숍|출장|교육|근무|\b(?:conference|meeting|class|work|shift|event|wedding|seminar|workshop|training)\b|会议?(?!说|讲|下|有|不)|课|活动|培训|婚礼"  # 끝난 뒤에 나설 일
APPOINTMENT = (  # 시각 뒤에 오는 약속과, 시각 앞에 오는 약속. 그 전에 마쳐야 한다
    r"^\s*(?:에|에는|부터)?\s*(?:[가-힣]{1,6}\s)?(?:회의|미팅|수업|세미나|결혼식|약속)(?:이|가|도)?\s*(?:있|잡|라|이라|여서|예정|시작)|^\s*(?:要|有(?:个|一个)?)\s*(?:开会|会议|会|上课|婚礼|约)",
    r"\b(?:have|got|there'?s)\b[^.!?\d]{0,24}\b(?:meeting|class|appointment|seminar|wedding|dinner plans|dinner reservation)\b[^.!?\d]{0,16}\b(?:at|from)\s*$",
)
IS_OVER = r"^\s*(?:에|쯤|정도|경|까지)*\s*(?:끝나|마치|마쳐|파하)|^\s*(?:左右)?\s*(?:结束|开完|散会|下课|下班)"
OVER_AT = r"\b(?:gets? over|ends?|finish(?:es)?|is over|are over|wraps? up|(?:is|are) done|lets? out)\s*(?:at|by|around|about)?\s*$|(?:开|上)到\s*$"
OTHERS = r"동생네?|친구(?!랑|와|하고|들이랑)|누나|언니|오빠|형(?!이랑)|부모님|걔|애들|남편은|아내는|와이프는|일행|\b(?:friend|sister|brother|he|she|they|parents|mate|colleague)s?\b|朋友|他们?|她们?|爸妈|同事"
EVENTS = r"회의|미팅|수업|시험|공연|영업|문\s*(?:닫|열)|마감|개장|폐장|해\s*(?:지|뜨|떨어)|일몰|일출|낮잠|학원|출근|퇴근\s*(?:후|하)|아침\s*먹|조식|\b(?:meeting|class|closes?|opens?|sunset|sunrise|sun|naps?|breakfast|boat|ferry|check(?:ed)? ?out)\b|会议|开会|上课|关门|开门|营业|日落|日出|早饭"
NOT_MINE = EVENTS + r"|비(?:가|는)?\s*(?:오|온|와|내|예보)|비온|눈(?:이)?\s*(?:오|온|내)|바람|\b(?:rain\w*|shower\w*)\b|下雨|有雨"
SKY_BEFORE = (  # '비가 5시까지 온대'의 5시. '비 오는 날 5시까지 놀래'의 5시는 여행이 끝나는 시각이다
    r"(?<![가-힣])(?:비|눈|바람|소나기|안개)\s*(?:가|는|은|이|도)?\s*(?:오늘|내일)?\s*$|(?:雨|雪|风)\s*(?:会|要)?(?:一直)?(?:下|刮|停|持续)?\s*(?:到|从|在|至)?\s*$"
    r"|\b(?:chuck|bucket|tipp|piss|pour)\w*(?: it)?(?: down)?\s*(?:from|at|around|after|until|till)?\s*(?:about\s+|around\s+)?$|\b(?:rain(?:s|ing)?|showers?|snow(?:s|ing)?|wind)\s*(?:will\s+|should\s+|is going to\s+)?(?:(?:last|continue|stop|start|end|begin|ease|clear)(?:s|ing)?\s+(?:up\s+|off\s+)?)?(?:(?:until|till|til|by|from|at|around|after|before)\s+)?(?:about\s+|around\s+)?$"
)
PAST_KO = r"(?:버렸|했|갔|왔|잤|마셨|먹었|놀았|달려|달렸|마셔|새벽까지)"
KO_START = r"나와(?!는)|나옵|방\s*빼|퇴실|부터|이후|출발|나가|나갈|나갔|나갑|나서|나설|나섰|나섭|떠나(?!고)|떠납|시작|체크\s*아웃|모여|모이|접선|일어나|움직|(?:으)?로\s*(?:통째로\s*|전부\s*|다\s*)?(?:미뤄|미루|옮겨|늦춰|바꿔|시작)|돼야|되야|되어야"
KO_END = r"까지|전에|전까지|안에|안으로|돌아|복귀|들어가|들어와|들어갈|와야|와서|가야|있어야|가면\s*되|반납|도착해야|도착하면\s*되|마치|마쳐|끝|만나|약속|체크\s*인|보기로"
KO_NOW = r"^\s*(?:이네|이야|네요|이에요|예요|인데|이다|이고|됐|되었|넘었|다\s*됐|이\s*넘|을\s*넘|임\b|야\b)"
EN_START_BEFORE = r"(?:\bfrom (?:the )?\w+(?: \w+)? at|\b(?:get(?:ting)? going|get(?:ting)? out|head(?:ing)? off)(?: at| by| around)?|\b(?:from|after)(?:\s+(?:like|about|around))?|\b(?:start(?:ing)?|leav(?:e|ing)|set(?:ting)? (?:off|out)|head(?:ing)? out|depart(?:ing)?|go(?:ing)? out|pick(?:ed)? up|free|available|meet(?:ing)?|out (?:of )?the door|ready|up)\b[^.!?,]{0,24}|(?:car|bags?|out) by)\s*$"
EN_END_BEFORE = r"\b(?:by|until|till|til|before|no later than|back (?:at|by|around|in\b[^.!?]{0,20})|end(?:s|ing)? at|finish(?:es|ing)? (?:at|by|around|about)|done (?:at|by)|home (?:at|by)|return(?:ing)? (?:at|by))\s*(?:about\s+|around\s+|like\s+)?$|(?:~|-|–|—|\bto)\s*$"
EN_NOW_BEFORE = r"\b(?:it'?s|it is|its|time is|now(?: is| it'?s)?|already|just gone|just past|currently)\s*(?:already\s+|now\s+|about\s+|almost\s+|nearly\s+|gone\s+)*$"
ZH_START_AFTER = r"^\s*(?:左右|多|整|钟)?\s*(?:就|才|能|可以)*\s*(?:从[^，。]{1,8}?(?:出发|走|动身|出来)|(?:出|离开)[^，。]{0,6}?(?:机场|酒店|民宿))|^\s*(?:左右|多|整|钟)?\s*(?:以后|之后|后|开始|出发|起(?!飞)|才?(?:能|可以|再|就能|就可以)?(?:出发|出门|下船|走|动身|集合|见面|碰头)|(?:能|可以|再|就能)[^，。]{0,3}(?:出|走|开始))"
ZH_END_AFTER = r"^\s*(?:左右|多|整|钟)?\s*(?:之前|以前|前|为止|回|结束|要下班|下班|就?关|就?闭|必须|得回|要回|要到)"
ZH_NOW_BEFORE = r"(?:现在(?:是|都|已经)?|已经|都)\s*$"
SMALL_HOURS = r"새벽|凌晨"


MEAL_WORD = {"lunch": r"점심(?:\s*(?:식사|밥))?|\blunch\b|午饭|午餐|中饭", "dinner": r"저녁(?:\s*(?:식사|밥))?|\b(?:dinner|supper)\b|晚饭|晚餐"}
BOUND = r"^\s*(?:쯤|경|정도)?\s*(?:까지|전까지|전에|부터|이후|이전|넘)|^\s*(?:之前|以前|前|以后|之后|后)"


def mealtime(m: Mention, before: str, after: str) -> str | None:
    """'저녁은 7시에', 'dinner at 7', '晚饭七点吃'의 시각이면 그 끼니를 준다."""
    if has(BOUND, after) or has(r"\b(?:by|until|till|til|before)\s*(?:about\s+|around\s+)?$|(?:到|在?之?前)\s*$", before):
        return None
    for meal, rx in MEAL_WORD.items():
        if has(rf"(?:{rx})\s*(?:은|는|을|를|시간은?|먹는\s*(?:건|시간은?))?\s*(?:한|약|대략|(?:is |would be |should be )?(?:around|about|at)|(?:要|想)?(?:在|定在|约在?)?)?\s*$", before):
            return meal
        if has(rf"^\s*(?:쯤|경|정도)?\s*(?:에는?|엔)?\s*(?:{rx})\s*(?:을|를|은)?\s*(?:먹(?!었|고\s*(?:왔|나))|하(?:자|고|려|면|게)|예약|부탁|로\b|시간)|^\s*(?:for |is )?(?:an? )?(?:early |late )?(?:{rx})|^\s*(?:左右)?\s*(?:吃|用)?(?:{rx})", after):
            return meal
    if has(r"^\s*(?:쯤|경|정도)?\s*(?:에|엔|에는)\s*(?:밥|식사)?\s*(?:을|를)?\s*(?:먹(?!었|고\s*(?:왔|나)|으면서)|식사)|^\s*(?:左右)?\s*(?:吃饭|用餐|开饭)", after):
        h, ap = m.value["h"], m.value["ap"]
        return "lunch" if ap != "pm" and 10 <= h <= 15 or h in (12, 1, 2, 3) else "dinner" if h in (5, 6, 7, 8, 17, 18, 19, 20) else None
    return None


MOVED = r"일찍|당겨|당기|앞당|늦게|늦춰|미뤄|미루|옮겨|옮기|바꿔|\b(?:earlier|early|later|late|move[d]?|push(?:ed)?|change|shift)\b|提前|提早|推迟|改|早点|早一点|晚点|晚一点"


NOT_MEAL_AFTER = r"^\s*(?:쯤|경|정도)?\s*(?:에|부터|까지)?\s*(?:끝|마무리|마치|출발|나서|나갈|시작|돌아)|^\s*(?:左右)?\s*(?:结束|出发|回|开始|收工)"
NOT_MEAL_BEFORE = r"\b(?:start\w*|leav\w*|finish\w*|done|end\w*|back|depart\w*|head(?:ing)? out)\s*(?:at|by|around|about)?\s*(?:at|by|around|about)?\s*$"
MEAL_HOURS = {"lunch": (630, 900), "dinner": (990, 1290)}


def moved_meal(text: str, m: Mention) -> str | None:
    """'점심 좀 일찍 먹을 수 있을까? 11시 반쯤', 'lunch earlier, at 11:30'처럼 끼니를 옮기자면서 뒤에 붙인 시각이면 그 끼니를 준다."""
    before = text[max(0, m.a - 44) : m.a]
    if has(BOUND, text[m.b : m.b + 10]) or has(NOT_MEAL_AFTER, text[m.b : m.b + 12]) or has(NOT_MEAL_BEFORE, before):
        return None  # '점심 바꿔 줘, 5시에 끝내자'의 5시는 끝나는 시각이다
    for meal, rx in MEAL_WORD.items():
        if has(rf"(?:{rx})(?:(?!\d|고\s|\band\b|\bthen\b|然后|之后)[^.!。！]){{0,24}}?(?:{MOVED})(?:(?!\d|고\s|\band\b|\bthen\b|然后|之后)[^.!。！]){{0,16}}$", before):
            first, last = MEAL_HOURS[meal]
            return meal if first <= rules.settle(m.value, meal, 0, None) <= last else None
    return None


def clock(text: str, m: Mention, c: Around, times: list[Mention]) -> tuple[str, bool]:
    """시각의 쓰임."""
    t, i = m.value, times.index(m)
    before, after = c.before, c.after
    following = next((x for x in times[i + 1 :] if x.a - m.b < 40), None)
    if following:  # 다음 시각의 말은 다음 시각의 것이다
        after = text[m.b : min(m.b + len(after), following.a)]
    if i and times[i - 1].b > m.a - len(before):
        before = text[times[i - 1].b : m.a]
    if t.get("role"):
        return t["role"], True
    m.of = mealtime(m, before, after) or moved_meal(text, m)
    if m.of:
        return "meal", True
    if has(r"반납(?:이|은|시간이|시각이)?\s*(?:오늘|내일|모레)?\s*$|\breturn(?:ing)? the (?:rental|car)\b[^.!?,]{0,16}\b(?:at|by)\s*$", before) or has(r"^\s*(?:에|까지)?\s*[^.!?,]{0,6}반납", after):
        return "end", True  # '렌트카 반납이 내일 오후 4시'
    if has(r"\bcheck(?:ing)?[- ]?out\s*(?:is|time)?\s*(?:at|by|around)?\s*$", before) or has(r"^\s*(?:左右|整|前)?\s*退房", after):
        return "start", True
    if has(r"\bback\b[^.!?,]{0,16}\bby\s*$", before):
        return "end", True  # "if you're not back on board by 4:45"
    if has(r"가령|만약|만일|혹시|\bif\b|要是|如果|万一", c.before) and not following:
        return "other", False
    near = before[-26:] + " " + after[:18]
    if has(WAS_FLIGHT, after):
        return "other", True
    if has(MEETING, before[-40:]) and (has(IS_OVER, after) or has(OVER_AT, before)) or has(r"^\s*(?:에|쯤|경)?\s*(?:회의|미팅|수업|세미나|결혼식)(?:이|가)?\s*(?:끝나|마치)", after):
        return "start", True  # '회의가 두 시에 끝나'
    if has(r"\bbefore (?:the |our |a )?[\w\s]{0,20}\b(?:dinner|reception|party|wedding|concert|show|meeting)[,\s]*(?:(?:is |starts )?at)?\s*$", c.far_before):
        return "end", True
    if has(r"\b(?:leave|set off|head out|start|be ready|be out|go out)\s+by\s*$", before) or has(r"(?:拿|取|提)(?:了|到|完|好)*车[^，。]{0,4}$", before):
        return "start", True  # 'we can leave by 9.30', '拿了车大概十一点半'
    if has(r"체크\s*인|入住|check[- ]?in\b", before[-20:] + after[:12]) and has(r"그때까지|그\s*전까지|until then|till then|在那之前", c.far_after[:40]):
        return "end", True  # '체크인이 네 시부터래서 그때까지'
    if has(r"^\s*(?:左右|整)?\s*(?:约了?|跟[^，。]{1,8}约|要见|有约|集合|碰头)", after):
        return "end", True
    if has(r"\b(?:back|return\w*|aboard|on board|on the ship)\b[^.!?,]{0,16}\bby\s*$", before):
        return "end", True  # "if you're not back on board by 4:45"
    if has(r"^\s*(?:bus|train|ferry|shuttle|coach|tour bus|limousine)\b", after) and has(r"\b(?:for|catch|make|get|on) (?:the|our|my|a)?\s*$", before):
        return "end", True
    if not before.strip() and m.a < 3 and has(r"^\s*,\s*(?:and\s+)?(?:lunch|breakfast|just|we|i'?m|i am|still|already)\b", c.far_after):
        return "now", True  # 'Quarter to one, lunch done, and …'
    if has(FLY, near) and not has(rf"(?:{FLY})[^.!?]{{0,8}}(?:지연|구경|덕후|좋아)", near):
        if has(FLY_IN, near) or has(FLY_IN, after[:24]):
            return ("other", True) if has(OTHERS, c.before) else ("flight_in", True)
        today = has(r"오늘|\btoday\b|今天|今日", text)  # '내일 비행기라 오늘만 놀 수 있어'
        away = r"明早|明天|내일|모레|tomorrow" if today or t["ap"] == "am" or t["ap"] is None and 7 <= t["h"] <= 11 or has(r"아침|새벽|morning|早", m.text + c.before[-8:]) else r"明早|모레"
        return ("other", False) if has(OTHERS + "|" + away, c.before) and not has(r"\b(?:we|i|our|my)\b|우리|저희|我", c.before) else ("flight_out", True)
    if has(r"(?:지금(?:은|이)?|현재(?:는|\s*시각은?)?|벌써|이제|아직)\s*$", before) or has(EN_NOW_BEFORE, before) or has(ZH_NOW_BEFORE, before) or has(r"^\s*(?:인데\s*(?:아직|벌써)|already\b|(?:多|了)\s*(?:才|还|，|,|$))", after):
        return "now", True
    if following and re.fullmatch(r"\s*(?:쯤|경|정도)?\s*(?:에서|~|-|–|—|to|到|至)\s*", text[m.b : following.a], re.I):
        return "start", True  # '6点到9点'은 도착이 아니라 구간이다
    if has(r"(?:必须|需要|得|要)[^，。]{0,4}$", before) and has(r"^\s*(?:到|赶到|抵达)", after):
        return "end", True  # '我们要在5点到机场'
    if has(r"^\s*(?:에|쯤|경)?\s*(?:제주\s*)?(?:공항\s*)?(?:에\s*)?(?:도착(?!해야|하면|해서)|착륙|내려)|^\s*(?:到|落地|抵达)(?!\s*(?:上午|下午|晚上|中午|傍晚|\d|[一二两三四五六七八九十]))", after) or has(r"\b(?:land(?:ing|s)?|arriv(?:e|es|ing)|get in)\s*(?:at|around|about)?\s*$", before):
        return "flight_in", True
    if has(r"^\s*(?:에서|~|-|–|—|to\b|到|至)", after) and following and following.a - m.b < 12:
        return "start", True
    if has(r"그때\s*부터", c.far_after[:24]):
        return "start", True  # '9시 반쯤 끝나. 그때부터 놀 거야'
    if (t["ap"] == "pm" or t["ap"] is None and 1 <= t["h"] <= 7) and (has(APPOINTMENT[0], after) or has(APPOINTMENT[1], before)) and not has(OTHERS, c.before) and not has(IS_OVER, after):
        return "end", True  # '내일 오후 3시에 회의 있어'
    if has(rf"^\s*(?:쯤|경|정도)?\s*(?:넘어서?|지나서?)?\s*(?:부터|에|엔|이후|에는|까지)?\s*(?:{NOT_MINE})", after) or has(rf"(?:{EVENTS})[^.!?。]{{0,28}}$", before[-44:]) or has(SKY_BEFORE, before[-44:]):
        must = has(r"must|need to|have to|gotta|前|回|还车|전까지|가야|必须", c.far_after[:60]) or has(r"还车|回|반납", c.far_before[-24:])
        if has(r"close|关|닫|마감", near) and must:
            return "end", False
        if not has(r"^\s*(?:까지|전에|전까지)[^.!?]{0,14}(?:돌아|복귀|와야|가야)", after):
            return "other", True
    if has(SMALL_HOURS, m.text) and has(PAST_KO, after[:30]):
        return "other", True
    if has(r"(?:won'?t|can'?t|not|cannot|unable)\b[^.!?]{0,44}\b(?:till|til|until|before)\s*$", before):
        return "start", True
    if has(r"\b(?:car|bags?) by\s*$", before):
        return "start", True
    if has(r"^\s*(?:도|에도)\s*(?:괜찮|돼|되|좋|상관)|^\s*(?:也)?(?:可以|行|没问题|没关系)|^\s*(?:쯤|정도|경|즈음)?\s*(?:까지|까진|전까지|전에|이전|안에|안으로)", after) or has(ZH_END_AFTER, after) or has(EN_END_BEFORE, before) or has(r"(?:到|至|直到|玩到|~|-|–|—)\s*$", before):
        return "end", True
    if has(r"^\s*(?:쯤|정도|경|즈음)?\s*(?:은|는)?\s*(?:부터|이후)", after):
        return ("other", False) if has(PAST_KO, after[:30]) else ("start", True)
    if has(ZH_START_AFTER, after) or has(EN_START_BEFORE, before) or has(r"(?:从|自|出发时间)\s*$", before):
        return "start", True
    start, end = re.search(KO_START, after[:34]), re.search(KO_END, after[:34])
    if start and (not end or start.start() < end.start()):
        return ("other", False) if has(r"체크\s*아웃\s*(?:했|하고\s*나온)", after) else ("start", True)
    if end:
        late = t["ap"] in ("pm", "24") and t["h"] >= 12 or 1 <= t["h"] <= 8
        return ("end", True) if late or not has(r"만나|약속|보기로", after) else ("start", False)
    if has(r"^\s*(?:o'?clock\s*)?(?:already|now)\b", after):
        return "now", True
    if has(KO_NOW, after):
        return "now", False
    return "other", False


# 시간 길이 -----------------------------------------------------------------

LONGER = r"더(?!\s*일찍)|늘려|늘리|늘어|연장|추가|늦게\s*(?:들어|끝|와|[.!~]|$)|늦춰|늦추|뒤로|늦어도|미뤄|미루|\bback by\b|多加|多安排|\b(?:more|extra|longer|later|extend(?:ed)?|add(?:ed)?|another|push(?:ed)?)\b|再(?:多|玩|加)?|(?<!最)多(?:玩|待|逛|留)|延长|延后|推迟|往后|晚"
SHORTER = r"일찍|줄여|줄이|줄어|당겨|당기|빨리|앞당|\b(?:earlier|less|shorter|cut|sooner)\b|提前|提早|缩短|早"
LATER = r"^\s*(?:쯤|정도)?\s*(?:은|는)?\s*(?:뒤|후|있다가|있어야|이따가?|지나야)[^.!?]{0,10}(?:나가|나갈|나올|출발|시작|움직)|^\s*(?:之?后|以后)?(?:才|再)?(?:能)?(?:出发|出门)"
LATER_EN = r"\b(?:leave|set off|start|head out|be ready|ready|go) in\s*$"
TOTAL = r"만\s*(?:돌|놀|다니|있|보)|비는데|비어|남(?:아|았|는|네)|있(?:어|는|거|습)|밖에|동안|안에|코스|정도(?:\s*(?:만|시간))?|보내|\b(?:to kill|free|left|only|got|have|spare|for|within|to spend)\b|还(?:有|能)|剩|最多|只(?:有|能)|玩|时间|一共|总共"
ONLY_TOTAL = r"만\s*(?:돌|놀|다니|있)|비는데|비어|남(?:아|았|는|네|은)|있(?:어|는|거|습|네)|밖에|\b(?:to kill|free|left|only|got|have|spare)\b|还(?:有|能)|剩|最多|只(?:有|能)|一共|总共"  # 짧은 시간이 정말 쓸 수 있는 시간 전부라고 밝힌 말
NEW_TOTAL = r"\b(?:shorten|reduce|cut|make|keep|limit)\b (?:it|the (?:trip|day|plan)) (?:down )?(?:to )?(?:about )?$", r"^\s*(?:짜리\s*)?(?:코스|일정)?(?:로|으로)\s*(?:바꿔|바꾸|줄|해|짜)"  # 'Shorten it to 2 hours'처럼 하루의 길이를 새로 정하는 말
NOT_SPAN = r"넘게\s*걸|\bmore than\s*$|\bdelay\w*|걸려|걸리|걸린|거리|전에|마다|기다|웨이팅|배(?:로|\s*타)|\b(?:away|took|takes?|drive|by (?:car|bus|taxi)|ago|every|walk from|wait\w*|flight|delay\w*)\b|路程|车程|要(?:坐|开)|分钟(?:路|车)|前$|等了"


STAYING = r"^\s*(?:만\s*)?더\s*(?:$|[.!?~,])|^\s*(?:만|정도|쯤|씩|동안)?\s*(?:만\s*)?(?:더\s*)?(?:있|보고|볼|봤|머물|머무|둘러|구경|놀|잡아|보내|즐기|쉬)|^\s*(?:is |would be |should be )?(?:enough|plenty|max|only|or so)\b|^\s*$|^\s*(?:就(?:够|行|好)|左右|吧|够了)"


SHIFT_LATER = r"늦|뒤로|미뤄|미루|\b(?:later|back|delay\w*|postpone\w*)\b|推迟|延后|往后|晚"
SHIFT_EARLIER = r"일찍|당겨|당기|앞당|앞으로|빨리|\b(?:earlier|sooner|forward|up)\b|提前|提早|往前|早"


def _shifted(text: str, m: Mention) -> tuple[str, str] | None:
    """'점심 한 시간 늦춰 줘', 'push lunch back by an hour', '午饭推迟一个小时'처럼 끼니를 앞뒤로 옮기자는 시간이면 (끼니, 쓰임)을 준다."""
    before, after = re.split(r"[.!?,。！？，]", text[: m.a])[-1][-44:], re.split(r"[.!?,。！？，]", text[m.b :])[0][:18]
    for meal, rx in MEAL_WORD.items():
        at = [*re.finditer(rx, before, re.I)][-1:]
        follows = re.search(rf"^\s*(?:더\s*)?(?P<how>늦게|일찍|later|earlier)?\s*(?:for\s+|to have\s+|吃)?(?:{rx})", after, re.I)
        if not at and not follows or at and has(r"먹고|끝나고|\band\b|\bthen\b|\bafter\b|吃(?:完|过)|然后|之后", before[at[0].start() :]):
            continue
        way = (before[at[0].end() :] + " " + after if at else before[-12:] + " " + after)
        if has(r"끝|들어|출발|나가|나서|마치|结束|出发|\b(?:finish|end|start|leave)\b", way):
            continue
        if at and has(r"\b(?:delay|postpone)\s*(?:the |our )?$|(?:推迟|延后)\s*$", before[: at[0].start()]) or has(SHIFT_LATER, way):
            return meal, "meal_later"
        if at and has(r"提前\s*$", before[: at[0].start()]) or has(SHIFT_EARLIER, way):
            return meal, "meal_earlier"
    return None


def _spot(text: str, m: Mention, places: list[Mention]) -> str | None:
    """'수족관에서 한 시간만', 'an hour at the museum', '在博物馆待一个小时'처럼 한 곳에 머물 시간이면 그 장소를 준다."""
    after = text[m.b : m.b + 30]
    for x in places:
        gap = text[x.b : m.a] if x.b <= m.a else None
        if gap is not None and re.fullmatch(r"\s*(?:장소|곳|코스|地方|景点)?\s*(?:에서는?|에는?|엔|은|는|을|를)?\s*(?:딱|한|약|그냥|최대|only|for|just|for (?:about|only|just)|about|在?(?:就|只|想|大概|多|再)*\s*(?:待|玩|看|逛|留|停留)?)?\s*(?:更|多|더)?\s*", gap, re.I) and (has(STAYING, after) or has(r"[a-z一-鿿]", gap)):
            return x.value
        if x.a >= m.b and re.fullmatch(r"\s*(?:만|or so|only|max|more|longer|extra)?\s*(?:at|in|on|for)\s*(?:the\s+)?", text[m.b : x.a], re.I):
            return x.value
    return None


def length(text: str, m: Mention, c: Around, plan: bool, places: list[Mention] = []) -> tuple[str, bool]:
    """'한 시간'이 쓸 수 있는 시간인지, 늘리거나 줄이는 시간인지, 한 곳에 머무는 시간인지."""
    after, before = c.after[:26], c.before[-22:]
    if moved := _shifted(text, m):
        m.of = moved[0]
        return moved[1], True
    m.of = _spot(text, m, places)
    added = has(r"\b(?:another|more|extra)\b", m.text)  # 'one more hour'
    if m.of:
        more = added or has(r"^\s*(?:만|정도|쯤)?\s*더|^\s*(?:longer|more)\b", after) or has(r"더\s*$|(?:再|多)[待玩看逛留]?\s*$|\b(?:another|an extra|one more)\s*$", before)
        less = has(r"^\s*(?:만|정도|쯤)?\s*(?:덜|줄)|^\s*(?:less|shorter)\b", after)
        return ("longer" if more else "shorter" if less else "stay"), True
    if added:
        return "longer", True
    if has(LATER, after) or has(LATER_EN, before) or has(r"再过\s*$", before) or plan and has(r"(?:출발|시작)(?:을|은|시간을?)?\s*(?:딱\s*)?$|\b(?:start|leave|departure)\s*$|出发\s*(?:时间)?\s*(?:推迟|延后)?\s*$", before) and has(SHIFT_LATER, before[-8:] + " " + after[:14]):
        return "later", True
    if m.value in (240, 540) and not re.search(r"\d|시간|hour|时|钟", m.text, re.I):
        if has(rules.RAIN_KO + "|" + rules.RAIN_EN + "|" + rules.RAIN_ZH + r"|비래|비\s*온|흐리|雨|都?下", before[-10:] + " " + after[:12]):
            return "other", True
        return "total", True
    if has(r"\b(?:more|less|longer) than\s*(?:a |an )?$|\bdelay\w*\b[^.!?]{0,14}$", before) or m.value <= 60 and has(r"^\s*for\s+(?!us\b|me\b)\w+", after):
        return "other", True  # 'more than 20 min', '1 hour for shopping'
    if has(NOT_SPAN, after[:10]) or has(r"\b(?:took|takes?|every|after)\s*$|开了|坐了|等了|기다", before):
        return "other", True
    short, long = re.search(SHORTER, after), re.search(LONGER, after)
    if short and (not long or short.start() < long.start()) or has(rf"(?:{SHORTER})\D{{0,4}}$", before) and not has(r"最早", before):
        return "shorter", True
    if long and long.start() < 14 or has(rf"(?:{LONGER})\D{{0,8}}$", before):
        return "longer", True
    if has(r"^\s*(?:回|也没关系)", after) and plan:
        return "longer", True
    if plan and m.value <= 120 and not has(ONLY_TOTAL, before[-14:] + " " + after[:12]) and not has(NEW_TOTAL[0], before) and not has(NEW_TOTAL[1], after):
        return "other", False  # '한 시간만 넣어 줘'를 하루가 한 시간이라는 말로 읽으면 일정이 통째로 사라진다
    if has(TOTAL, before[-14:] + " " + after[:12]):
        return ("total", True) if m.value >= 60 else ("other", False)
    if m.value < 60 or has(r"^\s*(?:살살|천천히|산책|걷|구경|관람)", after):
        return "other", False
    return "total", False


# 날짜 ----------------------------------------------------------------------

SKY_THAT_DAY = rf"^(?:\s*(?:은|는|에|이|엔|부터)?\s*|(?:'s| is| it)?[^.!?,，。]{{0,10}})(?:{rules.RAIN_KO}|{rules.RAIN_EN}|{rules.RAIN_ZH}|{rules.WIND}|{rules.GRAY}|{rules.FINE})"
TOO_TIRED = r"\b(?:too|not)\b[^.!?,]{0,40}$|\bcan'?t\b[^.!?,]{0,24}$"  # 'too tired to go anywhere today'
GO = r"가(?:려|고|자|요|는|면|서|볼|기로|야)|갈|놀|돌|다녀|다닐|여행|일정|코스|짜|추천|보내|모시|데리고|출발|부탁|이요|하루|쉬|보고|구경|\b(?:plan|trip|go|going|see|visit|suggest|do|itinerary|course|want|start|leav\w+|set(?:ting)? off|free|explore|head)\b|去|玩|安排|排|走|逛|出门|出发|行程|想|计划"
ELSEWHERE = r"비행기|뱅기|출근|결혼식|장가|시집|시험|방학|개학|제사|예보|휴관|휴무|쉬는\s*날|쉬나|생일|비(?:가|는)?\s*(?:오|온|와|래|예)|비래|비온|맑|흐리|그대로|글렀|안\s*가|\b(?:flight|fly(?:ing)?|work|wedding|closed|open|rain\w*|forecast|glorious|sunny|sorted|talk|sleep)\b|飞|航班|上班|婚礼|下(?:大)?雨|都下|闭馆|休息|先放|别动|天气|那风|早(?!上)"


def _staying(c: Around) -> bool:
    """'we're here until Saturday', '토요일까지 있어요'의 날은 머무는 마지막 날이고, 'loved it on Sunday'의 날은 지난 날이다."""
    return has(r"\b(?:until|till|til|through|thru)\s+(?:the\s+)?$|(?:住|待|呆|玩)到\s*$|\b(?:loved|enjoyed|saw|visited|went|did|was|were)\b[^!?,]{0,40}\bon\s+$", c.before) or has(r"^\s*까지\s*(?:있|머물|묵|지내)", c.after)


def day(m: Mention, c: Around, days: list[Mention], today, text: str) -> tuple[str, bool]:
    """여행 날인지, 다른 까닭으로 말한 날인지."""
    if m.value < today:
        return "other", True
    if len({d.value for d in days if d.value >= today}) <= 1:
        if _staying(c):
            return "other", True
        if m.value > today and has(FLY, c.before[-14:]) and not has(FLY_IN, c.after[:20]):
            return ("trip" if has(rules.LAST_DAY, text) else "other"), True  # '비행기가 내일 아침이에요'
        away = has(rf"^(?:\s*(?:은|는|에|이|엔|부터|까지)?\s*(?:또|다시|드디어)?\s*|(?:'s| is)[^.!?,]{{0,18}})(?:{ELSEWHERE})", c.after)
        return ("other", False) if away and not has(rules.PLAN, text) else ("trip", True)
    score = {}
    for d in days:
        if d.value < today:
            continue
        x = around(text, d)
        near = x.before[-14:] + " " + x.after[:26]
        s = -6 * has(r"(?:不是|not|아니라)\s*$", x.before) + 2 * has(GO, near) + 2 * has(r"\bfor\s*$", x.before) - 5 * has(TOO_TIRED, x.before) - 3 * has(ELSEWHERE, near) + (1 if has(r"^\s*(?:요일)", x.after) else 0)
        if any(o is not d and abs(o.a - d.b) <= 3 and re.search(r"요일|욜|day\b|周|星期|礼拜", d.text, re.I) and not re.search(r"요일|욜|day\b|周|星期|礼拜", o.text, re.I) for o in days):
            s -= 5  # '1월 8일 금요일'의 금요일은 앞의 날짜를 다시 말한 것이다
        if any(o is not d and 0 <= d.a - o.b <= 3 and re.search(r"요일|욜|day\b|周|星期|礼拜", d.text, re.I) for o in days):
            s -= 5
        score[id(d)] = s - 9 * _staying(x)
    best = max(score.values())
    mine = score.get(id(m), -9)
    last = [d for d in days if score.get(id(d)) == best][-1]
    return ("trip", mine >= 2) if mine == best and last.value == m.value else ("other", best - mine >= 2)


# 돈 ------------------------------------------------------------------------

PRICE = r"바가지|넘는|짜리|비싸|나\s*(?:해|하|받)|이나\b|입장료|표\s*값|티켓|썼|들었|환불|실화|\b(?:costs?|charged?|ticket|entry|spent|paid|per night|fee|price|expensive|refund)\b|一张|门票|抢钱|花了|太贵|房费|一晚|买票"
EACH = rules.EACH + r"|한\s*사람\s*앞|머리\s*당|\b(?:a|per) head\b|\bapiece\b|一个?人(?=\s*\d|大概|最多)|每位"


def money(m: Mention, c: Around) -> tuple[str, bool]:
    near = c.before[-22:] + "|" + c.after[:18]
    if has(r"^[^.!?]{0,8}바가지|\brip[- ]?off\b|^[^，。]{0,4}(?:贵吗|坑)", c.after):
        return "other", True  # 값이 비싼지 물었다
    if has(EACH, near) or has(r"^\s*(?:씩|each\b|a head|per )", c.after):
        return "each", True
    if has(PRICE, near) and not has(r"예산|budget|预算|안으로|이내|within|under|以内", near):
        return "other", True
    return "group", has(r"예산|안으로|이내|까지|안에서|으로|합쳐|다\s*해서|총|만\s*(?:있|남)|budget|within|under|up to|total|only|left|max|spend|预算|以内|总共|一共|左右|只", near)


# 곳 ------------------------------------------------------------------------

INN = r"(?:숙소|호텔|펜션|리조트|게하|게스트\s*하우스|민박|에어비앤비|콘도|모텔|풀빌라|집|방)"
FROM_AFTER = (
    rf"^\s*(?:쪽|근처|시내|앞|옆|바닷가|해변)?\s*(?:에\s*있는\s*)?{INN}?\s*(?:\d+\s*층)?\s*(?:에서|에|쪽에|근처에)?\s*(?:지금\s*|막\s*|바로\s*|벌써\s*|(?:버스|택시|차|렌터카|렌트카|스쿠터|자전거)(?:로|\s*타고)\s*|다\s*같이\s*|일찍\s*|(?:오전|오후|아침)?\s*\S{{0,4}}\s*(?:시|시\s*반)\s*(?:쯤|에)?\s*)*(?:있(?!는\s*(?!{INN}))|출발|나가|나갈|나서|나설|묵|머물|자고|살(?:아|고|다|이)|사는데|인데|이고|이에요|예요|이야|임(?=\s|$)|시작|체크\s*아웃|한\s*달\s*살|\S{{1,3}}째|와\s*있|묶어|맡겨|잡|대\s*놨|대\s*놓|세워|접선|모이|만나서)"
    rf"|^\s*(?:쪽|근처)?\s*(?:에|에다)\s*{INN}\s*(?:이|가|을|를|은|는)?\s*(?:있|잡|예약|구했|구해|정했|얻)|^\s*(?:쪽|근처)?\s*{INN}\s*(?:은|는|를|을|에서)?\s*체크\s*아웃|^\s*(?:으로|로)\s*옮겨서?\s*(?:거기서|[^.!?]{{0,6}}출발)|^\s*(?:쪽|근처|앞|옆)?\s*{INN}\s*(?:\d+\s*층)?\s*(?:에서|인데|이고|이에요|예요|이라|\s*(?:출발|잡))|^\s*(?:쪽|근처)?\s*에서(?!{rules.PLAY})(?![^.!?]{{0,12}}(?:찾|추천|짜|골라|알려|다니))(?![^.!?]{{0,20}}(?:까지|만나기로|자거든|잘\s*거|잘거))"
)
FROM_BEFORE = (
    r"(?:지금|현재|아직|(?:숙소|게하|게스트\s*하우스|펜션|리조트|민박|에어비앤비|콘도|호텔|방)(?:가|는|이|은)?|방금|막|\b(?:i'?m|we'?re|we are|i am) (?:now |currently |just )?(?:in|at|staying in|near|based in|over in)|\b(?:staying|stay|based|sat|sitting|parked|stand(?:ing)?|stood|stuck|living)\b[^.!?,]{0,24}\b(?:in|at|near|around|outside)|\b(?:start(?:ing)?|set(?:ting)? off|leav(?:e|ing)|head(?:ing)? out|depart(?:ing)?) (?:from|in|at)|\bleav(?:e|ing)|\bfrom"
    r"|\b(?:booked|got|have|rented)\b[^.!?,]{0,26}\bin|\b(?:hotel|guest\s*house|airbnb|hostel|accommodation|motel|resort|villa|house|apartment|flat|place|room|camper)(?:'s| is|s are)?\b[^.!?,]{0,10}\b(?:in|at|near|around|by)|\b(?:blokes|people|friends|adults|pax|girls|guys) (?:in|at)"
    r"|(?:我(?:们)?)?(?:现在)?(?:还)?在|住在?|从|刚在|刚到|刚出|从|(?:能|才|再|后)(?:出|离开)|\b(?:conference|meeting|seminar|workshop|event|wedding)\b[^.!?,]{0,16}\b(?:at|in)(?:\s+(?:the\s+)?[a-z]{2,5})?)(?<!就在)(?<!不在)(?<!去)\s*(?:the\s+)?$"
)
TO_AFTER = r"^\s*(?:쪽|읍|시내)?\s*(?:으로|로|에)?\s*(?:돌아|복귀|갈\s*거|끝내|끝나|마무리|가\s*있어야|가야)|^\s*(?:으로|로|에)\s*도착(?!인데|해서|하고|이)|^\s*(?:엔|에(?!서)|까지|으로)\s*[^.!?,]{0,10}(?:까지|안에|전에)|^\s*(?:까지(?!\s*(?:얼마|몇|멀)))|^\s*(?:에\s*)?도착해야|^\s*체크\s*인|^\s*(?:에|에다)?\s*[^.!?,]{0,6}(?:반납|내려)|^(?:还车|那边的?(?:酒店|青旅|民宿|旅馆)|的(?:酒店|青旅|民宿))"
TO_BEFORE = r"(?:\bbefore (?:we )?(?:meet\w*|seeing|joining|dinner|lunch)\b[^.!?,]{0,30}\b(?:in|at|near)|\bback (?:to|at|in)|\breturn(?:ing)? to|\b(?:return(?:ing)?|drop(?:ping)?(?: off)?|give back|hand(?:ing)? back) (?:the |our )?(?:\w+ )?(?:rental|car|bags?) (?:back )?(?:at|to|in)|\bend(?:ing)? (?:up )?(?:at|in)|\bfinish(?:ing)? (?:at|in)|\bget to|\bbe at|\barrive at|\bdrop us (?:at|in)|\b(?:sent|moved|forwarded) to|回到?|返回|送到|直接[去到]|(?:之?前|必须|得|要)(?:到|回到?|赶到)|结束在)\s*(?:the\s+)?$|\bfrom\s+[a-z][\w'-]{1,14}(?:\s+[\w'-]{1,12})?\s+to\s*$"
APPOINTED = r"^\s*에서\s*[^.!?]{0,16}?(?:만나|만날|약속|예배|모임|결혼식|돌잔치|회식|보기로|행사|공연|콘서트|체크\s*인|끝나|끝내|마무리|저녁\s*(?:먹|식사)|반납)"  # '6시 반에 애월에서 약속이 있어서'
NOT_TOWN = r"^\s*(?:은|는|엔|에는|으로|으로는|로는)?\s*(?:안\s*(?:가|돌아|들)|말고|빼고)|^\s*(?:不回|不去)|^\s*(?:이|가)?\s*아니"
NOT_TOWN_BEFORE = r"(?:\b(?:don'?t|not|no longer|instead of|rather than)\b[^.!?,]{0,30}|不(?:用|必|需要|想)?(?:是|去|回|住)|别[^，。]{0,3})\s*$"
AREA_AFTER = r"^\s*(?:쪽|근처|주변|부근)\s*(?:으로|에서|을|를|은|는|만|로|도|,|(?!(?:숙소|호텔|펜션|리조트|게하))[가-힣]{2,}\s*(?:이런|같은|이나|에서|을|를|위주)|\S{0,6}\s*(?:보|구경|둘러))|^\s*(?:을|를)?\s*(?:둘러|구경|돌아|위주)|^\s*(?:안에서|안쪽|일대)|^\s*(?:的)?(?:附近|周边|周围|一带)\s*(?:玩|逛|走走|转|看|吃|待|找|有)|^\s*(?:side|area|region)\b"
AREA_BEFORE = r"(?:\b(?:around|explore|see|visit|do|somewhere in|something in|exploring)|去|逛|玩|看看)\s*(?:the\s+)?$"
CRUISE = r"크루즈|기항지|\bcruise\b|邮轮|游轮|船停"
ENDING = r"(?:까지|전에|만나기로|만나|가\s*있어야|반납|약속|돌아)"


NOT_GOAL = r"^\s*(?:으로|로)(?:는|도)?\s*(?:안|못)\s*(?:돌아|들어|갈|가)|^\s*(?:으로|로|에)?(?:는|도)?\s*(?:돌아|들어)\S*\s*(?:않|말|안)|^\s*(?:이|가)?\s*아니|^\s*(?:不回|不住)"  # 끝나는 곳이 아니라는 말


def unwanted_area(before: str, after: str) -> bool:
    """그쪽은 가지 않겠다거나 벌써 다녀왔다는 말인가. '서쪽은 별로야?'처럼 물은 것은 아니다."""
    if has(r"^[^.!?。！？]{0,14}[?？]", after) or has(rules.NOT_BEEN_AFTER, after) or has(rules.NOT_BEEN_BEFORE, before):
        return False
    return has(rules.AREA_NO_AFTER, after) or has(rules.AREA_NO_BEFORE, before)


def area(m: Mention, c: Around, going: bool) -> tuple[str, bool]:
    """방면의 쓰임. 싫거나 다녀온 쪽은 avoid다."""
    if has(r"(?:昨天|前天|上次|어제|지난번에?|저번에?)(?:(?!오늘|내일|모레|이번|今天|明天|后天|这次)[^.!?，。]){0,14}$", c.before):
        return "other", True  # '昨天去东边的民俗村'의 동쪽은 지난 일이다. '서쪽은 어제 갔으니까 오늘은 동쪽'의 동쪽은 아니다
    if has(r"怎么(?:全|都)(?:是|在)$|(?:왜|전부|죄다|온통|맨)\s*(?:다\s*)?$", c.before) and has(r"^\s*(?:쪽)?\s*(?:이야|이네|이냐|이에요|인데|만|뿐)|^\s*(?:啊|呢|了|的)", c.after):
        return "avoid", True  # '왜 다 동쪽이야'
    if unwanted_area(c.before, c.after) or disliked(m, c) and not has(r"^[^.!?。！？]{0,14}[?？]", c.after):
        return "avoid", True
    if going and has(rules.AREA_LATER, c.after):
        return "avoid", True  # '서쪽은 내일 갈 거야'. 오늘은 그쪽을 뺀다
    if has(r"^[^.!?。]{0,12}(?:다\s*(?:봤|돌았)|갔(?!으면)|逛烂|逛完|玩过|done|already)", c.after):
        return "avoid", True
    return "area", True


def town(text: str, m: Mention, c: Around, got: dict, going: bool) -> tuple[str, bool]:
    """지명의 쓰임: 떠나는 곳, 끝나는 곳, 둘러볼 곳, 가지 않을 곳."""
    before, after = c.before, c.after
    if has(NOT_GOAL, after) or has(r"(?:不(?:用|必|需要|想)?(?:是|回|住)|\b(?:not|no longer) (?:at|in|from|staying in|back to))\s*$", before):
        return "other", True
    if unwanted_area(before, after) or going and has(rules.AREA_LATER, after):
        return ("other" if m.value == "airport" else "avoid"), True
    if has(NOT_TOWN, after) or has(NOT_TOWN_BEFORE, before):
        return "other", True
    if has(r"^\s*(?:에서|에)\s*(?:\S{1,4}\s*)?(?:자거든|잘\s*거|잘거|자기로|잘\s*예정|묵기로|옮겼)", after) and going:
        return "to", True
    if has(TO_AFTER, after) or has(TO_BEFORE, before):
        return "to", True
    if m.value != "airport" and has(rules.ARRIVE, text) and has(FROM_BEFORE, before) and has(r"hotel|guest|hostel|airbnb|resort|숙소|호텔|住|酒店", before):
        return "to", True  # 도착하는 날의 숙소는 저녁에 갈 곳이다
    if m.value == "airport" and has(r"(?:到|赶到|抵达)\s*$", before) and any(t.role == "end" and 0 <= m.a - t.b < 4 for t in got["time"]):
        return "to", True  # '要在5点到机场'
    if m.value == "airport" and has(r"반납", before) and any(t.role == "end" and 0 <= m.a - t.b < 6 for t in got["time"]):
        return "to", True  # '반납이 오후 4시 공항이에요'
    if m.value == "airport" and has(rules.ARRIVE, text):
        return "from", True
    ends = any(t.role == "end" and abs(t.a - m.b) < 16 and has(rf"^\s*(?:에(?!서)|엔|{INN}\s*(?:에(?!서)|로|으로))", after) for t in got["time"])  # '서귀포에서 6시까지 놀 거야'는 끝나는 곳이 아니다
    if ends and has(ENDING, after) or has(APPOINTED, after) and any(t.role == "end" and -24 < t.a - m.b < 24 for t in got["time"]):
        return "to", True
    if m.value == "airport" and has(r"^\s*(?:으로|로|에)?\s*(?:가려|갈|가면|가요|갑니다|가야|가는)", after):
        return "to", True
    if has(rules.AROUND, after):
        return "area", True
    if has(CRUISE, text) and not has(rules.PLAY, after[:14]):
        return "from", True  # 배가 닿는 곳에서 나선다
    if has(FROM_AFTER, after) or has(FROM_BEFORE, before):
        return "from", True
    if has(AREA_AFTER, after) or has(AREA_BEFORE, before):
        return "area", True
    if has(r"^\s*(?:에서|서)", after) or m.value != "airport" and has(r"\b(?:in|around|near)\s*$", before) and has(f"{rules.WHERE_GO}|{rules.WHAT_TO_DO}", text):
        return "area", False  # 'What can we do in Seogwipo?'
    if m.value == "airport":
        return "other", False
    return ("other" if has(rules.ASK, text) else "area"), False


ASKED = r"^[^.!?。！？]{0,18}[?？]"  # 이름에 바로 이어 물었다
WANTED = r"넣|추가|포함|가고\s*싶|가자|갈래|가\s*볼|보고\s*싶|\b(?:add|include|go|visit|see|want|love to|like to|let'?s)\b|想|加|要去"
LATER_CUT = r"^\s*[，,]\s*(?:把(?:它|这个|那个))?(?:去掉|删掉|删了|删除|取消|不要了|不去了)|^\s*,\s*(?:remove|drop|skip) (?:it|that)\b"  # 이름 뒤에 쉼표를 두고 빼 달라고 했다
MUST = r"^\s*(?:은|는|엔|에는|도)?\s*(?:꼭|필수|무조건|반드시|\S{0,6}픽)|^\s*(?:is|are) (?:a )?must|^[^，。！？]{0,2}(?:一定|必须|必去)"
MUST_BEFORE = r"(?:꼭|반드시|무조건|\bdefinitely|\bmust(?: (?:see|visit|go to|do))?|一定要(?:去|看)?|必须(?:去|看)?|点名要去)\s*(?:the\s+)?$"


def unwanted(before: str, after: str, swapping: bool) -> bool:
    """빼 달라거나 가기 싫다는 말인가."""
    if has(rules.REMOVE_AFTER, after) or has(LATER_CUT, after) or has(r"^\s*(?:는|은|도)?\s*(?:안\s*가|못\s*가|멀(?!지\s*않)|배\s*멀미)|^[^，。！？]{0,3}(?:啊|吧)?不(?:行|去|要)", after):
        return True
    if has(rules.REMOVE_BEFORE, before) and not (swapping and has(r"把\s*$", before)):
        return True
    return has(rules.OUT_BEFORE, before) and has(r"^\s*out\b", after) or not has(ASKED, after) and (has(rules.REFUSE_AFTER, after) or has(rules.REFUSE_BEFORE, before))


def place(text: str, m: Mention, got: dict, going: bool, group: tuple[str, str, str], rest: list[Mention]) -> tuple[str, bool]:
    """이름난 곳의 쓰임. group은 '일출봉이랑 우도는'처럼 이어 말한 이름들의 앞 글, 뒤 글, 다음 이름 앞까지만 자른 뒤 글이다. rest는 뒤에 나온 다른 이름들이다."""
    before, after, near = group
    c = around(text, m)
    inside, asking = m.kind == "stop", has(rules.ASK, text) and not has(rules.ADD_ANY, text) and not has(r"(?:면|도)\s*안\s*(?:될까|되나|돼|되겠)|\b(?:could|shall) we\b|\bplan (?:it|this|that|for)\b|\bpossible to (?:do|see|visit)\b", text)
    if has(rules.ELSE_BEFORE + "$", c.before):
        return ("replace" if inside else "visit"), True  # '다른 식당으로', '想换万丈窟'
    if has(r"\b(?:what time|when|how long)\b[^.!?,]{0,30}$|(?:几点|什么时候|多久)(?:能|可以|会)?(?:去|到)?\s*$", before):
        return "ask", True  # 'What time do we get to Seopjikoji?'
    if inside and going and has(rules.STOP_LATER, near):
        return "remove", True  # '우도는 내일 갈 거야'. 오늘 일정에서는 뺀다
    if going and not inside and not asking and has(rules.NOT_TODAY, near) and not has(rules.PLAN, text):
        return "skip", True
    if has(rules.DOABLE, text) and any(has(rules.SPOT_AFTER[k], near) or has(rules.SPOT_BEFORE[k], before) for k in ("first", "last")):
        return "visit", True  # '우도 먼저 갈 수 있을까?'
    swapping = has(rules.SWAP, text)
    if inside and m.value.startswith("r-") and has(rules.NOT_FOR_US, near):
        return "replace", True  # "that restaurant won't work"
    if not inside and any(t.role == "end" and 0 <= m.a - t.b < 40 for t in got["time"]) and has(r"在\s*$", before) and has(r"^\s*(?:吃|见|碰|集合|会合)", near):
        return "to", True  # '晚上八点约了表妹在偶来市场吃饭'
    drop = "replace" if swapping and (has(rules.ELSE_AFTER, near) or has(r"^\s*(?:은|는)?\s*말고", near) and has(r"바꿔|바꾸|대신", near)) else "remove"
    if has(rules.REORDER, text) and has(rules.SHIFT + r"|바꿔|바꾸|\b(?:change|swap|switch|reverse)\b|换|调", text):
        return ("keep" if inside else "visit"), True  # 순서만 바꿔 달라는 말이다
    if swapping and (has(rules.INTO_AFTER, near) or has(rules.INTO_BEFORE, before) and has(r"\b(?:swap|replace|change|switch|instead)\b|换|改", text)):
        return "visit", True  # '1번을 섭지코지로 바꿔 줘'의 섭지코지
    if has(rules.UNREMOVE, near):
        return ("keep" if inside else "other"), True
    if has(rules.GIVEN_UP_AFTER, near) and (has(r"(?:본래|원래)", near) or not has(r"[a-z一-鿿]", near[:12]) or has(ONCE + r"|\b(?:about|going) to ask\b|\bgonna\b|本来|原本|本想|想[说說]", before)):
        return ("keep" if inside else "other"), True  # '우도 가려다가 포기했어'
    if has(rules.NEAR_AFTER, near) or has(rules.NEAR_BEFORE, before):
        if has(FROM_AFTER, after) or has(FROM_BEFORE, before):
            return "from", True
        return ("keep" if inside else "area" if not going else "other"), True
    if has(rules.NOT_BEEN_AFTER, near) or has(rules.NOT_BEEN_BEFORE, before):
        return ("ask", False) if not has(WANTED, near) else ("keep" if inside else "visit", True)  # '우도는 아직 안 가 봤어'
    dated = has(r"^\s*\S{0,2}\s*(?:어제|저번에?|지난\S*|작년에?|재작년에?|예전에|전에)\s", after) and has(rules.PAST_AFTER, after)
    if dated or has(rules.PAST_AFTER, near) or has(rules.PAST_BEFORE, before) or has(r"^[^.!?]{0,24}(?:다\s*돌았|들렀었|갔던|가\s*봐서|다\s*봤|이미|逛烂|逛完|都去了)", near):
        m.past = True
        return ("replace" if inside and has(r"给?换|바꿔|바꾸|\b(?:something|somewhere) else\b|\bswap\b", text) else "remove" if inside else "skip"), True
    if has(rules.OUT_BEFORE, before) and has(r"^\s*out\b", near):
        return ("remove" if inside else "skip"), True
    if has(rules.KEEP_AFTER, near) or has(rules.KEEP_BEFORE, before):
        return "visit", True
    if has(r"^\s*(?:은|는)?\s*(?:말고|아니고|아니라)", near) and any(x.kind == "stop" and x.value != m.value and has(rules.REMOVE_AFTER, text[x.b :]) for x in rest):
        return ("keep" if inside else "other"), True  # '2번 말고 3번 빼 줘'
    if unwanted(before, near, swapping):
        return (drop if inside else "skip"), True
    if has(rules.STAY_MORE, near) or has(rules.STAY_MORE_BEFORE, before) or has(rules.STAY_LESS, near) or has(rules.STAY_LESS_BEFORE, before):
        return ("keep" if inside else "visit"), True
    if any(s.of == m.value and s.role in ("stay", "longer", "shorter") for s in got["span"]):
        return ("keep" if inside else "visit"), True  # '우도에서 두 시간 놀래'
    if has(r"^\s*(?:에서|에)?\s*(?:\S{1,3}째\s*)?(?:묵|자고\s*있|머물|한\s*달\s*살|살(?:고|아|다|이))", near) or has(FROM_BEFORE, before) and not has(rules.ADD_AFTER, near) or has(r"^\s*(?:앞|옆)\s*" + INN, near) or has(r"^\s*에서\s*(?:(?:오전|오후|아침|낮)?\s*\S{1,3}\s*시\s*(?:반|\d+\s*분)?\s*(?:쯤|경|에)*\s*)?(?:출발|나가|나갈|나서|나섭|나설)|^\s*(?:에\s*)?(?:지금\s*)?(?:있어|있는데|있습니다|인데|이야|이에요|예요|이고|임\b|도착했)", near):
        return "from", True
    if has(TO_BEFORE, before):
        return ("keep" if inside else "to"), True
    if has(r"(?:不是|not)\s*$", before):
        return ("keep" if inside else "other"), True
    wanted = has(rules.ADD_AFTER, near) or has(rules.ADD_BEFORE, before)
    must = has(MUST, near) or has(MUST_BEFORE, before)
    if inside:
        if asking and not swapping:
            return "ask", True
        if must or wanted and not (swapping and has(rules.ELSE_AFTER, near)):
            return "visit", True
        if swapping:
            return "replace", has(rules.ELSE_AFTER, after) or not m.named or has(r"\b(?:replace|swap|change)\b", before)
        return "keep", False
    if wanted or must or has(r"\b(?:definitely|must|is a must)\b", near[:20]):
        return "visit", True
    if has(r"\b(?:out|horribly|seasick|too far)\b", c.far_after[:50]) and has(r"\bso (?:that|it)'?s out\b", c.far_after[:80]):
        return "skip", True
    if asking:
        return "ask", True
    if has(rules.FIRST_THEN, after):
        return "other", True
    return "visit", False


# 끼니 ----------------------------------------------------------------------

MEAL_NO = (
    r"^\s*(?:is |are )?(?:included|provided) (?:at|in|with|by)\b|^\s*(?:can|could) (?:be )?skip|^[^，。]{0,4}回[^，。]{0,5}吃|^[^.!?。！？]{0,34}?(?:안\s*넣어|넣지\s*(?:마|말|않)|빼\s*(?:도\s*(?:돼|되)|줘|주세요))|^(?![^.!?]{0,10}아니면)[^.!?。！？]{0,18}?(?:먹었|먹고\s*(?:왔|나|출발)|때웠|해결|빼|생략|안\s*먹|필요\s*없|건너|예약|따로|알아서|패스|도시락|싸\s*(?:가|왔|갈|온)|김밥|됐(?:고|어|습)|신경\s*(?:안|쓰지)|숙소에서|호텔에서|집에서|약속|혼술)"
    r"|^\s*(?:can go|done\b|eaten\b|is (?:already )?(?:done|eaten|booked|sorted|covered|reserved|out|off)|at (?:the|our|my) (?:hotel|guesthouse|hostel|airbnb|house|resort)|in (?:the|our) (?:hotel|room)|plans?\b|so (?:dont|don'?t))|^[^，。！？]{0,8}(?:吃过|吃了|不用|自己|不吃|免|跳过|算了|订好|在酒店|另外|啃|带了|面包|不必)"
)
MEAL_NO_BEFORE = r"\b(?:meet\w*|seeing|joining)\b[^.!?,]{0,24}\bfor\s*$|\b(?:no|skip|without|not?|don'?t (?:need|plan|want)|already (?:had|ate|eaten)|had|ate|does a group|group)\s*(?:the\s+|any\s+)?$|(?:不吃|不用|跳过|吃过(?:了)?|已经吃了?)\s*$"
MEAL_YES = r"^[^.!?。！？]{0,10}?(?:아직|못\s*먹|안\s*먹었|\s전)|^[^.!?]{0,14}?(?:먹(?!었)|로|부탁|추천|까지|포함|안\s*먹(?:는대|어요))|^\s*(?:is a must|included|too|as well|please|somewhere)|^[^，。]{0,8}(?:还没|安排|想吃|要吃|一起|吃(?!过|了))"
MEAL_YES_BEFORE = r"(?:haven'?t (?:had|eaten)|proper|need|want|include|for|have|eat|还没吃|包括|安排)\s*(?:a |the |our |one |proper )*$"


def meal(text: str, m: Mention, c: Around) -> tuple[str, bool]:
    if has(r"^[^.!?]{0,8}?(?:아직|못\s*먹|안\s*먹었|\s전)|^[^，。]{0,2}还没", c.after) or has(r"haven'?t (?:had|eaten)\s*$|还没吃\s*$", c.before):
        return "yes", True
    if has(MEAL_NO, c.after) or has(MEAL_NO_BEFORE, c.before):
        return "no", True
    if has(r"^\s*(?:예배|약속|모임|회식|행사|공연|비행기|배\b)|^\s*(?:got|was|is|has been) (?:bumped|cancelled|canceled|moved|called off)|^\s*(?:reservation|booking|party|cruise)", c.after) or has(r"\b(?:gala|company|team|client|business|wedding|farewell)\s*$", c.before):
        return "other", True  # 따로 잡힌 자리라 일정에 넣을 끼니가 아니다
    if has(MEAL_YES, c.after) or has(MEAL_YES_BEFORE, c.before):
        return "yes", True
    return "yes", False


# 모두 ----------------------------------------------------------------------


def _groups(text: str, ms: list[Mention]) -> dict[int, tuple[str, str, str]]:
    """'성산일출봉이랑 우도는 가 봤어'처럼 이어 말한 이름들은 앞뒤 말을 함께 쓴다. 셋째 값은 다음 이름 앞까지만 자른 뒤 글이다."""
    out, run = {}, []
    names = [m for m in ms if m.kind in ("sight", "stop") and m.b > m.a]
    for m in [*names, None]:
        if run and (m is None or not rules.JOINER.fullmatch(text[run[-1].b : m.a])):
            for x in run:
                out[id(x)] = (text[: run[0].a], text[run[-1].b :], text[run[-1].b : m.a if m else None])
            run = []
        if m:
            run.append(m)
    return out


def guess(text: str, ms: list[Mention], today, going: bool) -> list[Mention]:
    """말마다 쓰임을 짐작해 role과 sure를 채운다."""
    times, days = [m for m in ms if m.kind == "time"], [m for m in ms if m.kind == "day"]
    got = {"time": times, "span": [m for m in ms if m.kind == "span"]}
    places = [m for m in ms if m.kind in ("sight", "stop")]
    groups = _groups(text, ms)
    asked = has(rules.PLEASE, text) or has(rules.PLAN, text) or has(r"자(?=[\s.!?~]|$)|싶|땡|있는\s*데|想|要|\b(?:want|love|like|need)\b", text)
    order = {"time": 0, "span": 0, "day": 0, "money": 0}
    for m in sorted(ms, key=lambda m: order.get(m.kind, 1)):
        if m.role:
            continue  # '그거 빼 줘'처럼 찾을 때 이미 쓰임을 안 말
        c = around(text, m)
        if m.kind == "time":
            m.role, m.sure = clock(text, m, c, times)
        elif m.kind == "span":
            m.role, m.sure = length(text, m, c, going, places)
        elif m.kind == "day":
            m.role, m.sure = day(m, c, days, today, text)
        elif m.kind == "money":
            m.role, m.sure = money(m, c)
        elif m.kind == "town":
            m.role, m.sure = town(text, m, c, got, going)
        elif m.kind == "area":
            m.role, m.sure = area(m, c, going)
        elif m.kind in ("sight", "stop"):
            m.role, m.sure = place(text, m, got, going, groups[id(m)], [x for x in places if x.a >= m.b])
        elif m.kind == "meal":
            m.role, m.sure = meal(text, m, c)
        else:
            m.role, m.sure = taste(text, m, c, not going or asked)
    if not going and not any(d.role == "trip" for d in days) and any(m.kind in ("area", "town", "sight") and m.role in ("area", "from", "visit") or m.kind == "time" and m.role == "end" for m in ms):
        for d in days:  # '내일 비 온대. 아이 둘이랑 동쪽에서 5시까지'의 내일은 여행 날이기도 하다
            if d.role == "other" and not d.sure and has(SKY_THAT_DAY, text[d.b :]):
                d.role, d.sure = "trip", True
    for m in ms if going else []:  # '서쪽은 내일 갈 거야', '우도는 내일 가자'의 내일은 지금 짜는 여행의 날이 아니다
        rx = rules.AREA_LATER if m.role == "avoid" and m.kind in ("area", "town") else rules.STOP_LATER if m.role == "remove" else rules.NOT_TODAY if m.role == "skip" else None
        later = re.search(rx, text[m.b :], re.I) if rx else None
        for d in days if later else []:
            if d.a < m.b + later.end() and d.a >= m.b:
                d.role, d.sure = "other", True
    return ms
