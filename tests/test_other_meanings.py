"""같은 낱말이 다른 뜻으로 쓰인 말. 앞 문장은 바꾸지 않아야 하고, 뒤에 둔 짝 문장은 그대로 들어야 한다."""

import re

import pytest
from helpers import Talk, texts

from app.facts import plan_facts
from app.guard import objection

EAST = {"ko": "내일 둘이 동부 하루 코스", "en": "Two adults in the east tomorrow", "zh": "明天两个大人去东部"}
PARENTS = {
    "ko": "내일 부모님과 서귀포를 천천히 둘러보고 싶어. 어머니가 무릎이 안 좋으셔.",
    "en": "Tomorrow I want to see Seogwipo slowly with my parents. My mother has a bad knee.",
    "zh": "明天想和父母慢慢逛西归浦，妈妈膝盖不太好。",
}


def after(store, said: str, first: dict | None = None) -> tuple[Talk, list[str], str]:
    """한 마디를 듣고 난 대화와 그 앞의 일정, 답을 돌려준다."""
    lang = "ko" if re.search("[가-힣]", said) else "zh" if re.search("[一-鿿]", said) else "en"
    t = Talk(store, lang=lang)
    if first:
        t.say(first[lang])
    before = t.stops if first else []
    return t, before, " / ".join(texts(t.say(said)))


# 첫마디 ----------------------------------------------------------------------


@pytest.mark.parametrize("said", [
    "오늘 저녁 흑돼지 먹을 거야. 지금부터 코스 짜 줘", "Black pork for dinner tonight, please plan the rest of today", "今天玩一天，今晚吃黑猪肉", "Plan today for two, with seafood tonight",
    "오늘 저녁에 비행기 타요. 지금부터 어디 갈까요?", "오늘 저녁에 공항 가야 해요. 그때까지 코스 짜 주세요", "Leaving Jeju tonight, plan the rest of the day", "We have tickets for a show tonight at 8. Plan the day until then", "今晚坐船离开，帮我安排今天的路线",
])
def test_the_day_before_tonight_is_not_thrown_away(store, said):
    t, _, _ = after(store, said)
    assert t.sess.cond.start == 760 and t.stops


@pytest.mark.parametrize("said", ["오늘 저녁에 갈 만한 데 추천해 줘", "What can two of us do tonight?", "今晚去哪里玩？"])
def test_an_evening_out(store, said):
    t, _, _ = after(store, said)
    assert t.sess.cond.start == 1050 and t.stops


@pytest.mark.parametrize("said", [
    "내일 오후에 집에 가요. 오전에 어디 갈까요?", "내일 오후에 렌터카 반납해야 해요. 그 전까지 코스 짜 줘", "내일 오후에 회의가 있어서 오전에만 돌아볼 수 있어요", "Our flight home is tomorrow afternoon. Plan the morning", "明天下午坐飞机走，上午去哪里",
    "내일 오후 일곱 시까지 동부 코스 짜 줘", "내일 오후에 우도 들어가려고 해. 하루 코스 짜 줘", "Tomorrow afternoon we'd like to visit Udo. Plan the whole day please", "明天下午想去牛岛，请安排一天", "내일 오후에 성산일출봉 가고 싶어요. 오전엔 어디 가면 좋을까요?",
    "내일 오전엔 쉬엄쉬엄 바다 산책하고 오후엔 박물관 가고 싶어", "내일 오전은 빼곡하게, 오후는 여유롭게 짜 주세요",
])
def test_the_morning_is_not_thrown_away(store, said):
    t, _, _ = after(store, said)
    assert t.sess.cond.start == 540


@pytest.mark.parametrize(("said", "start"), [("내일 오후에만 놀래", 780), ("내일 오후 코스 짜 줘", 780), ("Tomorrow afternoon only, two adults in the north", 780), ("明天只有下午有空，两个人去西边", 780), ("내일 오전엔 쉬고 오후에 동부 코스 짜 줘", 720)])
def test_only_the_afternoon(store, said, start):
    assert after(store, said)[0].sess.cond.start == start


@pytest.mark.parametrize("said", ["차 없이 버스로 다닐 코스 짜 줘", "뚜벅이 여행 코스 짜 줘", "Plan a day without a car", "没有车，请安排行程"])
def test_without_a_car_there_is_still_a_plan(store, said):
    t, _, line = after(store, said)
    assert t.stops and re.search("자동차 기준|by car|按自驾", line)


@pytest.mark.parametrize("said", [
    "남자친구가 5살 많아요. 내일 데이트 코스 짜 주세요", "여자친구랑 3살 차이예요. 내일 데이트할 곳 추천해 줘", "3살 강아지랑 같이 갈 만한 데 추천해 줘", "My dog is 3 years old, can he come?",
    "36개월 아기는 무료예요?", "5살이면 무료인가요?", "제가 7살 때 살던 곳이에요", "결혼 10개월 됐어요", "我10岁的时候来过",
])
def test_an_age_that_is_no_child_of_theirs(store, said):
    assert after(store, said)[0].sess.cond.children == 0


@pytest.mark.parametrize("said", ["5살 어린이랑 내일 동부", "내일 7개월 아기랑 서부", "Plan the east tomorrow with our 5 year old", "明天带5岁的孩子去东部"])
def test_the_age_of_a_child(store, said):
    assert after(store, said)[0].sess.cond.children == 1


@pytest.mark.parametrize("said", [
    "서울 날씨는 추운데 여기는 어때요? 내일 갈 만한 데 추천해 줘", "부산 여행 때처럼 바다랑 맛집 위주로 내일 코스 짜 줘", "After a trip to Busan we want a quiet day tomorrow, plan it", "首尔的行程结束了，明天请安排一天", "喜欢看电影，明天想去取景地",
])
def test_another_city_in_passing(store, said):
    assert after(store, said)[0].stops


@pytest.mark.parametrize("said", ["부산 여행 코스 짜 줘", "Plan a trip to Busan", "推荐一部电影"])
def test_what_is_not_jeju(store, said):
    assert not after(store, said)[0].stops


# 일정 없이 묻는 말 -------------------------------------------------------------


@pytest.mark.parametrize("said", [
    "오늘 밤에 비 와?", "오늘 저녁에 동문시장 열어?", "오늘 저녁 뭐 먹지?", "Is the night market open tonight?", "今晚下雨吗？", "Is it open between 1 and 5?", "Does it cost between 5 and 10 dollars?",
    "싼 맛집 알려줘", "Where can we watch the sunset?", "The view is amazing!", "노을이 예쁘네요", "昨天的日落很漂亮",
])
def test_a_question_or_a_remark_makes_no_plan(store, said):
    assert not after(store, said)[0].stops


@pytest.mark.parametrize(("said", "day"), [("내일 비 와?", "12월 23일"), ("모레 비 와요?", "12월 24일"), ("明天天气怎么样？", "12月23日"), ("周六天气怎么样？", "12月26日"), ("오늘 저녁 날씨 어때?", "12월 22일")])
def test_the_weather_of_the_day_they_name(store, said, day):
    assert day in after(store, said)[2]


# 일정을 두고 하는 말 -------------------------------------------------------------


@pytest.mark.parametrize("said", [
    "내일 오후에 미팅 있어", "내일 오후에는 숙소에서 쉴래", "오전은 그대로 두고 오후만 바꿔 줘", "We have a meeting tomorrow afternoon", "Keep tomorrow afternoon free", "明天下午要开会",
])
def test_the_morning_of_the_plan_stays(store, said):
    assert after(store, said, EAST)[0].sess.cond.start == 540


@pytest.mark.parametrize("said", ["오후에만 다닐래", "Afternoon only please"])
def test_the_afternoon_of_the_plan(store, said):
    assert after(store, said, EAST)[0].sess.cond.start == 780


@pytest.mark.parametrize("said", [
    "노을 보고 싶어", "We want to see the sunset",
    "Not too expensive at all!", "Is it too expensive?", "My hotel is too expensive", "렌터카가 너무 비싸네요", "너무 비싸면 어떡해?", "不是太贵", "贵了一点但是可以接受",
    "That doesn't seem too far", "너무 멀진 않네", "너무 멀면 안 가도 돼", "不算太远",
    "Is there somewhere else to eat?", "Can we go somewhere else if it rains?", "여기 말고 다른 데도 가 봤어?", "换个地方停车可以吗？",
    "妈妈也想去看瀑布", "엄마도 같이 갈 거예요", "My dad is coming to pick us up", "노을 지는 거 보고 싶었는데 아쉽네",
])
def test_the_plan_stays(store, said):
    t, before, _ = after(store, said, PARENTS)
    assert t.stops == before and not t.sess.cond.thrifty and t.sess.cond.adults == 3


@pytest.mark.parametrize("said", ["너무 비싸", "That's too expensive", "太贵了", "좀 더 싸게 안 될까?"])
def test_a_plan_that_costs_too_much(store, said):
    t, before, _ = after(store, said, EAST)
    assert t.sess.cond.thrifty and t.stops != before


@pytest.mark.parametrize("said", ["너무 멀어", "that's too far", "太远了", "여기 말고 다른 데 갈래", "somewhere else please"])
def test_other_places(store, said):
    t, before, _ = after(store, said, EAST)
    assert t.stops != before


@pytest.mark.parametrize("said", ["저녁도 저렴하게 먹고 싶어", "A cheap dinner too please"])
def test_a_cheap_dinner_leaves_lunch_alone(store, said):
    t, before, _ = after(store, said, EAST)
    lunch = [s["id"] for s in t.sess.plan["stops"] if s["meal"] == "lunch"]
    assert lunch and set(lunch) <= set(before) and any(s["meal"] == "dinner" for s in t.sess.plan["stops"])


@pytest.mark.parametrize(("said", "minutes"), [("Shorten it to 2 hours", 120), ("Reduce it to 90 minutes", 90), ("1시간 반 코스로 바꿔 줘", 90)])
def test_a_new_length_for_the_day(store, said, minutes):
    c = after(store, said, EAST)[0].sess.cond
    assert c.end - c.start == minutes


@pytest.mark.parametrize(("first", "drop", "wish", "undo", "line"), [
    ("내일 둘이 동부 하루 코스", "두 번째 장소 빼 줘", "저녁은 8시쯤", "되돌려 줘", "방금 말씀하신 조건을 되돌렸습니다"),
    ("Two adults in the east tomorrow", "Remove the second stop", "My mother can't eat seafood", "Undo", "took back your last condition"),
    ("明天两个人去东部", "去掉第二个地方", "妈妈不能吃海鲜", "撤销", "已撤回刚才的条件"),
])
def test_undo_takes_back_only_the_last_wish(store, first, drop, wish, undo, line):
    t = Talk(store, lang="ko" if "내일" in first else "en" if first.isascii() else "zh")
    t.say(first)
    t.say(drop)
    kept = t.stops
    t.say(wish)
    said = " ".join(texts(t.say(undo)))
    assert t.stops == kept and (line in said or t.sess.cond.exclude)


@pytest.mark.parametrize(("said", "never"), [
    ("어디서 무료로 짐 맡길 수 있어?", "입장료가 없는"), ("哪里可以免费寄存行李？", "免费入场"), ("아이 표는 어디서 사요?", "어린이 1,000원"), ("Where do we buy tickets for the kids?", "for a child"), ("아이가 좋아할 만한 대표 관광지는 어디야?", "꼽을 만한 데가 없"),
    ("제일 싼 메뉴 뭐야?", "들르는 곳 가운데"), ("What is the cheapest thing on the menu?", "Of your stops"), ("怎么去最便宜？", "行程中"),
])
def test_an_answer_to_another_question(store, said, never):
    assert never not in after(store, said, PARENTS)[2]


# 오전만 다니거나 오후에 다른 일이 있을 때 -------------------------------------------


@pytest.mark.parametrize("said", [
    "내일 오전만 둘이 동부", "내일 오전에만 동부 돌아볼래", "Only the morning tomorrow, east", "明天只有上午有空，去东部",
    "내일 오후에 집에 가요. 오전에 어디 갈까요?", "내일 오후에 렌터카 반납해야 해요. 그 전까지 코스 짜 줘", "Our flight home is tomorrow afternoon. Plan the morning", "明天下午坐飞机走，上午去哪里",
])
def test_a_plan_for_the_morning(store, said):
    c = after(store, said)[0].sess.cond
    assert (c.start, c.end) == (540, 780)


@pytest.mark.parametrize(("said", "start", "end"), [
    ("내일 오후 3시에 회의 있어. 그 전까지 코스 짜 줘", 540, 900), ("I have a meeting at 3 pm tomorrow. Plan the day before that", 540, 900), ("明天下午3点要开会，之前去哪里", 540, 900),
    ("내일 3시에 회의 끝나. 그 뒤 코스 짜 줘", 900, 1260), ("내일 오전 10시에 회의 끝나고 동부 코스 짜 줘", 600, 1080), ("친구가 3시에 회의 있어서 내일 혼자 동부 갈래", 540, 1080),
    ("내일 오후 비행기로 도착해요. 코스 짜 줘", 840, 1080), ("We arrive tomorrow afternoon, plan the rest of the day", 840, 1080), ("明天下午到济州，安排一下行程", 840, 1080), ("내일 오후 2시 비행기로 도착해요. 코스 짜 줘", 900, 1260),
])
def test_the_hours_left_by_other_things(store, said, start, end):
    c = after(store, said)[0].sess.cond
    assert (c.start, c.end) == (start, end)


@pytest.mark.parametrize("said", ["내일 오후에 미팅 있어", "내일 오후에는 숙소에서 쉴래", "We have a meeting tomorrow afternoon", "明天下午要开会"])
def test_when_the_afternoon_is_taken_it_asks_until_when(store, said):
    t, before, line = after(store, said, EAST)
    assert t.stops == before and re.search("몇 시까지|what time you want to finish|玩到几点", line)


def test_a_restaurant_without_its_branch_name(real):
    t, _, line = after(real, "점심은 은희네해장국에서 먹을래", EAST)
    assert "r-eunhuine-haejangguk" in t.stops and "은희네해장국 본점" in line


@pytest.mark.parametrize("said", ["5살이면 무료인가요?", "Is my 3 year old free?", "三岁的孩子要买票吗？"])
def test_child_fees_without_a_plan(store, said):
    t, _, line = after(store, said)
    assert not t.stops and re.search("곳마다 다릅니다|differ from place to place|因景点而异", line)


# 모델이 쓴 문장 -----------------------------------------------------------------


@pytest.mark.parametrize(("lang", "sentence"), [
    ("ko", "성산일출봉은 버스로도 쉽게 갈 수 있습니다."), ("en", "Seongsan Ilchulbong is easy to reach by bus."),
    ("en", "I remove Udo Island as a stop because it was not part of the original plan."), ("ko", "제가 우도를 일정에 넣었습니다."),
    ("ko", "제주뚝배기는 흑돼지를 먹기에 적합합니다."), ("en", "Jeju Ttukbaegi serves black pork for lunch."),
])
def test_what_the_model_may_not_say(real, lang, sentence):
    t, _, _ = after(real, EAST[lang])
    facts = plan_facts(real, t.sess.cond, t.sess.plan, lang)
    assert objection(real, facts, sentence, lang)


@pytest.mark.parametrize("first", [None, EAST])
@pytest.mark.parametrize("said", ["오늘 밤에 비 와?", "비 와?", "내일 비 와?", "Will it rain tonight?", "今晚下雨吗？", "会下雨吗？"])
def test_a_question_about_rain_gets_the_forecast(store, first, said):
    t, before, line = after(store, said, first)
    assert t.stops == before and re.search("예보|forecast|预报", line)


@pytest.mark.parametrize("said", ["비 와", "비 와요", "It is raining", "天在下雨"])
def test_rain_told_is_not_a_question(store, said):
    t, before, _ = after(store, said, EAST)
    assert t.sess.cond.weather == "rain" and t.stops != before


def test_arriving_on_another_day_starts_over(store):
    c = after(store, "모레 오후에 도착해요. 그날 코스 짜 줘", EAST)[0].sess.cond
    assert (c.day.day, c.start) == (24, 840)
