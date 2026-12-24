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
