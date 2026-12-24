"""이름을 대지 않은 물음과 할 수 없는 일을 물은 말. 자료에 없는 것을 지어내거나 상관없는 곳으로 답하지 않는지 본다."""

import re
from datetime import date

import pytest
from helpers import FakeModel, Talk, texts

from app import answers

SOUTH = {"ko": "내일 부모님과 서귀포를 천천히 둘러보고 싶어. 어머니가 무릎이 안 좋으셔.", "en": "Tomorrow I want to see Seogwipo slowly with my parents. My mother has a bad knee.", "zh": "明天想和父母慢慢逛西归浦，妈妈膝盖不太好。"}
MADE_UP = {"ko": "이곳은 언제나 무료입니다.", "en": "Everything there is free.", "zh": "那里都是免费的。"}  # 모델에게 맡기면 나올 엉뚱한 말
NOTHING = {"ko": "안내 자료에 없는 내용입니다.", "en": "I do not have that information.", "zh": "资料中没有这方面的信息。"}


def asked(real, lang: str, *said: str, writes: str | None = None) -> tuple[Talk, list, list[str]]:
    """일정을 짜 둔 뒤 차례로 묻는다. (대화, 마지막 차례의 사건, 출처)"""
    t = Talk(real, FakeModel(writes=MADE_UP[lang] if writes is None else writes), lang)
    t.say(SOUTH[lang])
    had = t.stops
    for s in said:
        ev = t.say(s)
    assert t.stops == had
    return t, ev, [x["id"] for n, d in ev if n == "sources" for x in d["items"]]


@pytest.mark.parametrize(("lang", "said", "fact"), [
    ("ko", "주차는 어디에 해?", "천지연폭포: 주차는 무료입니다."), ("en", "Where can we park?", "Cheonjiyeon Waterfall: Parking is free."), ("zh", "停车停在哪里？", "天地渊瀑布：停车免费。"),
    ("ko", "유모차 끌고 다닐 수 있어?", "유모차로 다닐 수 있습니다."), ("en", "Is it stroller friendly?", "are fine with a stroller."), ("zh", "可以推婴儿车吗？", "可以推婴儿车。"),
    ("ko", "예약해야 돼?", "예약 없이 갈 수 있습니다."), ("en", "Do we need to book?", "can be visited without booking."), ("zh", "需要预约吗？", "无需预约。"),
])
def test_a_question_without_a_name_is_about_the_plan(real, lang, said, fact):
    t, ev, sources = asked(real, lang, said)
    assert fact in " ".join(texts(ev)) and sources and {*sources} <= {*t.stops}
    assert all(d["by"] == "code" for n, d in ev if n == "say")


@pytest.mark.parametrize(("lang", "said", "answer"), [
    ("ko", "화장실은 있어?", "들르는 곳의 화장실 정보는 자료에 없습니다."), ("en", "Are there toilets?", "The data has no restroom information for the stops in this itinerary."), ("zh", "有洗手间吗？", "资料中没有行程各站的洗手间信息。"),
    ("ko", "신용카드로 결제할 수 있어?", "카드 결제 정보는 자료에 없습니다."), ("en", "Can I pay by credit card?", "The data has no information on card payment."), ("zh", "可以用支付宝吗？", "资料中没有刷卡和移动支付方面的信息。"),
    ("ko", "할랄 식당 있어?", "할랄 음식 정보는 자료에 없습니다."), ("en", "Is there a halal restaurant?", "The data has no information on halal food."), ("zh", "有清真餐厅吗？", "资料中没有清真餐饮方面的信息。"),
])
def test_no_data_means_no_places(real, lang, said, answer):
    _, ev, sources = asked(real, lang, said)
    assert texts(ev)[0] == answer and not sources
    assert MADE_UP[lang] not in texts(ev)


@pytest.mark.parametrize(("lang", "said", "answer"), [
    ("ko", "식당에 주차할 수 있어?", "제주오성의 주차 정보는 자료에 없습니다."), ("ko", "식당 직원이 영어 할 줄 알아?", "제주오성의 외국어 안내 정보는 자료에 없습니다."),
    ("en", "Does the restaurant have an English menu?", "The data has no foreign-language service information for Jeju Oseong."), ("zh", "餐厅会说中文吗？", "资料中没有济州五星的外语服务信息。"),
])
def test_the_restaurant_is_the_one_in_the_plan(real, lang, said, answer):
    t, ev, sources = asked(real, lang, said)
    out = " ".join(texts(ev))
    assert answer in out and real.restaurants["r-jeju-oseong"]["phone"] in out and MADE_UP[lang] not in out
    assert sources == ["r-jeju-oseong"]


@pytest.mark.parametrize(("lang", "said", "answer"), [
    ("ko", "이 일정 카톡으로 보낼 수 있어?", "일정을 보내거나 저장하는 기능은 없습니다."), ("ko", "일정 저장할 수 있어?", "일정을 보내거나 저장하는 기능은 없습니다."), ("ko", "카톡으로 보내 줘", "일정을 보내거나 저장하는 기능은 없습니다."),
    ("ko", "이 일정 친구한테 공유하고 싶은데 어떻게 해?", "일정을 보내거나 저장하는 기능은 없습니다."), ("en", "Can I share this plan with a friend?", "I cannot send or save the itinerary."), ("en", "Save this itinerary", "I cannot send or save the itinerary."),
    ("zh", "可以把行程分享给朋友吗？", "暂不支持发送或保存行程"), ("zh", "帮我保存行程", "暂不支持发送或保存行程"),
    ("ko", "버스로 얼마나 걸려?", "렌터카와 대중교통은 안내하지 않습니다."), ("en", "How long does it take by bus?", "I do not cover rental cars or public transport."), ("zh", "坐公交车要多久？", "暂不提供租车和公共交通信息"),
])
def test_things_it_cannot_do(real, lang, said, answer):
    _, ev, sources = asked(real, lang, said)
    assert texts(ev)[0].startswith(answer) and len(texts(ev)) == 1 and not sources


def test_a_walk_from_the_parking_lot_is_not_parking(real):
    bunker = real.places["bunker-des-lumieres"]
    assert not any(answers._sentences(bunker, "parking", lang) for lang in ("ko", "en", "zh"))
    assert all(answers._sentences(real.places["walart-museum"], "parking", lang) for lang in ("ko", "en", "zh"))


def test_a_bus_question_after_a_place(real):
    _, ev, _ = asked(real, "en", "Tell me about Yeomiji Botanic Garden", "How long does it take by bus?")
    assert texts(ev) == ["I do not cover rental cars or public transport. Travel times are by car."]


@pytest.mark.parametrize("said", ["save it for last", "사진 저장할 만한 곳 있어?", "Which place is best for the last stop?", "행궁은 보존이 잘 되어 있어?"])
def test_other_meanings_of_save(said):
    assert not answers.beyond(said, "ko")


@pytest.mark.parametrize(("lang", "said", "first", "second"), [
    ("ko", "여미지식물원 휠체어로 갈 수 있어?", "여미지식물원을 휠체어로 다닐 수 있는지는 확인하지 못했습니다.", "계단과 비탈"),
    ("en", "Can we use a wheelchair at Yeomiji Botanical Garden?", "Wheelchair access at Yeomiji Botanic Garden is not confirmed.", "steps and slopes"),
    ("zh", "如美地植物园可以用轮椅吗？", "如美地植物园能否使用轮椅尚未确认。", "台阶和斜坡"),
    ("en", "Can my father use a wheelchair at Aqua Planet?", "Here is what the data says about Aqua Planet Jeju.", "Wheelchairs can be borrowed free of charge."),
])
def test_a_wheelchair_is_not_a_stroller(real, lang, said, first, second):
    _, ev, _ = asked(real, lang, said)
    assert texts(ev)[0] == first and second in texts(ev)[1]
    assert not any(w in " ".join(texts(ev)) for w in ("유모차", "stroller", "婴儿车"))


@pytest.mark.parametrize(("lang", "said", "writes"), [
    ("ko", "공항 면세점은 어떤 브랜드가 있어?", "안내 자료에 면세점 정보가 없습니다. 맑은 날에 걷기 편합니다."), ("en", "Which brands are in the airport shop?", "You do not have that information. It is a nice day to walk."), ("zh", "机场免税店有哪些牌子？", "资料中没有免税店的信息。天气好的时候很好走。"),
])
def test_a_model_without_an_answer_says_one_fixed_line(real, lang, said, writes):
    _, ev, sources = asked(real, lang, said, writes=writes)
    assert texts(ev) == [NOTHING[lang]] and not sources


@pytest.mark.parametrize(("lang", "said", "head"), [("ko", "제주도에서 비 오면 어디 가면 좋아?", "비가 와도 볼 수 있는 곳으로 "), ("en", "Where should I go in Jeju if it rains?", "Places that work even in the rain: "), ("zh", "济州岛下雨的话去哪里好？", "下雨也能参观的地方有")])
def test_where_to_go_in_the_rain_is_a_question(real, lang, said, head):
    t = Talk(real, FakeModel(down=True), lang)
    ev = t.say(said)
    ids = [x["id"] for n, d in ev if n == "sources" for x in d["items"]]
    assert not t.sess.plan and texts(ev)[0].startswith(head) and len(texts(ev)) == 4
    assert len(ids) == 3 and all(real.places[i]["rain"] == "fine" for i in ids)


@pytest.mark.parametrize("said", ["내일 어디 가면 좋을까?", "아이랑 갈 만한 곳 어디 있어?", "비 오는데 어디 가면 좋을지 코스 짜 줘"])
def test_a_question_with_a_trip_in_it_gets_a_plan(real, said):
    t = Talk(real)
    t.say(said)
    assert t.sess.plan


@pytest.mark.parametrize(("lang", "said"), [("ko", "흑돼지 맛집 추천해 줘"), ("en", "Where can I eat black pork?"), ("zh", "哪里可以吃黑猪肉？")])
def test_black_pork_restaurants_only(real, lang, said):
    t = Talk(real, lang=lang)
    ids = [x["id"] for n, d in t.say(said) if n == "sources" for x in d["items"]]
    assert ids and all("black-pork" in real.restaurants[i]["tags"] for i in ids)


@pytest.mark.parametrize(("lang", "said"), [("ko", "환전은 어디서 해?"), ("en", "Where can I exchange money?"), ("zh", "哪里可以换钱？")])
def test_a_question_is_never_small_talk(real, lang, said):
    """규칙이 갈래를 정하지 못해도 묻는 말이면 자료로 답한다. 인사로 받으면 모델이 아는 척한다."""
    _, ev, sources = asked(real, lang, said, writes=NOTHING[lang])
    assert ev[-1][1]["intent"] == "ask" and texts(ev) == [NOTHING[lang]] and not sources


# 둘째 확인에서 나온 말들 ------------------------------------------------------


@pytest.mark.parametrize(("lang", "said"), [
    ("ko", "덕분에 주차도 편했어 고마워"), ("ko", "숙소는 이미 예약했어"), ("ko", "우리 강아지 이름은 콩이야"), ("ko", "고마워! 사진 많이 찍을게"), ("ko", "고마워 예약은 내가 할게"), ("ko", "좋아! 짐 챙길게"), ("ko", "오늘 기분이 좋다"), ("ko", "안녕, 너는 누구야?"), ("ko", "예약 대신 해 줄 수 있어?"), ("en", "I feel great today"),
    ("en", "Thanks, the photos look great!"), ("en", "Nice pictures!"), ("en", "I love dogs"), ("en", "Parking was easy, thank you!"), ("en", "We already booked the hotel"), ("en", "Thanks, I'll book the tickets myself"),
    ("zh", "停车很方便，谢谢"), ("zh", "我们已经预约好酒店了"), ("zh", "谢谢！我们会多拍照"), ("zh", "你们会说中文吗？"), ("zh", "你会不会说中文？"), ("zh", "我只会说中文，可以吗？"),
])
def test_a_remark_is_not_a_question(real, lang, said):
    """시설 이름이 나왔다고 묻는 말로 받지 않는다."""
    _, ev, sources = asked(real, lang, said)
    assert ev[-1][1]["intent"] == "chat" and not sources


@pytest.mark.parametrize(("lang", "said", "answer"), [
    ("ko", "유모차 빌릴 수 있나요?", "천지연폭포는 유모차를 빌릴 수 있습니다."), ("ko", "유모차 대여돼?", "천지연폭포는 유모차를 빌릴 수 있습니다."), ("ko", "유모차 가격은?", "빌리는 요금은 자료에 없습니다."),
    ("en", "Can I rent a stroller there?", "Cheonjiyeon Waterfall has strollers to borrow."), ("zh", "可以租婴儿车吗？", "天地渊瀑布可以借用婴儿车。"),
    ("ko", "차 어디에 대?", "천지연폭포: 주차는 무료입니다."), ("ko", "차는 어디에 세워요?", "천지연폭포: 주차는 무료입니다."), ("en", "Do we need tickets in advance?", "can be visited without booking."), ("zh", "需要提前买票吗？", "无需预约。"),
    ("ko", "예약이 필요한 곳은 어디야?", "예약 없이 갈 수 있습니다."), ("en", "Which places need booking?", "can be visited without booking."), ("zh", "哪些需要预约？", "无需预约。"),
    ("en", "Can we take photos inside?", "The data has no photography information for the stops in this itinerary."), ("zh", "餐厅会说中文吗？", "可以拨打韩国旅游咨询热线1330询问。"),
])
def test_everyday_words_for_services(real, lang, said, answer):
    _, ev, _ = asked(real, lang, said)
    assert answer in " ".join(texts(ev))


@pytest.mark.parametrize(("lang", "said"), [("ko", "차 빌릴 수 있어?"), ("ko", "렌트카 가격은?"), ("en", "Can we rent a car?"), ("zh", "可以租车吗？")])
def test_a_car_is_still_a_car(lang, said):
    assert answers.beyond(said, lang) and not answers.beyond({"ko": "유모차 빌릴 수 있어?", "en": "Can we rent a stroller?", "zh": "可以租婴儿车吗？"}[lang], lang)


def test_where_strollers_are_lent(real):
    t = Talk(real, FakeModel(down=True), "en")
    ev = t.say("Where can I rent a stroller?")
    ids = [x["id"] for n, d in ev if n == "sources" for x in d["items"]]
    assert not t.sess.plan and ids and all(real.places[i]["stroller_rental"] in ("yes", "free") for i in ids)


@pytest.mark.parametrize(("lang", "said", "parts"), [
    ("ko", "주차비 포함해서 전부 얼마야?", ["어른 3명의 비용은 모두 ", "이 금액에 주차비는 들어 있지 않습니다.", "천지연폭포: 주차는 무료입니다."]), ("en", "Does the total cost include parking?", ["For 3 adults, the total is ", "This does not include parking.", "Parking is free."]), ("zh", "总费用包括停车费吗？", ["大人3位一共", "这个金额不包括停车费。", "停车免费。"]),
    ("ko", "사진 찍는 시간까지 합쳐서 몇 시에 끝나?", ["마지막 방문은 "]), ("en", "What time do we finish if we stop to take photos?", ["The last visit ends at "]),
    ("ko", "비 오면 유모차 괜찮아?", ["비가 오", "유모차로 다닐 수 있습니다."]), ("ko", "입장료랑 주차비 얼마야?", ["입장료는 ", "주차는 무료입니다."]),
    ("en", "We'll take the bus back to the hotel, when do we finish?", ["I do not cover rental cars or public transport.", "The last visit ends at "]),
])
def test_the_plan_comes_first(real, lang, said, parts):
    """주차나 사진 이야기가 섞여도 정작 물은 비용, 끝나는 시각, 비가 올 때를 답한다."""
    _, ev, _ = asked(real, lang, said)
    out = " ".join(texts(ev))
    assert all(x in out for x in parts)


@pytest.mark.parametrize(("lang", "said", "words"), [("ko", "1인당 얼마야?", "비용은 한 사람에 {}입니다."), ("ko", "한 사람 입장료는 얼마야?", "입장료는 한 사람에 {}입니다."), ("en", "What does it cost for each of us?", "The cost is {} per person."), ("en", "How much is it per person?", "The cost is {} per person."), ("zh", "人均多少钱？", "每人费用{}。"), ("zh", "每人多少钱？", "每人费用{}。")])
def test_the_share_of_one_person(real, lang, said, words):
    t, ev, _ = asked(real, lang, said)
    n = t.sess.plan["totals"]["tickets" if "입장료" in said else "cost"] // 3
    assert texts(ev)[0].startswith(words.format(answers.won(n, lang)))


def test_with_children_it_is_an_average(real):
    t = Talk(real, FakeModel(down=True), "ko")
    t.say("애 둘 데리고 동쪽. 오후 5시까지")
    assert texts(t.say("1인당 얼마야?"))[0].startswith("아이는 요금이 달라 평균으로 셈하면 ")


@pytest.mark.parametrize(("lang", "said"), [("ko", "흑돼지 맛집 어디 있어?"), ("ko", "흑돼지집 어디 있어?"), ("en", "Any black pork restaurants nearby?"), ("zh", "哪里能吃到黑猪肉？"), ("zh", "黑猪肉在哪里吃？")])
def test_where_to_eat_black_pork(real, lang, said):
    r = real.restaurants["r-kkamang-dwaeji-jungmun"]
    _, ev, sources = asked(real, lang, said)
    out = " ".join(texts(ev))
    assert sources == [r["id"]] and all(x in out for x in (r[lang], r["menu"][lang], r["open"], r["close"], answers.won(r["adult"], lang)))


@pytest.mark.parametrize(("lang", "said", "answer"), [("ko", "흑돼지집 어디 있어?", "이 날짜와 지역에 맞는 흑돼지 음식점은 찾지 못했습니다."), ("en", "Where can we eat black pork?", "I found no restaurant serving black pork for this day and area."), ("zh", "黑猪肉在哪里吃？", "在这个日期和区域没有找到供应黑猪肉的餐厅。")])
def test_no_other_food_in_its_place(real, lang, said, answer):
    t = Talk(real, FakeModel(down=True), lang)
    t.say({"ko": "서쪽에서 저녁 8시까지", "en": "In the west until 8 pm", "zh": "在西部玩到晚上8点"}[lang])
    ev = t.say(said)
    assert texts(ev) == [answer] and not [1 for n, _ in ev if n == "sources"]


@pytest.mark.parametrize(("lang", "said", "answer"), [("ko", "주차 편한 식당 추천해 줘", "음식점의 주차 정보는 자료에 없으니 가기 전에 전화로 확인하세요."), ("ko", "강아지 데려가도 되는 식당 있어?", "음식점의 반려동물 정보는 자료에 없으니 가기 전에 전화로 확인하세요."), ("en", "Any restaurant that allows dogs?", "The data has no pet information for restaurants, so please call ahead."), ("zh", "推荐一家好停车的餐厅", "资料中没有餐厅的停车信息，去之前请先电话确认。")])
def test_a_restaurant_with_a_wish_nobody_wrote_down(real, lang, said, answer):
    _, ev, sources = asked(real, lang, said)
    assert texts(ev)[-1] == answer and sources and all(i in real.restaurants for i in sources)


def test_cafes_in_three_languages(real):
    got = {tuple(asked(real, lang, said)[2]) for lang, said in (("ko", "가는 길에 카페 있어?"), ("en", "Is there a cafe on the way?"), ("en", "Is there a cafe nearby?"), ("en", "Are there any cafes?"), ("zh", "路上有咖啡馆吗？"))}
    assert len(got) == 1 and all(got)


def test_a_cafe_street_parking_lot_is_not_a_cafe(real):
    t = Talk(real, FakeModel(down=True), "zh")
    t.say("三个朋友想在西部看海、喝咖啡，到晚上8点。总预算15万韩元。")
    assert "停车" not in " ".join(texts(t.say("附近有咖啡馆吗？")))


@pytest.mark.parametrize(("lang", "said", "kind", "region"), [
    ("ko", "비 오면 서귀포에서 어디 가면 좋아?", "rain", "south"), ("ko", "비 오면 성산에서 어디 가면 좋아?", "rain", "east"), ("en", "If it rains, where can we go in Jungmun?", "rain", "south"), ("en", "What should we do in Seogwipo on a rainy day?", "rain", "south"), ("zh", "西归浦下雨可以去哪？", "rain", "south"), ("zh", "如果下雨，中文那边去哪里好？", "rain", "south"),
    ("ko", "바람 불면 어디 가면 좋아?", "wind", ""), ("ko", "바람 많이 부는데 어디 가면 좋아?", "wind", ""), ("en", "Where should we go when it's windy?", "wind", ""), ("zh", "刮大风的话去哪里好？", "wind", ""), ("ko", "추우면 어디 가면 좋아?", "cold", ""), ("en", "Where should we go when it's cold?", "cold", ""), ("zh", "天冷去哪里好？", "cold", ""),
    ("ko", "휠체어로 갈 수 있는 곳 어디야?", "wheelchair", ""), ("en", "Which attractions are wheelchair accessible?", "wheelchair", ""), ("zh", "哪些景点可以坐轮椅？", "wheelchair", ""), ("ko", "제주에서 어디가 제일 좋아?", "any", ""),
])
def test_where_to_go_and_why(real, lang, said, kind, region):
    """일정 없이 갈 곳을 물으면 일정을 짜지 않고, 물은 까닭에 맞는 곳만 댄다."""
    t = Talk(real, FakeModel(down=True), lang)
    ev = t.say(said)
    places = [real.places[x["id"]] for n, d in ev if n == "sources" for x in d["items"]]
    fits = {"rain": lambda p: p["rain"] == "fine", "wheelchair": answers.wheelchair_ok, "any": bool}.get(kind, lambda p: p["setting"] == "indoor")
    assert not t.sess.plan and len(places) == 3 and all(fits(p) and region in ("", p["region"]) for p in places)
    assert texts(ev)[0].startswith(answers.WHERE[kind][0][("ko", "en", "zh").index(lang)])


def test_a_town_is_read_in_english(real):
    t = Talk(real, FakeModel(down=True), "en")
    t.say("What can we do in Seogwipo?")
    assert t.stops and {real.region_of(i) for i in t.stops} == {"south"}


@pytest.mark.parametrize(("lang", "said", "plan", "there"), [
    ("zh", "请给我分享一个明天的行程", False, False), ("zh", "把行程分享给朋友", True, True), ("en", "Save it for tomorrow", True, False), ("en", "save it", True, True), ("en", "Print this for my mom", True, True),
    ("en", "How big is the black pork, can we share it?", True, False), ("en", "Can I share this plan with a friend?", True, True), ("ko", "일정 카톡으로 보내 줘", True, True),
])
def test_what_sharing_means(lang, said, plan, there):
    assert bool(answers.beyond(said, lang, plan)) == there


def test_the_one_it_is_shared_with_does_not_travel(real):
    t, ev, _ = asked(real, "en", "Share this itinerary with my mom")
    assert t.sess.cond.adults == 3 and texts(ev) == answers.beyond("save it", "en")


@pytest.mark.parametrize(("said", "none"), [
    ("자료에 따르면 계단이 없는 평평한 길을 따라 폭포를 볼 수 있습니다.", False), ("It is a small gallery, and you do not need to know much about art to enjoy it.", False), ("资料显示这里没有台阶，沿着平路就能看到瀑布。", False),
    ("안내 자료에 면세점 정보가 없습니다.", True), ("You do not have that information.", True), ("资料中没有免税店的信息。", True), ("자료에서 확인할 수 없습니다.", True), ("The facts do not mention it.", True),
])
def test_no_stairs_is_an_answer(said, none):
    assert bool(re.search(answers.NO_ANSWER, said, re.I)) == none


def test_hours_of_every_place(real):
    """어느 곳의 운영시간을 물어도 답이 나온다."""
    for p in real.places.values():
        for lang in ("ko", "en", "zh"):
            assert all(answers.hours_lines(real, p, date(2026, 12, 25), lang))


@pytest.mark.parametrize(("lang", "said"), [("ko", "천지연폭포 몇 시까지 해?"), ("en", "What time does Cheonjiyeon Waterfall close?"), ("zh", "天地渊瀑布几点关门？")])
def test_hours_question(real, lang, said):
    _, ev, _ = asked(real, lang, said)
    assert not [d for n, d in ev if n == "error"] and re.search(r"\d\d:\d\d", " ".join(texts(ev)))
