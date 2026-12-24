"""숫자, 시각, 인원, 장소 이름을 읽는 규칙."""

from datetime import date

import pytest
from helpers import TODAY, conditions

from app import understand
from app.revise import fresh
from app.trip import make_plan


@pytest.fixture(scope="module")
def read(store):
    plan = make_plan(store, conditions(weather="rain"), {}).plan

    def _read(text: str, lang: str = "ko", going: bool = False):
        cond = conditions(weather="rain") if going else fresh(TODAY, 760)
        return understand.merge(understand.by_rules(text, store, cond, plan if going else None, lang), None, store, cond, plan if going else None)

    return _read


@pytest.mark.parametrize("text, adults, children", [
    ("아이 두 명과 제주 동부를 여행하고 있어", None, 2),
    ("친구 셋이 서쪽 바다랑 카페 위주로. 예산은 다 해서 15만 원이야", 3, None),
    ("부모님 모시고 가요", 3, None),
    ("혼자 왔어요", 1, 0),
    ("엄마랑 둘이 왔어요", 2, None),
    ("저까지 넷이서 가요", 4, None),
    ("어른 둘에 아이 하나", 2, 1),
    ("两个大人带一个5岁孩子", 2, 1),
    ("带两个5岁孩子", None, 2),
    ("한 시간 30분 더 놀래", None, None),
    ("30 분 더 있고 싶어", None, None),
])
def test_people(read, text, adults, children):
    f = read(text).fields
    assert (f.get("adults"), f.get("children")) == (adults, children)


@pytest.mark.parametrize("text, lang, field, value", [
    ("오후 5시까지 다녀올 수 있는 코스", "ko", "end", 1020),
    ("저녁 8시까지 놀 거야", "ko", "end", 1200),
    ("내일 10시부터 4시까지", "ko", "start", 600),
    ("내일 10시부터 4시까지", "ko", "end", 960),
    ("저녁 6시 40분 비행기야", "ko", "end", 1030),  # 1시간 30분 전에 공항
    ("세 시간만 돌아보자", "ko", "end", 940),
    ("finish by 5 pm", "en", "end", 1020),
    ("back by quarter to six", "en", "end", 1065),
    ("下午五点前结束", "zh", "end", 1020),
    ("晚上七点半前回来", "zh", "end", 1170),
])
def test_times(read, text, lang, field, value):
    assert read(text, lang).fields.get(field) == value


@pytest.mark.parametrize("lang, text, end", [
    ("ko", "비 오는 날 동쪽에서 5시까지 놀 코스 짜 줘", 1020), ("ko", "비가 와서 실내로 5시까지", 1020), ("ko", "오늘 비 온대. 6시까지 서쪽", 1080), ("ko", "바람이 많이 부니까 5시까지 실내에서", 1020),
    ("ko", "비가 5시까지 온대", None), ("ko", "비가 6시까지 온다니까 실내로 짜 줘", None), ("ko", "비는 3시에 그친대. 6시까지 놀 거야", 1080), ("ko", "비가 오후 3시부터 온대. 6시까지 놀래", 1080),
    ("en", "Rainy day in the east until 5 pm", 1020), ("en", "It will rain until 5 pm", None), ("en", "Rain until 3 pm, then we can go out until 7 pm", 1140), ("en", "The museum closes at 5 pm", None), ("en", "Show me sunset at 5:30", None),
    ("zh", "今天下雨，下午五点前结束", 1020), ("zh", "雨下到下午五点", None), ("zh", "下午三点有雨，玩到六点", 1080),
])
def test_whose_time_it_is(read, lang, text, end):
    """비가 그치거나 문을 닫는 시각을 여행이 끝나는 시각으로 읽지 않는다."""
    assert read(text, lang).fields.get("end") == end


@pytest.mark.parametrize("text, lang, region", [
    ("서쪽은 안 가", "ko", "west"), ("서쪽은 어제 다 봤어", "ko", "west"), ("We've already been to the west", "en", "west"),
])
def test_places_and_regions_to_stay_away_from(read, text, lang, region):
    p = read(text, lang, going=True)
    assert region in p.away and region not in p.fields.get("regions", [])


@pytest.mark.parametrize("text, lang, day", [
    ("내일 동쪽으로 가자", "ko", date(2026, 12, 23)),
    ("모레 갈 거야", "ko", date(2026, 12, 24)),
    ("토요일에 가려고요", "ko", date(2026, 12, 26)),
    ("크리스마스에 가요", "ko", date(2026, 12, 25)),
    ("1월 3일 일정 짜 줘", "ko", date(2027, 1, 3)),
    ("plan for tomorrow please", "en", date(2026, 12, 23)),
    ("后天去", "zh", date(2026, 12, 24)),
])
def test_days(read, text, lang, day):
    assert read(text, lang).fields.get("day") == day


@pytest.mark.parametrize("text, lang, won", [
    ("예산은 15만 원이야", "ko", 150000),
    ("둘이서 가는데 한 사람당 3만원", "ko", 60000),
    ("십만원 안으로", "ko", 100000),
    ("budget 80,000 won", "en", 80000),
    ("预算8万韩元", "zh", 80000),
])
def test_budget(read, text, lang, won):
    assert read(text, lang).fields.get("budget") == won


@pytest.mark.parametrize("text, lang, weather", [
    ("오늘 비가 오는데", "ko", "rain"), ("비가 그쳤어", "ko", "clear"), ("오후부터 비 온대", "ko", "rain-pm"), ("바람이 너무 세", "ko", "wind"),
    ("It's raining today", "en", "rain"), ("The rain has stopped", "en", "clear"), ("雨停了", "zh", "clear"), ("突然下雨了", "zh", "rain"),
])
def test_weather(read, text, lang, weather):
    assert read(text, lang, going=True).fields.get("weather") == weather


@pytest.mark.parametrize("text, lang, edits", [
    ("섭지코지 넣어 줘", "ko", [("add", "seopjikoji", None)]),
    ("아쿠아플라넷은 빼 줘", "ko", [("remove", "aqua-planet-jeju", None)]),
    ("수족관 말고 다른 데로 바꿔 줘", "ko", [("swap", "aqua-planet-jeju", None)]),
    ("고기국수집 말고 다른 식당으로 바꿔 줘", "ko", [("swap", "r-goseong-noodle", None)]),  # 식당 이름의 뒷부분, 그리고 '다른 식당'은 지금 식당이 아니다
    ("다른 식당으로 바꿔 줘", "ko", [("swap", "r-goseong-noodle", None)]),
    ("can we eat somewhere else?", "en", [("swap", "r-goseong-noodle", None)]),
    ("换一家餐厅", "zh", [("swap", "r-goseong-noodle", None)]),
    ("2번 빼 줘", "ko", [("remove", "bunker-des-lumieres", None)]),
    ("빛의 벙커 대신 섭지코지로 바꿔 줘", "ko", [("swap", "bunker-des-lumieres", "seopjikoji")]),
    ("Add Seopjikoji", "en", [("add", "seopjikoji", None)]),
    ("Replace Aqua Planet Jeju with somewhere else", "en", [("swap", "aqua-planet-jeju", None)]),
    ("加上涉地可支", "zh", [("add", "seopjikoji", None)]),
])
def test_edits(read, text, lang, edits):
    p = read(text, lang, going=True)
    assert p.intent == "edit" and [(e["op"], e["id"], e.get("to")) for e in p.edits] == edits


@pytest.mark.parametrize("text, lang, pid", [
    ("아쿠아플라넷 몇 시까지 들어갈 수 있어?", "ko", "aqua-planet-jeju"),
    ("Is the national museum free?", "en", "jeju-national-museum"),
    ("水族馆门票多少钱？", "zh", "aqua-planet-jeju"),
])
def test_questions_change_nothing(read, text, lang, pid):
    p = read(text, lang, going=True)
    assert p.intent == "ask" and p.about == [pid] and not p.edits


@pytest.mark.parametrize("text, lang", [("한국어로", "ko"), ("in Korean please", "ko"), ("영어로 말해 줘", "en"), ("用中文说", "zh")])
def test_language_request(read, text, lang):
    p = read(text, going=True)
    assert p.again and p.lang == lang


@pytest.mark.parametrize("text", ["안녕하세요", "고마워", "thanks!", "谢谢"])
def test_greetings(read, text):
    assert read(text, going=True).intent == "chat"


@pytest.mark.parametrize("text, lang, at", [
    ("점심은 흑돼지 저녁은 해산물 먹고 싶어", "ko", {"lunch": ["pork"], "dinner": ["seafood"]}),
    ("점심에 흑돼지 먹고 저녁에 회 먹을래", "ko", {"lunch": ["pork"], "dinner": ["seafood"]}),
    ("흑돼지는 점심에, 해산물은 저녁에", "ko", {"lunch": ["pork"], "dinner": ["seafood"]}),
    ("흑돼지는 점심에 해산물은 저녁에 먹자", "ko", {"lunch": ["pork"], "dinner": ["seafood"]}),
    ("pork for lunch and seafood for dinner", "en", {"lunch": ["pork"], "dinner": ["seafood"]}),
    ("For lunch pork, for dinner seafood", "en", {"lunch": ["pork"], "dinner": ["seafood"]}),
    ("午饭吃黑猪肉晚饭吃海鲜", "zh", {"lunch": ["pork"], "dinner": ["seafood"]}),
    ("저녁은 흑돼지", "ko", {"dinner": ["pork"]}),
    ("산책은 저녁에", "ko", None),
])
def test_which_food_for_which_meal(read, text, lang, at):
    p = read(text, lang)
    assert p.fields.get("food_at") == at
