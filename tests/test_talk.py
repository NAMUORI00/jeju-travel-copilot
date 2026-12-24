"""대화 흐름. 모델이 없을 때와, 모델이 엉뚱한 답을 할 때에도 일정과 답이 옳은지 본다."""

import pytest
from helpers import FakeModel, Talk, texts

FIRST = "아이 두 명과 제주 동부를 여행하고 있어. 오늘 비가 오는데 오후 5시까지 다녀올 수 있는 여행 코스를 추천해 줘."


def named(events, name):
    return [d for n, d in events if n == name]


def test_the_story_in_the_proposal(talk, store):
    """기획서의 예시 장면: 비 오는 동부, 아이 둘, 오후 5시까지."""
    t = talk()
    ev = t.say(FIRST)
    plan = named(ev, "plan")[-1]["plan"]
    assert [n for n, _ in ev][-1] == "done"
    assert plan["finish"]["t"] <= 1020 and any(s["meal"] == "lunch" for s in plan["stops"])
    assert all(store.places[s["id"]]["setting"] == "indoor" for s in plan["stops"] if s["kind"] == "place")
    assert all(c["ok"] for c in plan["checks"])
    assert texts(ev)[0] == "비가 와도 볼 수 있는 실내 관광지를 중심으로 동부 일정을 구성했습니다."


def test_weather_change_add_and_undo(talk):
    t = talk()
    t.say(FIRST)
    first = t.stops
    ev = t.say("비가 그쳤어")
    assert t.stops == first and "바꾸지 않았습니다" in texts(ev)[0]  # 그대로 다닐 수 있으면 바꾸지 않는다
    ev = t.say("섭지코지 넣어 줘")
    assert "seopjikoji" in t.stops and any("섭지코지를 넣었습니다" in x for x in texts(ev))
    ev = t.say("갑자기 비가 와")
    assert "seopjikoji" not in t.stops and any(x.startswith("비가 와서 섭지코지 대신") for x in texts(ev))
    t.say("되돌려 줘")
    assert "seopjikoji" in t.stops


def test_question_leaves_the_plan_alone(talk):
    t = talk()
    t.say(FIRST)
    before = t.stops
    ev = t.say("아쿠아플라넷 입장료가 얼마야?")
    assert t.stops == before and not named(ev, "plan")
    assert "45,500원" in " ".join(texts(ev))


def test_swap_keeps_the_meal(talk):
    t = talk()
    t.say(FIRST)
    meal = next(s["id"] for s in t.sess.plan["stops"] if s["kind"] == "meal")
    t.say("고기국수집 말고 다른 식당으로 바꿔 줘")
    meals = [s["id"] for s in t.sess.plan["stops"] if s["kind"] == "meal"]
    assert len(meals) == 1 and meals != [meal]


@pytest.mark.parametrize("lang, first, wet", [
    ("en", "I'm in eastern Jeju with two kids and it's raining. A course until 5 pm please", "Because of the rain, this plan for the east"),
    ("zh", "我带两个孩子在济州东部，今天下雨，下午五点前结束，推荐一下路线", "考虑到下雨"),
])
def test_answers_come_in_the_language_of_the_question(talk, lang, first, wet):
    t = talk(lang=lang)
    ev = t.say(first)
    assert texts(ev)[0].startswith(wet) and named(ev, "done")[0]["lang"] == lang


def test_a_place_that_is_not_in_the_data(talk):
    t = talk()
    ev = t.say("한라산 백록담 가고 싶어")
    assert any("자료에 없어" in x for x in texts(ev))


def test_the_clock_moves_on(talk):
    t = talk()
    t.say(FIRST)
    second = t.sess.plan["stops"][1]
    t.say(patch={"now": second["start"] + 10})
    assert [s["status"] for s in t.sess.plan["stops"]][:2] == ["done", "now"]
    assert t.sess.plan["stops"][1]["id"] == second["id"]


def test_true_model_sentence_is_used_and_false_one_is_dropped(store):
    t = Talk(store, FakeModel(reads={"intent": "plan"}, writes="아쿠아플라넷 제주는 비가 와도 볼 수 있어 아이와 가기 좋습니다. 한림공원도 함께 둘러보세요. "))
    ev = t.say(FIRST)
    by_model = [d["text"] for d in named(ev, "say") if d["by"] == "model"]
    assert by_model == ["아쿠아플라넷 제주는 비가 와도 볼 수 있어 아이와 가기 좋습니다."]
    done = [d for d in named(ev, "step") if d["name"] == "say" and d["state"] == "done"][0]
    assert [x["why"] for x in done["dropped"]] == ["place"]


def test_values_the_model_makes_up_are_not_taken(store):
    t = Talk(store, FakeModel(reads={"intent": "plan", "weather": "wind", "interests": ["sea", "kids"], "pace": "packed", "add": ["한라산"]}))
    ev = t.say(FIRST)
    cond = named(ev, "conditions")[-1]
    assert (cond["weather"], cond["interests"], cond["pace"], cond["must"]) == ("rain", ["kids"], "normal", [])


def test_model_repeating_itself_is_cut(store):
    t = Talk(store, FakeModel(reads={"intent": "plan"}, writes="아쿠아플라넷 제주는 아이와 보기 좋습니다. 아쿠아플라넷 제주는 아이와 보기 좋습니다. "))
    assert sum(d["by"] == "model" for d in named(t.say(FIRST), "say")) == 1


def test_facts_reach_the_model_without_numbers_it_must_not_repeat(store):
    m = FakeModel(reads={"intent": "plan"}, writes="아쿠아플라넷 제주는 아이와 보기 좋습니다. ")
    Talk(store, m).say(FIRST)
    assert "아쿠아플라넷 제주" in m.asked[0] and "맞는 점" in m.asked[0]


def test_wrong_button_is_refused(talk):
    t = talk()
    t.say(FIRST)
    with pytest.raises(ValueError):
        t.say(action={"op": "add", "id": "no-such-place"})


@pytest.mark.parametrize(("lang", "said", "line"), [
    ("ko", "크리스마스부터 2박 3일 제주 일정 짜 줘", "한 번에 하루 일정만 짤 수 있어 12월 25일 금요일 하루로 짰습니다."), ("en", "Plan a 3 day trip to Jeju for two of us", "I plan one day at a time"), ("zh", "我们三天两夜，两个人，安排一下行程", "一次只能安排一天的行程"),
    ("ko", "내일 둘이 동부 가려는데 차가 없어요", "렌터카와 대중교통은 안내하지 않습니다."), ("en", "I don't have a car. Plan tomorrow in the west please, back by 5", "I do not cover rental cars or public transport."), ("zh", "我们没有车，明天两个人去东部", "暂不提供租车和公共交通信息"),
    ("ko", "내일 버스로만 다닐 거예요. 동쪽 코스 짜줘", "렌터카와 대중교통은 안내하지 않습니다."),
    ("ko", "내일 2살 아이랑 테디베어뮤지엄 가고 싶어", "테디베어뮤지엄 제주"), ("en", "Two adults and a 2-year-old, Teddy Bear Museum tomorrow", "At age 2, children enter"), ("zh", "明天两大一小，孩子2岁，想去泰迪熊博物馆", "2岁的孩子可以免费进入"),
    ("ko", "내일 둘이 동부에서 일출 보고 싶어", "이날 해는 07:3"), ("en", "Tomorrow in the west for the two of us until 5pm, we want to see the sunset", "The sun sets at about 17:3"), ("zh", "明天两个人在西部，想看日落", "当天日落约在17:3"),
])
def test_what_the_visitor_should_know_first(real, lang, said, line):
    """하루보다 긴 여행, 차 없는 여행, 무료로 들어가는 나이, 해가 뜨고 지는 시각은 일정과 함께 알린다."""
    out = texts(Talk(real, FakeModel(down=True), lang).say(said))
    assert out[0].startswith(line)


@pytest.mark.parametrize(("lang", "said"), [("ko", "내일 둘이 동부, 차 막힘 없는 길로 짜 줘"), ("ko", "내일 둘이 동부, 주차장이 있는 데로 짜 줘"), ("en", "Plan the east tomorrow for the two of us, no car sickness please"), ("ko", "내일 9살 아이랑 테디베어뮤지엄 가고 싶어")])
def test_nothing_to_warn_about(real, lang, said):
    out = " ".join(texts(Talk(real, FakeModel(down=True), lang).say(said)))
    assert not any(x in out for x in ("대중교통", "public transport", "무료로 들어갈 수"))


@pytest.mark.parametrize(("lang", "said", "line"), [
    ("ko", "내일 새벽 2시부터 4시까지 일정 짜줘", "02:00부터 04:00까지는 이른 시간이라"), ("en", "Plan tomorrow from 2am to 4am", "Nothing I can plan is open between 02:00 and 04:00."), ("zh", "明天凌晨3点到5点有什么好玩的？", "03:00到05:00时间太早"),
])
def test_nothing_is_open_at_night(real, lang, said, line):
    t = Talk(real, FakeModel(down=True), lang)
    assert texts(t.say(said))[0].startswith(line) and t.sess.plan is None
    t.say({"ko": "내일 11시에 공항 도착해요. 코스 짜 줘", "en": "Plan tomorrow from 11am", "zh": "明天上午11点出发，安排一下行程"}[lang])
    assert t.sess.plan and t.sess.cond.end == 1080  # 앞의 새벽 시각이 남아 있지 않다


@pytest.mark.parametrize(("lang", "said", "line"), [
    ("ko", "내일 혼자 서귀포, 점심은 흑돼지", "2인분부터 주문을 받아"), ("en", "Just me tomorrow in Seogwipo, black pork for lunch", "take orders for 2 or more people"), ("zh", "明天一个人去西归浦，午餐想吃黑猪肉", "2人份起点"),
])
def test_why_one_person_gets_no_black_pork(real, lang, said, line):
    assert line in " ".join(texts(Talk(real, FakeModel(down=True), lang).say(said)))


@pytest.mark.parametrize(("lang", "said", "line"), [
    ("ko", "부산 여행 코스 짜줘", "제주의 관광지와 음식점, 하루 일정만 안내합니다."), ("en", "Plan a trip to Tokyo", "I only cover sights, restaurants and one-day itineraries in Jeju."), ("zh", "帮我写一首诗", "我只介绍济州的景点、餐厅和一日行程。"),
    ("ko", "너 뭐 할 수 있어?", "제주 하루 일정을 짜 드리는 AI 여행 비서입니다."), ("en", "who are you?", "I am an AI travel assistant that plans one-day itineraries in Jeju."), ("zh", "你是谁？", "我是为您安排济州一日行程的AI旅行助手。"),
])
def test_what_this_service_is(real, lang, said, line):
    """모델에게 맡기지 않고 정해 둔 말로 답한다. 일정이 있어도 같다."""
    t = Talk(real, FakeModel(writes="I can book flights."), lang)
    assert texts(t.say(said))[0] == line and t.sess.plan is None
    t.say({"ko": "내일 동부 코스 짜 줘", "en": "Plan the east tomorrow", "zh": "安排明天东部的行程"}[lang])
    had = t.stops
    assert had and texts(t.say(said))[0] == line and t.stops == had


def test_finishing_early_on_a_short_day_names_no_time(real):
    for lang, first, said in (("ko", "내일 10시부터 11시 반까지 제주시", "일찍 들어가고 싶어"), ("en", "Jeju City tomorrow from 10am to 11:30am", "finish early please"), ("zh", "明天10点到11点半在济州市", "早点结束吧")):
        t = Talk(real, FakeModel(down=True), lang)
        t.say(first)
        out = texts(t.say(said))
        assert t.sess.plan and not any(x in out[0] for x in ("까지'처럼", "such as", "例如"))
