"""평가 문장 368개를 규칙만으로 읽은 결과가 뒷걸음치지 않는지 본다. 모델은 쓰지 않는다."""

import json
import sys

import pytest

from app import answers, understand
from app.config import ROOT
from app.models import Conditions

sys.path.insert(0, str(ROOT / "eval"))
import reading  # noqa: E402

ITEMS = json.loads((ROOT / "eval" / "utterances.json").read_text(encoding="utf-8"))


def read(store, it):
    cond, plan = reading.example(store) if it["context"] == "plan" else (Conditions(today=reading.TODAY, day=reading.TODAY, now=reading.NOW), None)
    end = cond.end if plan else None
    p = understand.by_rules(it["text"], store, cond, plan, it["lang"])
    p = understand.merge(p, None, store, cond, plan)
    return p, reading.ours(p, end), reading.gold(store, it["expect"], end), reading.gold(store, it["allow"], end)


@pytest.mark.parametrize("lang", ["ko", "en", "zh"])
def test_reading_does_not_slip(real, lang):
    hit = want = right = said = meant = n = 0
    for it in (x for x in ITEMS if x["lang"] == lang):
        p, got, gold, allow = read(real, it)
        n += 1
        meant += p.intent == it["intent"]
        hit, want = hit + len(got & gold), want + len(gold)
        right, said = right + len(got & (gold | allow)), said + len(got)
    assert meant == n
    assert hit / want >= 0.985 and right / said >= 0.985, (hit, want, right, said)


def first_words(store, lang, text, plan=False):
    """평가 문장이 아닌 말 하나를 규칙으로 읽는다. plan이면 이미 일정이 있다."""
    return read(store, {"text": text, "lang": lang, "context": "plan" if plan else None, "expect": {}, "allow": {}})[0]


@pytest.mark.parametrize(("lang", "text", "end"), [
    ("ko", "내일 새벽 2시부터 4시까지 일정 짜줘", 240), ("en", "Plan tomorrow from 2am to 4am", 240), ("zh", "明天凌晨3点到5点有什么好玩的？", 300),
    ("ko", "내일 새벽 5시부터 7시까지", 420), ("ko", "내일 9시부터 4시까지", 960), ("en", "tomorrow from 9 to 5", 1020),
])
def test_the_end_of_a_night_trip_is_not_the_afternoon(real, lang, text, end):
    """새벽에 나선다고 했으면 뒤의 시각도 새벽이다. 아침에 나서는 날의 4시는 그대로 오후다."""
    assert first_words(real, lang, text).fields["end"] == end


@pytest.mark.parametrize(("lang", "text", "adults"), [
    ("ko", "2명으로 바꿔 줘. 점심은 흑돼지", 2), ("en", "change it to 3 people", 3), ("zh", "改成两个人，午餐吃黑猪肉", 2), ("ko", "아이 2명으로 바꿔 줘", None), ("en", "change it to 2 hours", None), ("en", "Plan tomorrow for two in the west", 2), ("en", "Get us back for two in the afternoon", None),
    ("ko", "엄마 무릎이 안 좋으신데 내일 서귀포 둘러보고 싶어요", 2), ("en", "My mom's knees are bad. I want to see Seogwipo tomorrow", 2), ("zh", "妈妈膝盖不好，明天想去西归浦", 2),
    ("ko", "엄마 무릎에 좋은 선물 사러 갈래. 내일 서귀포", None), ("zh", "想给妈妈买膝盖保护的礼物，明天去西归浦", None),
    ("zh", "明天两个人去东部", 2), ("zh", "上次两个人去过东部，明天再去", None),
])
def test_a_parent_named_in_the_request_comes_along(real, lang, text, adults):
    assert first_words(real, lang, text).fields.get("adults") == adults


@pytest.mark.parametrize(("lang", "text", "told"), [
    ("ko", "크리스마스부터 2박 3일 제주 일정 짜 줘", True), ("ko", "이틀 동안 여행할 코스 짜 줘", True), ("en", "Plan a 3 day trip to Jeju for two of us", True), ("zh", "我们三天两夜，安排一下行程", True),
    ("en", "Two days, day one in the north and day two in the south", True), ("ko", "1박 2일인데 첫날은 동부, 둘째 날은 서부로 짜 줘", True), ("ko", "사흘 뒤에 갈 코스 짜 줘", False), ("ko", "2박 3일인데 첫날 코스만 짜 줘", False), ("ko", "2박 3일 중 마지막 날 코스 짜 줘", False), ("zh", "三天两夜，第一天东部，第二天西部", True), ("ko", "3일에 갈 코스 짜 줘", False), ("en", "Plan a trip in 3 days", False), ("en", "We have 3 days, plan the first day", False), ("zh", "三天后去，安排一下行程", False), ("zh", "三天两夜，先安排第一天", False),
])
def test_a_trip_of_several_days(real, lang, text, told):
    assert ("days" in first_words(real, lang, text).notes) == told


@pytest.mark.parametrize(("lang", "text", "intent"), [
    ("ko", "부산 여행 코스 짜줘", "chat"), ("en", "Plan a trip to Tokyo", "chat"), ("zh", "帮我安排首尔一日游", "chat"), ("ko", "주식 추천해줘", "chat"), ("en", "Recommend me a movie", "chat"), ("en", "Tell me a joke", "chat"), ("zh", "帮我写一首诗", "chat"),
    ("ko", "너 뭐 할 수 있어?", "chat"), ("en", "What can you do?", "chat"), ("zh", "你能做什么？", "chat"),
    ("ko", "서울에서 여행 왔어요. 내일 하루 코스 짜 줘", "plan"), ("en", "We live in Seoul, plan tomorrow for us", "plan"), ("zh", "我们从首尔来，明天安排一下行程", "plan"), ("ko", "부산에서 왔어요. 내일 동부 코스 짜 줘", "plan"),
    ("ko", "비 오면 뭐 할 수 있어?", "plan"), ("en", "What can we do in Seogwipo?", "plan"),
])
def test_only_jeju(real, lang, text, intent):
    assert first_words(real, lang, text).intent == intent


@pytest.mark.parametrize(("lang", "text", "begin"), [
    ("ko", "오늘 밤에 둘이 갈 만한 데 있어?", 1050), ("ko", "오늘 저녁에 갈 만한 데 추천해 줘", 1050), ("en", "What can two of us do tonight?", 1050), ("zh", "今晚两个人去哪里玩？", 1050),
    ("ko", "오늘 저녁은 흑돼지 먹고 싶어. 코스 짜 줘", None), ("ko", "오늘 저녁 7시까지 코스 짜 줘", None), ("en", "Our flight tonight is at 9pm, plan the day", None), ("zh", "今晚的飞机，安排一下白天的行程", None),
])
def test_tonight_starts_in_the_evening(real, lang, text, begin):
    p = first_words(real, lang, text)
    assert p.fields.get("start") == begin
    assert begin is None or p.intent == "plan"


@pytest.mark.parametrize(("lang", "text"), [("ko", "점심 좀 일찍 먹을 수 있을까? 11시 반쯤"), ("en", "Can we have lunch earlier, at 11:30?"), ("zh", "午餐能提前到11点半吗？")])
def test_a_time_after_moving_a_meal_is_for_the_meal(real, lang, text):
    p = first_words(real, lang, text, plan=True)
    assert p.intent == "edit" and p.fields["meal_at"] == {"lunch": 690}


@pytest.mark.parametrize(("lang", "text"), [("ko", "점심 일찍 먹고 3시까지 놀래"), ("en", "Early lunch and then finish by 3pm"), ("zh", "午餐早点吃，然后玩到3点")])
def test_the_next_time_is_not_for_the_meal(real, lang, text):
    p = first_words(real, lang, text, plan=True)
    assert p.fields.get("end") == 900 and "meal_at" not in p.fields


@pytest.mark.parametrize(("text", "place", "begin"), [("내일 공항에 11시 도착이야", "airport", 720), ("내일 공항에 오전 10시 30분에 도착해", "airport", 690), ("내일 11시에 공항 도착해요", "airport", 720), ("내일 공항에 11시까지 도착해야 해", None, None)])
def test_landing_at_the_airport(real, text, place, begin):
    p = first_words(real, "ko", text)
    assert (p.fields.get("start_place"), p.fields.get("start")) == (place, begin)


@pytest.mark.parametrize(("lang", "text", "day"), [
    ("ko", "첫날 코스 짜줘. 공항에 11시 도착이야", 23), ("en", "Plan our day, we land at 11am", 23), ("zh", "上午11点落地，安排一下行程", 23), ("ko", "아까 11시에 공항 도착했어. 코스 짜 줘", None),
])
def test_a_landing_time_already_past_means_tomorrow(real, lang, text, day):
    p = first_words(real, lang, text)
    assert (p.fields["day"].day if "day" in p.fields else None) == day and ("tomorrow" in p.notes) == bool(day)


@pytest.mark.parametrize(("lang", "text", "note"), [
    ("ko", "내일 동부에서 일출 보고 싶어", "sunrise"), ("en", "Tomorrow in the east, we want to watch the sunrise", "sunrise"), ("zh", "明天在东部看日出", "sunrise"),
    ("ko", "내일 서부에서 노을 보고 싶어", "sunset"), ("en", "Tomorrow in the west, we want to see the sunset", "sunset"), ("zh", "明天在西部，想看日落", "sunset"),
    ("ko", "성산일출봉 보고 싶어", None), ("ko", "해 지기 전에 끝내고 싶어", None), ("en", "We must be back before sunset", None), ("zh", "日落之前要回酒店", None),
])
def test_wishes_for_the_sun(real, lang, text, note):
    assert [x for x in first_words(real, lang, text).notes if x in ("sunrise", "sunset")] == ([note] if note else [])


@pytest.mark.parametrize(("lang", "text", "tag"), [("ko", "내일 전망 좋은 데 가고 싶어", "nature"), ("en", "somewhere with a nice view tomorrow", "nature"), ("ko", "사진 잘 나오는 데 가고 싶어", "photo")])
def test_views_are_a_taste(real, lang, text, tag):
    assert tag in first_words(real, lang, text).fields["interests"]


@pytest.mark.parametrize(("lang", "text", "wind"), [
    ("ko", "오늘 바람 많이 불어?", None), ("en", "Is it windy today?", None), ("zh", "今天风大吗？去哪里好？", None), ("ko", "바람이 너무 많이 불어", "wind"), ("en", "It's too windy", "wind"), ("zh", "风太大了", "wind"),
])
def test_asking_about_the_wind_is_not_saying_it_blows(real, lang, text, wind):
    p = first_words(real, lang, text)
    assert p.fields.get("weather") == wind and (wind or p.intent == "ask")


@pytest.mark.parametrize(("lang", "text"), [("ko", "내일 둘이 야경 보러 다니고 싶어"), ("en", "Tomorrow for two in Seogwipo with night views"), ("zh", "明天一个人，想看夜景")])
def test_night_views_are_not_a_photo_trip(real, lang, text):
    p = first_words(real, lang, text)
    assert "night" in p.notes and "photo" not in p.fields.get("interests", [])


@pytest.mark.parametrize(("lang", "text", "adults", "children"), [
    ("ko", "내일 동쪽 둘이", 2, None), ("ko", "내일 서쪽으로 갈래요, 셋이", 3, None), ("ko", "내일 둘이 싸웠어", None, None), ("zh", "住在首尔的朋友和我，明天去西边", 2, None), ("en", "Plan 2 people for tomorrow, 2 to 6 pm", 2, None),
    ("ko", "엄마 허리 아픈데 내일 혼자 동부 갈 거야. 짜 줘", 1, None), ("ko", "엄마 무릎 수술비 벌려고 출장 왔어. 내일 혼자 동부 짜 줘", 1, None), ("ko", "내일 혼자 동부 가는데 엄마 다리 마사지기 사고 싶어", 1, None), ("ko", "엄마 무릎 아픈데 내일 동부 짜 줘", 2, None),
    ("zh", "朋友推荐说两个人去东部最好，明天我一个人去", 1, None), ("en", "We stay for two around Seongsan tomorrow, plan for me alone", 1, None),
    ("en", "Tomorrow with my 10-month-old and wife, west", 2, 1), ("en", "tomorrow with our 10 month old baby, Aqua Planet Jeju", None, 1), ("ko", "내일 10개월 아기랑 아쿠아플라넷 제주", None, 1), ("zh", "明天带7个月大的宝宝去东部", None, 1),
])
def test_who_goes_and_who_is_only_mentioned(real, lang, text, adults, children):
    """혼자 간다고 했으면 1명이다. 몇 달 된 아기의 개월 수를 아이 수로 읽지 않는다."""
    f = first_words(real, lang, text).fields
    assert f.get("adults", 1) == (adults or 1) or adults is None and children
    assert f.get("children") == children or children is None and not f.get("children")


@pytest.mark.parametrize(("lang", "text", "start", "end"), [
    ("en", "Plan 2 people for tomorrow, 2 to 6 pm", 840, 1080), ("en", "We have 4 hours tomorrow afternoon near Seogwipo, 3 adults", 780, 1020), ("en", "Tomorrow afternoon only, two adults in the north", 780, None), ("ko", "내일 오후에만 둘이 제주시에서 놀래", 780, None), ("zh", "明天只有下午有空，两个人去西边", 780, None),
    ("ko", "내일 새벽 5시에 출발해서 6시까지 둘이 동부", 300, 1080), ("ko", "내일 새벽 4시에 출발해서 5시까지 둘이 동부", 240, 1020), ("en", "Leave at 5am tomorrow and be back by 6, two of us in the east", 300, 1080), ("en", "We start at 4am tomorrow and finish at 5, two of us in the east", 240, 1020), ("zh", "明天早上5点出发，6点回来，两个人去东部", 300, 1080),
    ("ko", "오늘 저녁에 둘이 갈 만한 데 짜 줘", 1050, None),
])
def test_hours_of_the_day(real, lang, text, start, end):
    """오후만 비었으면 오후부터, 새벽에 나서도 돌아오는 시각은 저녁으로 읽는다."""
    f = first_words(real, lang, text).fields
    assert f["start"] == start and (end is None or f["end"] == end)


@pytest.mark.parametrize(("lang", "text"), [
    ("ko", "오늘 저녁에 친구 만나기로 했어. 그 전에 동부 코스 짜 줘"), ("ko", "오늘 저녁에는 약속이 있어서 그 전에 동부 둘러보고 싶어"), ("ko", "오늘 저녁 전까지 둘이 동부 코스 짜 줘"), ("en", "We have dinner plans tonight, plan something in the east before that"),
    ("en", "We're flying home tonight. Plan the afternoon in the east"), ("en", "Tonight we stay in Seogwipo, plan this afternoon in the south"), ("zh", "今晚有约，下午去东部玩，安排一下"),
])
def test_an_evening_that_is_taken_is_not_the_trip(real, lang, text):
    p = first_words(real, lang, text)
    assert p.intent == "plan" and p.fields.get("start", 0) < 1050


@pytest.mark.parametrize(("lang", "text"), [
    ("ko", "부산 여행은 취소했고 내일 둘이 하루 코스 짜 줘"), ("ko", "경주 여행만 해 봤는데 이번엔 내일 섬 여행 코스 짜 줘"), ("ko", "광주 구경은 했고 내일 코스 짜 줘"), ("en", "We cancelled our Busan trip. Plan tomorrow for two"),
    ("en", "Seoul food is too spicy for us. Plan tomorrow, two adults"), ("en", "We want a place to eat before going to Busan tomorrow"), ("zh", "东京旅游取消了，明天两个人安排一天"),
])
def test_another_city_in_passing(real, lang, text):
    assert first_words(real, lang, text).intent == "plan"


@pytest.mark.parametrize(("lang", "text"), [
    ("ko", "부산 여행 코스 짜 줘"), ("ko", "부산 맛집 알려 줘. 내일 둘이 갈 거야"), ("ko", "내일 둘이 부산 여행 짜 줘"), ("en", "Plan a trip to Busan for tomorrow, two adults"), ("en", "What's the weather in Seoul?"), ("zh", "帮我安排首尔一日游"),
])
def test_a_trip_to_another_city_is_declined(real, lang, text):
    assert first_words(real, lang, text).intent == "chat"


@pytest.mark.parametrize(("lang", "text", "days"), [
    ("ko", "제주에 일주일 있어요. 일정 짜 주세요", True), ("en", "A week in Jeju for two of us, plan it", True), ("zh", "在济州玩一周，帮我安排行程", True), ("en", "I'll be in Jeju for a week. What should I do on Friday?", False),
    ("ko", "1월 2일 여행 일정 짜 줘", False), ("ko", "1월 2일 여행인데 둘이 동부 짜 줘", False), ("ko", "이틀 동안 비가 왔는데 내일은 어디 갈까? 둘이 동부", False), ("ko", "3일간 비가 온대요. 내일 둘이 동부 코스 짜 줘", False), ("ko", "내일 일박 하고 갈 거라 6시까지만 둘이 동부", False),
    ("en", "We've been here two days already, plan tomorrow in the east", False), ("en", "We stayed two nights in Seogwipo. Plan tomorrow in the east, two people", False), ("zh", "我们已经玩了两天，明天两个人去东部", False),
])
def test_how_many_days(real, lang, text, days):
    assert ("days" in first_words(real, lang, text).notes) == days


def test_a_date_before_the_weather(real):
    assert first_words(real, "zh", "12月25天气好的话去东部，两个人").fields["day"].isoformat() == "2026-12-25"


@pytest.mark.parametrize(("lang", "text"), [
    ("ko", "일몰 전에 끝나게 내일 둘이 서부 짜 줘"), ("ko", "노을 전까지 돌아와야 해. 내일 둘이 서부 짜 줘"), ("en", "We need to be back before sunset. Plan the west tomorrow for two"), ("en", "We don't care for sunset. Plan the west tomorrow for two"), ("zh", "不看日落，明天两个人去西部"),
])
def test_no_wish_for_the_sunset(real, lang, text):
    p = first_words(real, lang, text)
    assert "sunset" not in p.notes and "photo" not in p.fields.get("interests", [])


def test_watching_the_sunset_before_dinner(real):
    assert "sunset" in first_words(real, "ko", "내일 노을 보다가 저녁 먹는 코스 좋겠다").notes


@pytest.mark.parametrize(("lang", "text", "warned"), [
    ("ko", "버스 정류장 가까운 곳 위주로 내일 하루 짜 줘", True), ("en", "Plan tomorrow with places near a bus stop", True), ("zh", "明天安排公交站附近的地方", True),
    ("en", "We have a car, no car trouble. Plan tomorrow east for two", False), ("en", "We can't drive more than an hour a day. Plan tomorrow in the east for two", False), ("en", "I can't drive at night, so back by 5pm. Tomorrow in the east for two", False), ("zh", "我们不开车去市场，明天两个人去东部，自驾", False), ("ko", "버스로 다니는 단체 관광객이 많은 곳은 빼고 내일 동부 짜 줘", False),
])
def test_travelling_without_a_car(lang, text, warned):
    assert bool(answers.beyond(text, lang, False)) == warned


@pytest.mark.parametrize(("lang", "text", "intent"), [
    ("en", "What can you do if it rains?", "ask"), ("en", "what can this app do about bad weather?", "ask"), ("zh", "下雨的话你可以做什么？", "ask"), ("en", "what can you do?", "chat"), ("en", "what can you help with?", "chat"), ("zh", "你能做什么？", "chat"),
    ("ko", "제일 비싼 데가 어디야?", "ask"), ("ko", "밥값이 비싼 편이야?", "ask"), ("ko", "숙소가 너무 멀어", None), ("zh", "酒店太远了", None),
])
def test_what_is_only_a_question(real, lang, text, intent):
    p = first_words(real, lang, text, plan=True)
    assert not p.edits and "thrifty" not in p.fields and (intent is None or p.intent == intent)
