"""이어지는 대화. 한마디가 일정과 조건을 뜻한 만큼만 바꾸고, 바꾼 것을 그대로 말하는지 본다."""

from copy import deepcopy

import pytest
from helpers import FakeModel, Talk, texts

from app.verify import check

EAST = {"ko": "동쪽에서 오후 6시까지 놀 거야", "en": "Plan the east until 6 pm", "zh": "东部，下午六点结束"}
CITY = "제주시에서 저녁 8시까지 놀 거야"
AQUA, SEOP, BUNKER, NOODLE, PEAK = "aqua-planet-jeju", "seopjikoji", "bunker-des-lumieres", "r-goseong-noodle", "seongsan-ilchulbong"
CAVE, UDO, SNOOPY, YUMIN = "manjanggul-lava-tube", "udo-island", "snoopy-garden", "yumin-art-nouveau-museum"


OPENED: dict[tuple[str, str], dict] = {}  # 같은 첫 말은 한 번만 계산한다


def start(store, lang: str, first: str, *said: str) -> tuple[Talk, list[str]]:
    """대화를 열고 차례대로 말한다. 마지막 말의 답을 함께 돌려준다."""
    t, out = Talk(store, FakeModel(down=True), lang), []
    if (lang, first) not in OPENED:
        t.say(first)
        OPENED[lang, first] = deepcopy({k: v for k, v in vars(t.sess).items() if k not in ("lock", "turn")})
    vars(t.sess).update(deepcopy(OPENED[lang, first]))
    for x in said:
        out = texts(t.say(x))
    if t.sess.plan:
        assert not [c for c in check(store, t.sess.cond, t.sess.plan) if not c["ok"]], said
    return t, out


# 일정이 그대로여야 하는 말 ------------------------------------------------

@pytest.mark.parametrize("lang, said, answer", [
    ("ko", "만장굴은 싫어", "만장굴은 지금 일정에 없습니다. 앞으로도 넣지 않겠습니다."),
    ("en", "I don't like Manjanggul", "I will keep it out from now on."),
    ("zh", "不要万丈窟", "之后也不会安排。"),
    ("ko", "아쿠아플라넷은 빼지 마", "앞으로 바꿀 때도 빼지 않겠습니다."),
    ("ko", "서쪽은 너무 멀어", "서부는 지금 일정에 없습니다."),
    ("ko", "점심은 국수로", "점심은 이미 12:50에 고성 고기국수집에서 먹는 일정입니다."),
    ("zh", "午饭想吃猪肉", "午餐已经安排在12:50"), ("zh", "午饭想吃黑猪肉", "没有供应黑猪肉的餐厅适合这个行程，午餐仍在古城猪肉汤面馆"),
    ("ko", "그거 빼고", "무엇을 바꿔 드릴까요?"),
    ("en", "Dinner at 7 please", "There is no dinner in the plan because the trip ends at 18:00."),
    ("ko", "되돌려 줘", "되돌릴 일정이 없습니다."),
    ("ko", "숙소 추천해 줘", "숙소는 안내하지 않습니다."),
    ("ko", "만장굴은 어때?", "만장굴은 시간 안에 들를 틈이 없어 넣지 않았습니다."),
    ("ko", "우도 배값은 얼마야?", ""),
    ("ko", "내일도 비 와?", "예보는 아직 확인할 수 없습니다."),
    ("en", "When does the last boat come back from Udo?", "the last one back from Udo Island is at 17:00"),
    ("ko", "다 해서 얼마야?", "어른 1명의 비용은 모두 74,500원입니다."),
    ("en", "What time do we finish?", "The last visit ends at 17:50."),
    ("zh", "总共多少钱？", "一共74,500韩元"),
    ("ko", "다음은 어디로 가?", "12:50에 도착하는 일정입니다."),
    ("ko", "저녁은 어디서 먹어?", "이 일정에는 저녁 식사가 없습니다."),
])
def test_the_plan_stays(store, lang, said, answer):
    t, out = start(store, lang, EAST[lang], said)
    assert t.stops == [NOODLE, AQUA, SEOP, BUNKER]
    assert answer in " ".join(out)


# 일정이 바뀌어야 하는 말 --------------------------------------------------

@pytest.mark.parametrize("lang, said, stops, answer", [
    ("ko", ["아쿠아플라넷은 별로야"], [NOODLE, PEAK, SEOP, BUNKER], "말씀하신 대로 아쿠아플라넷 제주를 뺐습니다."),
    ("ko", ["2번 말고 3번 빼 줘"], [NOODLE, AQUA, YUMIN, BUNKER], "말씀하신 대로 섭지코지를 뺐습니다."),
    ("ko", ["1번이랑 2번 빼 줘"], None, "고성 고기국수집, 아쿠아플라넷 제주를 뺐습니다."),
    ("ko", ["첫 번째는 그대로 두고 두 번째 빼 줘"], [NOODLE, PEAK, SEOP, BUNKER], "고성 고기국수집은 일정에 있습니다."),
    ("ko", ["첫 번째 빼 줘", "방금 뺀 거 다시 넣어 줘"], [NOODLE, AQUA, SEOP, BUNKER], "말씀하신 대로 고성 고기국수집을 넣었습니다."),
    ("ko", ["만장굴은 어때?", "좋아, 넣어 줘"], [NOODLE, AQUA, CAVE], "말씀하신 대로 만장굴을 넣었습니다."),
    ("en", ["What about Snoopy Garden?", "Let's go there instead"], [NOODLE, AQUA, SNOOPY], "As you asked, I added Snoopy Garden."),
    ("zh", ["万丈窟怎么样？", "好，加上"], [NOODLE, AQUA, CAVE], "按您的要求，加上了万丈窟。"),
    ("ko", ["대신 우도 넣어 줘"], [NOODLE, UDO], "출발 전에 운항 여부를 확인해야 합니다."),
    ("ko", ["우도 말고 성산일출봉"], [NOODLE, PEAK, SEOP, BUNKER], "우도는 지금 일정에 없습니다."),
    ("ko", ["너무 많아"], [NOODLE, AQUA, SEOP], "더 여유롭게 다니시도록 빛의 벙커를 뺐습니다."),
    ("en", ["It's too packed"], [NOODLE, AQUA, SEOP], "For a slower pace, I removed Bunker des Lumières."),
    ("ko", ["고마워. 근데 갑자기 비가 와"], [NOODLE, AQUA, YUMIN, BUNKER], "비가 와서 섭지코지 대신 유민 아르누보 뮤지엄을 넣었습니다."),
    ("en", ["Thanks! But it's raining now"], [NOODLE, AQUA, YUMIN, BUNKER], "The rest of the itinerary stays the same."),
    ("ko", ["감사합니다. 예산은 5만원으로 해 주세요"], [NOODLE, PEAK, SEOP, BUNKER], "예산에 맞춰 아쿠아플라넷 제주 대신 성산일출봉을 넣었습니다."),
    ("ko", ["성산 빼 줘"], None, "말씀하신 대로 성산 둘레를 뺐습니다."),
    ("ko", ["점심은 1시 반에"], [NOODLE, AQUA, SEOP], "점심은 13:30에 고성 고기국수집에서 먹습니다."),
])
def test_the_plan_changes(store, lang, said, stops, answer):
    t, out = start(store, lang, EAST[lang], *said)
    assert answer in " ".join(out)
    if stops:
        assert t.stops == stops


@pytest.mark.parametrize("lang, other, back, again, none", [
    ("ko", "다른 코스 추천해 줘", "아까 게 더 좋아", "아까 코스로 돌아가 줘", "되돌릴 일정이 없습니다."),
    ("en", "Show me another plan", "Go back to the first plan", "Cancel that", "There is nothing to undo."),
    ("zh", "换一条路线", "还是刚才那个好", "返回上一个行程", "没有可以撤销的行程。"),
])
def test_another_plan_and_back(store, lang, other, back, again, none):
    t, _ = start(store, lang, EAST[lang])
    first = t.stops
    t.say(other)
    assert not set(first) & {i for i in t.stops if not i.startswith("r-")}  # 앞 일정에 없던 관광지로만 짠다
    t.say(back)
    assert t.stops == first
    assert texts(t.say(again)) == [none] and t.stops == first


def test_a_region_is_left_out(store):
    t, out = start(store, "ko", "바다 위주로 7시까지 놀 거야", "서쪽은 빼고")
    assert out[0] == "말씀하신 대로 서부를 뺐습니다." and t.sess.cond.away == ["west"]
    assert all(store.node(i)["region"] != "west" for i in t.stops)
    t.say("서쪽도 괜찮아. 서쪽으로 바꿔 줘")
    assert t.sess.cond.away == [] and any(store.node(i)["region"] == "west" for i in t.stops)


def test_only_the_named_meal_is_swapped(store):
    t, _ = start(store, "ko", CITY)
    before = t.stops
    out = texts(t.say("저녁 다른 데로 바꿔 줘"))
    assert out[-1] == "나머지 일정은 그대로입니다." and t.stops[:-1] == before[:-1] and t.stops[-1] != before[-1]


def test_what_was_said_first_is_kept(store):
    """날씨나 출발하는 곳만 바꿔도 앞서 말한 사람 수, 못 먹는 것, 걷기 형편을 잊지 않는다."""
    first = "내일 부모님과 서귀포를 천천히 둘러보고 싶어. 어머니가 무릎이 안 좋으셔. 5시까지 바다 위주로. 해산물은 알레르기가 있어"
    for said, now in [("비 온다니까 일정 다시 짜 줘", {"weather": "rain"}), ("모레 일정으로 바꿔 줘", {"day": "2026-12-24"}), ("중문에서 출발하는 일정으로 바꿔 줘", {"start_place": "jungmun"})]:
        c = start(store, "ko", first, said)[0].sess.cond.model_dump(mode="json")
        want = {"adults": 3, "food_avoid": ["seafood"], "easy_walk": True, "pace": "relaxed", "end": 1020, "regions": ["south"]} | now
        assert {k: c[k] for k in want} == want, said


def test_a_new_day_starts_in_the_morning_with_its_own_weather(store):
    t, out = start(store, "ko", "아이 두 명과 제주 동부를 여행하고 있어. 오늘 비가 오는데 오후 5시까지 다녀올 수 있는 여행 코스를 추천해 줘.", "내일은 서쪽으로 가고 싶어")
    c = t.sess.cond
    assert (c.start, c.end, c.regions, c.weather, c.children) == (540, 1020, ["west"], "forecast", 2)
    assert out[0].startswith("날짜가 바뀌어 날씨는 그날 예보를 따랐습니다.")


@pytest.mark.parametrize("said, status, answer", [
    ("지금 3시야", ["done", "done", "todo", "todo", "todo"], "15:00에는 다음 장소인 섭지코지로 갑니다."),
    ("지금 7시야", ["done"] * 5, "19:00에는 일정을 모두 마쳤습니다."),
])
def test_only_the_clock_moves(store, said, status, answer):
    t, _ = start(store, "ko", "동쪽에서 저녁 8시까지 놀 거야")
    before = [(s["id"], s["start"], s["end"]) for s in t.sess.plan["stops"]]
    out = texts(t.say(said))
    assert out[0].startswith(answer) and [s["status"] for s in t.sess.plan["stops"]] == status
    assert [(s["id"], s["start"], s["end"]) for s in t.sess.plan["stops"]] == before


def test_running_late_moves_the_rest(store):
    """시계가 다음 방문 시각을 지나면 늦게 나선 만큼 뒤를 다시 맞추고, 지난 곳은 손대지 않는다."""
    t, _ = start(store, "ko", EAST["ko"])
    second = t.sess.plan["stops"][1]
    t.say(patch={"now": second["end"] + 40})
    plan = t.sess.plan
    assert plan["stops"][1]["id"] == second["id"] and plan["finish"]["t"] <= plan["deadline"]
    assert all(s["start"] >= second["end"] + 40 for s in plan["stops"] if s["status"] == "todo")
    assert not [c for c in check(store, t.sess.cond, plan) if not c["ok"]]


@pytest.mark.parametrize("said, code", [("오늘 9시부터 12시까지 놀 거야", "past"), ("내일 오후 5시부터 3시까지", "order")])
def test_no_plan_comes_with_its_reason(store, said, code):
    t = Talk(store)
    ev = t.say(said)
    plan = [d for n, d in ev if n == "plan"][-1]
    assert plan == {"plan": None, "code": code} and texts(ev)


def test_food_for_one_meal_only(store):
    t, _ = start(store, "ko", "동쪽에서 저녁 8시까지, 점심은 흑돼지 저녁은 해산물 먹고 싶어")
    assert t.sess.cond.food_at == {"lunch": ["pork"], "dinner": ["seafood"]}
    meals = {s["meal"]: store.restaurants[s["id"]]["tags"] for s in t.sess.plan["stops"] if s["kind"] == "meal"}
    assert "pork" in meals["lunch"] and "seafood" in meals["dinner"]


def test_a_meal_at_a_said_time(store):
    t, _ = start(store, "ko", EAST["ko"], "점심은 1시 반에 먹고 싶어")
    lunch = next(s for s in t.sess.plan["stops"] if s["kind"] == "meal")
    assert abs(lunch["start"] - 810) <= 15


def test_price_of_the_tickets_only(store):
    t, out = start(store, "ko", EAST["ko"], "입장료만 모두 얼마야?")
    total = sum(s["cost"] for s in t.sess.plan["stops"] if s["kind"] == "place")
    assert f"{total:,}원" in " ".join(out) and "식비" not in " ".join(out)
