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


WEST9 = {"ko": "내일 둘이 서부 저녁 9시까지 둘러보고 싶어", "en": "Two of us in the west tomorrow until 9pm", "zh": "明天两个人去西部玩到晚上9点"}
EAST9 = {"ko": "내일 둘이 동부 9시부터 6시까지", "en": "Two of us in the east tomorrow 9am to 6pm", "zh": "明天两个人去东部，9点到18点"}


def lasts(t: Talk) -> dict[str, int]:
    return {s["id"]: s["end"] - s["start"] for s in t.sess.plan["stops"]}


@pytest.mark.parametrize(("lang", "said", "which", "more"), [
    ("ko", "한림공원에서 한 시간 더 있고 싶어", "hallim-park", 60), ("en", "I want one more hour at Hallim Park", "hallim-park", 60), ("zh", "在翰林公园多待一个小时", "hallim-park", 60),
    ("ko", "마지막 장소에서 한 시간 더 있고 싶어", -1, 60), ("en", "stay an extra hour at the last place", -1, 60), ("en", "give us an extra hour at the last place", -1, 60), ("zh", "最后一个地方多待一个小时", -1, 60), ("zh", "最后一站多待一个小时", -1, 60),
    ("ko", "첫 번째 장소에서 30분 더 있고 싶어", 0, 30), ("ko", "협재에서 한 시간 더 있고 싶어", "hyeopjae-beach", 60),
])
def test_longer_at_one_place(real, lang, said, which, more):
    """한 곳에서 더 있겠다는 말은 그곳만 늘린다. 하루를 늘리는 말이 아니다."""
    t, _ = start(real, lang, WEST9[lang])
    before, spot = lasts(t), t.stops[which] if isinstance(which, int) else which
    t.say(said)
    assert t.sess.cond.end == 1260 and lasts(t)[spot] == before[spot] + more


@pytest.mark.parametrize(("lang", "said"), [("ko", "한 시간 더 있고 싶어"), ("en", "we have one more hour"), ("zh", "可以多玩一个小时")])
def test_longer_without_a_place_is_a_longer_day(real, lang, said):
    t, _ = start(real, lang, WEST9[lang], said)
    assert t.sess.cond.end == 1320 and not t.sess.cond.stay


@pytest.mark.parametrize(("lang", "said"), [("ko", "전복죽 말고 다른 거 먹고 싶어"), ("en", "I'd like something other than abalone porridge"), ("zh", "不想吃鲍鱼粥，换别的")])
def test_not_this_dish(real, lang, said):
    """일정에 있는 음식점의 메뉴를 대고 다른 것을 먹겠다고 하면 그 음식점을 바꾼다."""
    t, _ = start(real, lang, EAST9[lang])
    had = next(s["id"] for s in t.sess.plan["stops"] if s["meal"] == "lunch")
    assert real.restaurants[had]["menu"]["ko"] == "전복죽"
    t.say(said)
    assert had not in t.stops and any(s["meal"] == "lunch" for s in t.sess.plan["stops"])


@pytest.mark.parametrize(("lang", "said"), [("ko", "해장국 말고 다른 거 먹고 싶어"), ("zh", "不想吃解酒汤，换别的"), ("en", "something other than spicy beef soup please")])
def test_not_this_soup(real, lang, said):
    t = Talk(real, FakeModel(down=True), "zh")
    t.say("三天两夜济州岛自由行，两个大人一个五岁孩子")
    assert "r-eunhuine-haejangguk" in t.stops
    t.lang = lang
    t.say(said)
    assert "r-eunhuine-haejangguk" not in t.stops and any(s["meal"] == "lunch" for s in t.sess.plan["stops"])


@pytest.mark.parametrize(("lang", "said"), [("ko", "국수 말고 다른 거 먹고 싶어"), ("en", "something other than noodles please"), ("zh", "不想吃面条，换别的")])
def test_a_kind_of_food_is_still_avoided(real, lang, said):
    t, _ = start(real, lang, EAST9[lang], said)
    assert t.sess.cond.food_avoid == ["noodle"] and not t.sess.cond.food


@pytest.mark.parametrize(("lang", "said"), [("ko", "한라산 정상 넣어 줘"), ("en", "add Hallasan"), ("zh", "加上汉拿山")])
def test_an_unknown_name_is_not_a_taste(real, lang, said):
    """모델이 '한라산 정상'을 등산 취향으로 읽어도 일정은 그대로다."""
    t = Talk(real, FakeModel(reads={"wishes": [{"words": {"ko": "한라산 정상", "en": "Hallasan", "zh": "汉拿山"}[lang], "tag": "hiking"}]}), lang)
    t.say(WEST9[lang])
    had = t.sess.plan["stops"]
    t.say(said)
    assert [(s["id"], s["start"]) for s in t.sess.plan["stops"]] == [(s["id"], s["start"]) for s in had] and "hiking" not in t.sess.cond.interests


@pytest.mark.parametrize(("lang", "said"), [("ko", "한라산 정상 넣어 줘"), ("en", "add Hallasan"), ("zh", "加上汉拿山")])
def test_nothing_to_undo_after_a_refusal(real, lang, said):
    t, _ = start(real, lang, EAST9[lang])
    had = t.stops
    t.say(said)
    assert t.stops == had
    t.say({"ko": "취소해 줘", "en": "undo that", "zh": "撤销"}[lang])
    t.say({"ko": "섭지코지 넣어 줘", "en": "add Seopjikoji", "zh": "加上涉地可支"}[lang])
    with_it = t.stops
    t.say(said)
    assert t.stops == with_it  # 자료에 없는 곳을 부탁했을 뿐이니 다른 곳을 건드리지 않는다
    t.say({"ko": "취소해 줘", "en": "undo that", "zh": "撤销"}[lang])
    out = texts(t.say({"ko": "취소해 줘", "en": "undo that", "zh": "撤销"}[lang]))
    assert t.stops == had and out == [{"ko": "되돌릴 일정이 없습니다.", "en": "There is nothing to undo.", "zh": "没有可以撤销的行程。"}[lang]] and t.stops == had


@pytest.mark.parametrize(("lang", "said", "word"), [("ko", "더 저렴하게 해 줘", "비용은"), ("en", "Make it cheaper", "The cost goes down from"), ("zh", "便宜一点", "费用从")])
def test_cheaper_is_cheaper(real, lang, said, word):
    t, _ = start(real, lang, EAST9[lang])
    was = t.sess.plan["totals"]["cost"]
    out = texts(t.say(said))
    now = t.sess.plan["totals"]["cost"]
    assert now < was and any(x.startswith(word) and f"{now:,}" in x for x in out)
    out = texts(t.say(said))  # 거듭 말하면 더 줄이거나, 더 줄일 수 없다고 한다
    assert t.sess.plan["totals"]["cost"] < now or {"ko": "찾지 못했습니다", "en": "could not find", "zh": "没有找到"}[lang] in out[0]


@pytest.mark.parametrize(("lang", "line"), [("ko", "더 저렴한 일정을 찾지 못했습니다."), ("en", "I could not find a cheaper itinerary."), ("zh", "没有找到更便宜的行程")])
def test_no_cheaper_plan_keeps_the_plan(real, monkeypatch, lang, line):
    t, _ = start(real, lang, EAST9[lang])
    had, plan = len(t.sess.history), t.stops
    monkeypatch.setattr(t.agent, "_cheaper", lambda *a: None)
    out = texts(t.say({"ko": "더 저렴하게 해 줘", "en": "Make it cheaper", "zh": "便宜一点"}[lang]))
    assert out[0].startswith(line) and len(out) == 1 and t.stops == plan and len(t.sess.history) == had


@pytest.mark.parametrize(("lang", "first", "said"), [
    ("ko", "내일 둘이 서귀포를 저녁 8시까지 점심과 저녁도 먹으면서 둘러보고 싶어", "천천히 다니자"), ("en", "Two of us in the south tomorrow until 8pm with lunch and dinner", "Let's slow down, we are tired"), ("zh", "明天两个人去西归浦玩到晚上8点，含午餐晚餐", "慢一点"),
])
def test_a_slower_day_has_no_new_sight(real, lang, first, said):
    t, _ = start(real, lang, first)
    had = {s["id"] for s in t.sess.plan["stops"] if s["kind"] == "place"}
    t.say(said)
    assert {s["id"] for s in t.sess.plan["stops"] if s["kind"] == "place"} <= had and t.sess.cond.pace == "relaxed"
    assert not t.sess.cond.exclude  # 다음에 넣어 달라면 넣을 수 있어야 한다


def test_the_reason_fits_the_change(real):
    """시간이 늘었다고 했는데 머무는 시간을 줄였다거나 시각만 바뀌었다는 문장에 까닭을 붙이지 않는다."""
    for lang, said in (("ko", "한 시간 더 놀 수 있어"), ("en", "we have one more hour"), ("zh", "可以多玩一个小时")):
        out = start(real, lang, WEST9[lang], said)[1]
        why = [x for x in out if x.startswith(("시간이 늘어나서", "With the extra time", "时间更充裕"))]
        assert not any(w in x for x in why for w in ("뺐", "줄였", "시각만", "removed", "less", "Only", "only", "去掉", "少停留", "只调整"))


@pytest.mark.parametrize(("lang", "first", "said", "region"), [
    ("ko", "내일 부모님이랑 서부 저녁 7시까지 예산 20만원", "동부로 바꿔서 처음부터 다시 짜 줘", "east"), ("en", "Tomorrow with my parents in the west until 7pm, budget 200,000 won", "Start over but in the east", "east"), ("zh", "明天和父母去西部玩到晚上7点，预算20万韩元", "改成东部，重新开始", "east"),
])
def test_starting_over_keeps_what_was_said(real, lang, first, said, region):
    """한 가지만 바꿔 처음부터 다시 짜 달라고 하면 날짜와 인원과 다른 조건은 그대로다."""
    t, _ = start(real, lang, first)
    a = t.sess.cond
    t.say(said)
    b = t.sess.cond
    assert b.regions == [region] and (b.day, b.adults, b.children, b.end, b.budget) == (a.day, a.adults, a.children, a.end, a.budget) and b.adults == 3
    assert all(real.region_of(i) == region for i in t.stops)


def test_starting_over_drops_named_places(real):
    t, _ = start(real, "ko", WEST9["ko"], "한림공원 빼 줘", "처음부터 다시 짜 줘")
    assert not t.sess.cond.exclude and t.sess.cond.adults == 2 and t.sess.cond.day.day == 23
    t.say("모레 혼자 갈 거야. 처음부터 다시 짜 줘")
    assert t.sess.cond.day.day == 24 and t.sess.cond.adults == 1


@pytest.mark.parametrize(("lang", "said"), [("ko", "너무 멀어"), ("ko", "더 가까운 데로 바꿔 줘"), ("en", "that's too far"), ("zh", "太远了")])
def test_too_far_swaps_the_longest_leg(real, lang, said):
    t, _ = start(real, lang, WEST9[lang])
    far = max((s for s in t.sess.plan["stops"] if s["kind"] == "place"), key=lambda s: s["leg"]["min"])["id"]
    t.say(said)
    assert far not in t.stops


@pytest.mark.parametrize(("lang", "said"), [("ko", "거기까지 너무 멀지 않아?"), ("en", "is it too far?"), ("en", "not too far, good"), ("zh", "不太远，挺好")])
def test_not_too_far(real, lang, said):
    t, _ = start(real, lang, WEST9[lang])
    had = t.stops
    t.say(said)
    assert t.stops == had


@pytest.mark.parametrize(("lang", "add", "no", "back", "word"), [
    ("ko", "섭지코지 넣어 줘", "한라산 정상 넣어 줘", "방금 거 취소해 줘", "방금은 바꾼 것이 없어"), ("en", "add Seopjikoji", "add Hallasan", "undo that", "Your last request changed nothing"), ("zh", "加上涉地可支", "再加一个咖啡馆", "撤销", "刚才没有改动"),
])
def test_undo_names_what_came_back(real, lang, add, no, back, word):
    t, _ = start(real, lang, EAST9[lang])
    first = t.stops
    t.say(add)
    assert t.stops != first
    out = texts(t.say(back))
    assert t.stops == first and len(out) > 1 and real.name(SEOP, lang) in " ".join(out)
    t.say(add), t.say(no)
    out = texts(t.say(back))
    assert t.stops == first and out[0].startswith(word) and real.name(SEOP, lang) in " ".join(out)


TWO_EAST = {"ko": "내일 둘이 동부", "en": "2 adults east tomorrow", "zh": "明天两个人去东边"}


def cost(t: Talk) -> int:
    return t.sess.plan["totals"]["cost"]


def lunch(t: Talk) -> dict:
    return next(s for s in t.sess.plan["stops"] if s["meal"] == "lunch")


@pytest.mark.parametrize(("lang", "first", "said", "line"), [
    ("ko", "내일 둘이 서쪽", ("한림공원 빼 줘", "어른 3명으로 바꿔 줘", "방금 거 취소해 줘"), "인원을 직전으로 되돌렸습니다."), ("en", EAST9["en"], ("remove Udo Island", "change it to 4 people", "undo that"), ""), ("zh", EAST9["zh"], ("去掉牛岛", "改成4个人", "撤销"), ""),
])
def test_undoing_the_party_keeps_the_stops(real, lang, first, said, line):
    """인원만 되돌린다. 그 앞에서 뺀 곳은 그대로 빠져 있고 비용은 인원에 맞는다."""
    t, _ = start(real, lang, first, said[0])
    stops, money = t.stops, cost(t)
    t.say(said[1])
    assert t.stops == stops and cost(t) > money
    out = texts(t.say(said[2]))
    assert t.stops == stops and cost(t) == money and t.sess.cond.adults == 2 and line in " ".join(out)


def test_undoing_the_budget_first(real):
    t, _ = start(real, "ko", EAST9["ko"], "우도 빼 줘", "예산 30만원으로 해 줘", "취소해 줘")
    assert t.sess.cond.budget is None and UDO not in t.stops
    t.say("취소해 줘")
    assert UDO in t.stops


@pytest.mark.parametrize(("lang", "first", "said", "move"), [
    ("ko", "내일 셋이 서쪽", "점심 한 시간 일찍 먹자", -60), ("ko", "내일 셋이 서쪽", "점심 한 시간 당겨 줘", -60), ("ko", "내일 부모님이랑 동쪽", "점심을 한 시간 더 늦게 먹고 싶어", 60),
    ("en", "Tomorrow, 2 adults, Jeju City", "Move lunch one hour later", 60), ("en", "Tomorrow, 2 adults, Jeju City", "Push lunch back by an hour", 60), ("zh", "明天两个人去东边", "午饭推迟一个小时", 60),
])
def test_lunch_moves_by_an_hour(real, lang, first, said, move):
    """'한 시간 늦춰 줘'는 하루 전체가 아니라 점심 시각을 옮기라는 말이다."""
    t, _ = start(real, lang, first)
    was, end = lunch(t)["start"], t.sess.cond.end
    t.say(said)
    assert abs(lunch(t)["start"] - was - move) <= 15 and t.sess.cond.end == end and len(t.stops) > 3


def test_an_hour_for_something_the_plan_cannot_hold(real):
    t, _ = start(real, "ko", "내일 둘이서 제주시 쪽으로 하루 코스")
    had = t.stops
    assert t.say("낮잠 잘 시간 한 시간만 넣어 줘") and t.stops == had


def test_one_more_hour_for_the_day(real):
    t, _ = start(real, "zh", TWO_EAST["zh"], "多加一个小时")
    assert t.sess.cond.end == 1140


@pytest.mark.parametrize(("lang", "said", "start_at", "end"), [
    ("ko", "점심 바꿔 줘, 5시에 끝내자", None, 1020), ("ko", "점심 일찍 먹게 10시에 출발하자", 600, None), ("ko", "점심 당겨 줘, 11시에 출발할게", 660, None), ("ko", "저녁은 해산물로 바꿔 줘요 8시에 끝나게", None, 1200),
    ("en", "move lunch earlier, we start at 10am", 600, None), ("en", "push dinner later, start 11am", 660, None), ("zh", "午餐早点吃，下午5点结束", None, 1020), ("zh", "午餐改成面条，晚上7点结束", None, 1140), ("zh", "晚餐推迟，早上10点出发", 600, None),
])
def test_the_hour_belongs_to_the_day_not_the_meal(real, lang, said, start_at, end):
    t, _ = start(real, lang, WEST9[lang], said)
    assert not {start_at, end} - {None} & {*t.sess.cond.meal_at.values()}
    assert (start_at is None or t.sess.cond.start == start_at) and (end is None or t.sess.cond.end == end)


@pytest.mark.parametrize(("lang", "said"), [("ko", "너무 비싸"), ("ko", "좀 더 싸게 안 될까?"), ("ko", "비용 좀 줄여 줘"), ("en", "That's too expensive"), ("en", "Can we do it for less?"), ("zh", "太贵了")])
def test_too_expensive(real, lang, said):
    t, _ = start(real, lang, TWO_EAST[lang])
    was = cost(t)
    t.say(said)
    assert cost(t) < was


@pytest.mark.parametrize(("lang", "first", "said"), [("ko", "내일 셋이 남쪽 여행", "싸고 맛있는 데로 점심 바꿔 줘"), ("en", TWO_EAST["en"], "cheaper restaurants please"), ("zh", TWO_EAST["zh"], "便宜一点的餐厅")])
def test_a_cheaper_restaurant_changes_only_the_meal(real, lang, first, said):
    t, _ = start(real, lang, first)
    sights, was = [i for i in t.stops if i in real.places], lunch(t)
    t.say(said)
    assert [i for i in t.stops if i in real.places] == sights
    assert lunch(t)["id"] != was["id"] and lunch(t)["cost"] < was["cost"]


def test_no_cheaper_restaurant_is_said(real):
    t, _ = start(real, "ko", WEST9["ko"])
    had = t.stops
    out = texts(t.say("식당 더 싼 데로 바꿔 줘"))
    assert t.stops == had and "저렴하면서" in out[0]


@pytest.mark.parametrize(("lang", "said", "adults"), [
    ("ko", "3명으로 늘었어", 3), ("ko", "아빠도 같이 가기로 했어", 3), ("ko", "아빠도 좋아하실 거야", 2), ("en", "My mom is joining us too", 3), ("en", "there will be three of us now", 3), ("en", "we are now 4", 4), ("zh", "变成三个人了", 3), ("zh", "我妈妈也一起去", 3),
])
def test_one_more_person(real, lang, said, adults):
    assert start(real, lang, TWO_EAST[lang], said)[0].sess.cond.adults == adults


@pytest.mark.parametrize(("lang", "said", "begin", "end"), [("en", "Between 1pm and 5pm actually", 780, 1020), ("ko", "오전은 비워 줘", 720, 1080), ("zh", "上午空出来吧", 720, 1080)])
def test_only_part_of_the_day_is_left(real, lang, said, begin, end):
    t, _ = start(real, lang, TWO_EAST[lang], said)
    assert (t.sess.cond.start, t.sess.cond.end) == (begin, end)


@pytest.mark.parametrize(("lang", "said", "pid", "more"), [
    ("ko", "아쿠아플라넷에서 1시간 더", AQUA, 0), ("en", "What if we stay an hour longer at the aquarium?", AQUA, 0), ("en", "Can I stay longer on the island?", UDO, 0), ("en", "Could we have half an hour more at the first stop?", UDO, 0),
])
def test_more_time_never_adds_a_place(real, lang, said, pid, more):
    t, _ = start(real, lang, TWO_EAST[lang])
    had, was = {*t.stops}, lasts(t)[pid]
    t.say(said)
    assert {*t.stops} <= had and lasts(t).get(pid, 0) >= was + more


@pytest.mark.parametrize(("lang", "said"), [("ko", "여기 말고 다른 데 갈래"), ("ko", "이런 데 말고 다른 곳"), ("en", "I want to go somewhere else instead"), ("zh", "换个地方"), ("zh", "不想去这些")])
def test_somewhere_else(real, lang, said):
    t, _ = start(real, lang, TWO_EAST[lang])
    had = {*t.stops}
    t.say(said)
    assert not had & {*t.stops}


SOUTH2 = {"ko": "내일 둘이 서귀포", "en": "2 adults Seogwipo tomorrow", "zh": "明天两个人去西归浦"}


@pytest.mark.parametrize(("lang", "said"), [("ko", "노을 말고 숲이 좋겠어"), ("zh", "不想看日落，想去森林")])
def test_a_forest_instead(real, lang, said):
    """일정에 숲이 없으면 한 곳만 숲으로 바꾼다."""
    t, _ = start(real, lang, SOUTH2[lang])
    had = {*t.stops}
    assert not had & {*real.of_kind("forest")}
    t.say(said)
    assert {*t.stops} & {*real.of_kind("forest")} and len(had - {*t.stops}) == 1


@pytest.mark.parametrize(("lang", "said"), [("ko", "폭포 말고 다른 거"), ("en", "I want something other than waterfalls"), ("en", "anything but waterfalls")])
def test_anything_but_a_waterfall(real, lang, said):
    t, _ = start(real, lang, SOUTH2[lang])
    assert {*t.stops} & {*real.of_kind("waterfall")}
    t.say(said)
    assert not {*t.stops} & {*real.of_kind("waterfall")}


@pytest.mark.parametrize(("lang", "said", "why"), [("ko", "너무 멀어", "우도까지 가는 길이 가장 길어"), ("en", "too far", "Udo Island has the longest drive"), ("zh", "太远了", "去牛岛的车程最长")])
def test_too_far_says_why_that_stop(real, lang, said, why):
    t, out = start(real, lang, TWO_EAST[lang], said)
    assert UDO not in t.stops and any(why in x for x in out)


@pytest.mark.parametrize(("lang", "said"), [("ko", "숙소가 너무 멀어"), ("zh", "酒店太远了")])
def test_the_hotel_is_too_far(real, lang, said):
    assert UDO in start(real, lang, TWO_EAST[lang], said)[0].stops


@pytest.mark.parametrize(("lang", "said", "word"), [("ko", "일정 3일치로 늘려 줘", "하루"), ("en", "make it a 2 day trip", "one day"), ("zh", "改成两天的行程", "一日|一天")])
def test_a_longer_trip_is_declined(real, lang, said, word):
    t, _ = start(real, lang, TWO_EAST[lang])
    had, day = t.stops, t.sess.cond.day
    out = " ".join(texts(t.say(said)))
    assert t.stops == had and t.sess.cond.day == day and any(w in out for w in word.split("|"))


@pytest.mark.parametrize(("lang", "first", "said", "adults"), [
    ("ko", "오늘 비 오는데 아이 둘이랑 동부 5시까지", "처음부터 다시 짜 줘, 내일 혼자 서부로", 1), ("en", "It is raining today, two kids and two of us, east until 5", "start over, just two adults, west", 2), ("zh", "今天下雨，带两个孩子去东部，5点前结束", "重新开始，两个大人去西部", 2),
])
def test_starting_over_without_the_children(real, lang, first, said, adults):
    c = start(real, lang, first, said)[0].sess.cond
    assert (c.adults, c.children, c.regions) == (adults, 0, ["west"]) and "kids" not in c.interests


def test_no_dinner_to_push_back(real):
    t, out = start(real, "en", TWO_EAST["en"], "Push dinner back an hour")
    assert "This itinerary has no dinner." in out[0]
    t.say("add dinner")
    assert any(s["meal"] == "dinner" for s in t.sess.plan["stops"])


@pytest.mark.parametrize(("lang", "said", "line"), [
    ("ko", "내일 둘이 야경 보러 다니고 싶어", "해가 진 뒤에 밤 풍경을 볼 만한 곳이 없습니다."), ("en", "Tomorrow for two in Seogwipo with night views", "no stop for night views after dark"), ("zh", "明天一个人，想看夜景", "天黑之后没有可以看夜景的地方"),
    ("ko", "내일 둘이 일몰 보고 싶어요 서쪽으로", "그 시각에 야외로 가는 곳이 없습니다."), ("zh", "明天想看日落，不开车", "那个时间没有户外景点"),
])
def test_a_plan_without_the_light_they_want_says_so(real, lang, said, line):
    assert any(line in x for x in start(real, lang, said)[1] or texts(Talk(real, FakeModel(down=True), lang).say(said)))


def test_pork_for_one_person(real):
    """지역을 말하지 않았어도 일정이 있는 지역의 음식점으로 까닭을 댄다."""
    t, _ = start(real, "ko", "내일 혼자 서귀포")
    t.sess.cond.regions = []
    assert "2인분부터" in texts(t.say("나 흑돼지 꼭 먹을 거야"))[0]


@pytest.mark.parametrize(("lang", "first", "said", "line"), [
    ("ko", "내일 둘이 제주시와 서부 9시부터 6시까지", "천천히 다니고 싶어", "나머지는 시각만 바뀌었습니다."), ("en", "Two of us in Jeju City and the west tomorrow until 6pm", "Slow it down", "For the other stops, only the times changed."), ("zh", "明天两个人去济州市和西边，玩到下午6点", "慢一点", "其余地点只调整了时间。"),
])
def test_names_are_not_listed_when_only_times_moved(real, lang, first, said, line):
    out = start(real, lang, first, said)[1]
    assert line in out, out
