"""이름을 대지 않아 비서가 스스로 고르는 곳. 걷기 불편한 사람, 비, 먹고 싶은 음식에 맞는지 본다."""

import asyncio
from datetime import date

import pytest
from helpers import TODAY, FakeModel, Talk, conditions, texts

from app import agent as agent_module
from app import rules
from app.agent import SAMPLES, Agent
from app.clock import hhmm
from app.trip import Change, make_plan

SOUTH = {"ko": "내일 부모님과 서귀포를 천천히 둘러보고 싶어. 어머니가 무릎이 안 좋으셔.", "en": "Tomorrow I want to see Seogwipo slowly with my parents. My mother has a bad knee.", "zh": "明天想和父母慢慢逛西归浦，妈妈膝盖不太好。"}
WEST = {"ko": "친구 셋이 서쪽 바다랑 카페 위주로 저녁 8시까지. 예산은 다 해서 15만 원이야.", "en": "Three friends, beaches and cafes in the west until 8 pm. Our total budget is 150,000 won.", "zh": "三个朋友想在西部看海、喝咖啡，到晚上8点。总预算15万韩元。"}


def after(real, lang, first, *said):
    t = Talk(real, FakeModel(down=True), lang)
    t.say(first)
    had = t.stops
    for s in said:
        ev = t.say(s)
    return t, had, texts(ev)


# 걷기 ---------------------------------------------------------------------


@pytest.mark.parametrize(("lang", "said"), [("ko", "두 번째 장소 바꿔 줘"), ("en", "Swap the second place"), ("zh", "换掉第二个地方")])
def test_a_swap_goes_to_an_easy_place(real, lang, said):
    t, had, _ = after(real, lang, SOUTH[lang], said)
    new = {*t.stops} - {*had}
    assert new and all(real.places[i]["walking"] == "easy" for i in new)


@pytest.mark.parametrize(("lang", "said", "note"), [("ko", "5만원 안으로 줄여 줘", "쇠소깍에는 걷기 힘든 구간이 조금 있습니다. 물길을 내려다보는"), ("en", "Bring it under 50,000 won", "Soesokkak Estuary has a few harder stretches. The boardwalk"), ("zh", "控制在5万韩元以内", "牛沼河口有少量不好走的路段。俯瞰河道")])
def test_a_small_budget_does_not_mean_a_steep_forest(real, lang, said, note):
    t, _, out = after(real, lang, SOUTH[lang], said)
    assert "seogwipo-healing-forest" not in t.stops and t.sess.plan["totals"]["cost"] <= 50000
    uneven = [i for i in t.stops if i in real.places and real.places[i]["walking"] != "easy"]
    assert uneven == ["soesokkak"] and note in " ".join(out)  # 쉬운 곳만으로는 두 시간 넘게 비어 하나만 넣었고, 길이 어떤지 알린다


def test_a_place_that_needs_booking_waits(real):
    """예약해야 들어가는 곳은 당장 오늘내일이면 뒤로 미루고, 콕 집어 말하면 넣는다."""
    base = dict(regions=["south"], start_place="jungmun", finish="jungmun", start=600, end=1020, interests=["healing"], children=0, weather="clear")
    day = lambda n: TODAY.replace(day=TODAY.day + n)  # noqa: E731
    forest = "seogwipo-healing-forest"
    ids = lambda c: {s["id"] for s in make_plan(real, c, {forest: 1.0}).plan["stops"]}  # noqa: E731
    assert forest not in ids(conditions(day=day(1), **base))
    assert forest in ids(conditions(day=day(3), **base)) and forest in ids(conditions(day=day(1), must=[forest], **base))


@pytest.mark.parametrize(("lang", "said", "answer"), [
    ("ko", "힘들어서 좀 쉬고 싶어", "지금도 여유 있는 일정이라 바꾸지 않았습니다. 빼고 싶은 곳을 말씀해 주세요."), ("ko", "좀 여유롭게 다니고 싶어", "이미 여유롭게 짠 일정입니다."),
    ("en", "We are tired, slow it down", "This is already a relaxed itinerary."), ("zh", "有点累，想慢一点", "当前行程已经比较轻松。"),
])
def test_slower_than_slow(real, lang, said, answer):
    t, had, out = after(real, lang, SOUTH[lang], said)
    assert t.stops == had and out[0].startswith(answer)


def test_a_tired_traveler_gets_a_slower_day(store, talk):
    t = talk()
    t.say("동쪽에서 오후 6시까지")
    t.say("힘들어서 좀 쉬고 싶어")
    assert t.sess.cond.pace == "relaxed"


# 카페 ---------------------------------------------------------------------


@pytest.mark.parametrize(("lang", "rain", "said", "answer"), [
    ("ko", "갑자기 비가 와", "카페 하나 추가해 줘", "'오설록 티뮤지엄 넣어 줘'라고 말씀해 주세요"), ("en", "It started raining", "Add a cafe", 'Say "add OSULLOC Tea Museum"'), ("zh", "突然下雨了", "再加一个咖啡馆", "请说“加上OSULLOC茶博物馆”"),
])
def test_a_cafe_is_not_a_garden_in_the_rain(real, lang, rain, said, answer):
    t = Talk(real, lang=lang)
    t.say(SOUTH[lang])
    t.say(rain)
    had, out = t.stops, texts(t.say(said))
    assert t.stops == had and len(out) == 1 and answer in out[0]


@pytest.mark.parametrize(("lang", "said", "answer"), [("ko", "카페 하나 추가해 줘", "더 찾지 못했습니다"), ("en", "Add a cafe", "I could not find another place like that"), ("zh", "再加一个咖啡馆", "没有找到更多")])
def test_a_cafe_already_in_the_plan(real, lang, said, answer):
    t, had, out = after(real, lang, WEST[lang], said)
    assert "osulloc-tea-museum" in had and t.stops == had and answer in out[0]


def test_a_kind_skips_what_the_rain_spoils(real):
    t, had, out = after(real, "ko", SOUTH["ko"], "갑자기 비가 와", "폭포 하나 더 넣어 줘")
    assert "더 찾지 못했습니다" in out[0] and not {*t.stops} & {*real.of_kind("waterfall")}


# 음식 ---------------------------------------------------------------------


@pytest.mark.parametrize(("lang", "said", "answer"), [
    ("ko", "점심은 흑돼지 먹고 싶어", "이 일정에 맞는 흑돼지 음식점이 없어 점심은 협재수우동에서 먹는 그대로 두었습니다."), ("en", "I want black pork for lunch", "No restaurant serving black pork fits this plan, so lunch stays at Hyeopjae Suudong."), ("zh", "午餐想吃黑猪肉", "没有供应黑猪肉的餐厅适合这个行程，午餐仍在挟才秀乌冬。"),
])
def test_a_pork_cutlet_is_not_black_pork(real, lang, said, answer):
    t = Talk(real, lang=lang)
    t.sess = t.agent.session("thursday-1", date(2026, 12, 24), 760, lang)  # 화요일에는 돈가스집이 쉰다
    t.say(WEST[lang])
    assert "r-hyeopjae-suudong" in t.stops
    had, out = t.stops, texts(t.say(said))
    assert t.stops == had and answer in out


@pytest.mark.parametrize(("lang", "said"), [("ko", "점심은 흑돼지 먹고 싶어"), ("en", "Can we have black pork for lunch instead?"), ("zh", "午餐想吃黑猪肉")])
def test_black_pork_where_there_is_some(real, lang, said):
    t, _, _ = after(real, lang, SOUTH[lang], said)
    assert "r-kkamang-dwaeji-jungmun" in t.stops


def test_a_food_nobody_serves_keeps_the_restaurant(real):
    """먹고 싶은 음식을 내는 곳이 없는데 까닭 없이 다른 음식점으로 바꾸지 않는다."""
    cond = conditions(regions=["west"], start_place="hyeopjae", finish="hyeopjae", end=1140, children=0)
    old = make_plan(real, cond, {}).plan
    new = make_plan(real, cond.model_copy(update={"food_at": {"lunch": ["beef"]}, "lunch": "yes"}), {}, Change(old=old, keep=True)).plan
    assert [s["id"] for s in new["stops"]] == [s["id"] for s in old["stops"]]


# 첫머리 --------------------------------------------------------------------


@pytest.mark.parametrize(("lang", "head"), [("ko", "관광지 4곳을 둘러보고 점심을 먹는 일정입니다."), ("en", "takes you to 4 sights in Seogwipo and Jungmun, with lunch on the way."), ("zh", "4处景点，另安排午餐。")])
def test_the_first_line_counts_sights_and_meals_apart(real, lang, head):
    t = Talk(real, lang=lang)
    out = texts(t.say(SOUTH[lang]))
    kinds = [s["kind"] for s in t.sess.plan["stops"]]
    assert kinds.count("place") == 4 and kinds.count("meal") == 1 and head in out[0]


# 첫 화면의 견본 ---------------------------------------------------------------


@pytest.mark.parametrize("now", [550, 760, 815, 925, 1090])
def test_a_sample_is_what_pressing_gives_now(real, now):
    async def go():
        agent = Agent(real, FakeModel(down=True))
        for lang in ("ko", "en", "zh"):
            texts_now, got = [x for _, x in agent.examples(lang, now)], await agent.sample(lang, TODAY, now)
            for i, (text, plan) in enumerate(zip(texts_now, got, strict=True)):
                sess = agent.session(f"press-{lang}-{i}", TODAY, now, lang)
                async for _ in agent.handle(sess, agent_module.ChatIn(session="press-0000", message=text, lang=lang)):
                    pass
                assert [(s["id"], s["start"]) for s in plan["stops"]] == [(s["id"], s["start"]) for s in sess.plan["stops"]]

    asyncio.run(go())


def test_samples_are_shared_and_bounded(real, monkeypatch):
    async def go():
        agent, made = Agent(real, FakeModel(down=True)), []

        async def tried(text, lang, today, now):
            made.append(text)
            await asyncio.sleep(0)
            return {"text": text, "now": now}

        monkeypatch.setattr(agent, "_try", tried)
        a, b = await asyncio.gather(agent.sample("ko", TODAY, 751), agent.sample("ko", TODAY, 754))  # 나서는 시각이 같다
        assert a is b and len(made) == 3
        for now in range(600, 900, 5):
            await agent.sample("en", TODAY, now)
        assert len(agent.samples) == SAMPLES

        async def broken(*_):
            raise ValueError

        monkeypatch.setattr(agent, "_try", broken)
        with pytest.raises(ValueError):
            await agent.sample("zh", TODAY, 600)
        monkeypatch.setattr(agent, "_try", tried)
        assert len(await agent.sample("zh", TODAY, 600)) == 3  # 잘못된 것을 지니고 있지 않는다

    asyncio.run(go())


def test_samples_are_ready_before_they_are_asked(real, monkeypatch):
    async def go():
        agent = Agent(real, FakeModel(down=True))

        async def tried(*_):
            return None

        monkeypatch.setattr(agent, "_try", tried)
        agent.watched = {"ko": agent.watched["ko"], "zh": -1e9}  # 중국어 첫 화면은 오래 아무도 열지 않았다
        task = asyncio.create_task(agent.keep_samples(lambda: (TODAY, 760)))
        await asyncio.sleep(0.05)
        task.cancel()
        assert sorted(k[0] for k in agent.samples) == ["ko", "ko"]  # 지금 것과 5분 뒤의 것

    asyncio.run(go())


# 둘째 확인에서 나온 말들 ------------------------------------------------------

EAST = {"ko": "동쪽에서 저녁 8시까지. 바다랑 자연 좋아해", "en": "In the east until 8 pm. We love the sea and nature.", "zh": "在东部玩到晚上8点。喜欢大海和自然。"}


@pytest.mark.parametrize(("lang", "said"), [
    ("ko", "하나도 안 힘들어, 쉬는 시간 줄여도 돼"), ("ko", "아직 안 피곤해서 쉬지 않고 더 볼래"), ("en", "We are not tired at all, what else can we do?"), ("en", "Hi, I'm not tired"), ("zh", "我们不累，不想休息"),
    ("ko", "카페에서 좀 쉬고 싶어"), ("ko", "점심 먹고 좀 쉬고 싶어"), ("ko", "길이 힘들면 쉬운 곳으로 바꿔 줘"), ("en", "I want to rest at a cafe"),
])
def test_not_tired_loses_nothing(real, lang, said):
    t, had, _ = after(real, lang, EAST[lang], said)
    assert {*had} <= {*t.stops} and t.sess.cond.pace != "relaxed"


@pytest.mark.parametrize(("text", "tired"), [
    ("힘들어서 좀 쉬고 싶어", True), ("We are tired, slow it down", True), ("I'm tired, not hungry", True), ("The kids say we're tired of walking", True), ("我们累了，想休息一下", True),
    ("I'm tired of the sea", False), ("We're never tired", False), ("还没累，不用休息", False), ("쉬지 않아도 돼", False),
])
def test_who_is_tired(text, tired):
    assert rules.tired(text) == tired


def test_tired_of_the_sea(real):
    """바다가 물렸다는 말이지 천천히 가자는 말이 아니다."""
    t, had, _ = after(real, "en", EAST["en"], "I'm tired of the sea")
    assert t.sess.cond.pace != "relaxed" and "sea" not in t.sess.cond.interests and len(t.stops) == len(had)


@pytest.mark.parametrize(("lang", "said", "head"), [("ko", "피곤하니까 일찍 들어가서 쉬자", "지금 일정은 {}에 끝납니다."), ("ko", "피곤해서 일찍 숙소 들어가서 쉬고 싶어", "지금 일정은 {}에 끝납니다."), ("en", "I'm exhausted, let's head back early", "The itinerary now ends at {}."), ("zh", "累了，想早点回去休息", "当前行程{}结束。")])
def test_heading_back_early_asks_until_when(real, lang, said, head):
    t, had, out = after(real, lang, WEST[lang], said)
    assert t.stops == had and t.sess.cond.pace == "normal" and out[0].startswith(head.format(hhmm(t.sess.plan["finish"]["t"])))


@pytest.mark.parametrize(("lang", "first", "said"), [("ko", "애 둘 데리고 동쪽. 비 와. 오후 5시까지", "카페 하나 넣어 줘"), ("en", "Two kids, the east, it's raining, until 5 pm", "Add a cafe"), ("zh", "带两个孩子去东部，下雨，到下午5点", "再加一个咖啡馆")])
def test_it_never_advises_giving_up_the_day(real, lang, first, said):
    """넣으려면 하루를 거의 다 비워야 하는 곳은 권하지 않는다. 권할 때는 빠질 곳을 밝힌다."""
    t, had, out = after(real, lang, first, said)
    assert t.stops == had and len(out) == 1
    for i in real.places:
        n = real.name(i, lang)
        if n in out[0] and i not in had:  # 권했다면 그 말대로 했을 때 끼니를 지키고 절반 넘게 남는다
            t.say({"ko": f"{n} 넣어 줘", "en": f"add {n}", "zh": f"加上{n}"}[lang])
            lost = {*had} - {*t.stops}
            assert len(lost) * 2 < len(had) and all(real.name(x, lang) in out[0] for x in lost) and not any(x.startswith("r-") for x in lost)


@pytest.mark.parametrize(("lang", "said"), [("ko", "점심 식당을 흑돼지집으로 바꿔 줘"), ("ko", "점심은 흑돼지로 해 줘"), ("en", "Swap the lunch place for a black pork restaurant"), ("en", "Switch lunch to black pork BBQ"), ("zh", "把午餐换成黑猪肉"), ("zh", "把餐厅换成黑猪肉店")])
def test_a_swap_to_black_pork(real, lang, said):
    t, had, _ = after(real, lang, SOUTH[lang], said)
    assert {*t.stops} - {*had} == {"r-kkamang-dwaeji-jungmun"} and len(t.stops) == len(had)


@pytest.mark.parametrize(("lang", "said", "stays"), [("ko", "점심 식당을 흑돼지집으로 바꿔 줘", "이 일정에 맞는 흑돼지 음식점이 없어 점심은 "), ("en", "Swap the lunch place for a black pork restaurant", "No restaurant serving black pork fits this plan, so lunch stays at "), ("zh", "把午餐换成黑猪肉", "没有供应黑猪肉的餐厅适合这个行程，午餐仍在")])
def test_no_black_pork_to_swap_to(real, lang, said, stays):
    t, had, out = after(real, lang, WEST[lang], said)
    assert t.stops == had and out[0].startswith(stays)


@pytest.mark.parametrize(("lang", "said"), [("ko", "점심은 돈가스, 저녁은 흑돼지 먹고 싶어"), ("en", "Pork cutlet for lunch and black pork for dinner"), ("zh", "午餐吃猪排，晚餐吃黑猪肉")])
def test_lunch_cutlet_dinner_black_pork(real, lang, said):
    """흑돼지는 저녁에만 걸린다. 점심의 돈가스까지 흑돼지여야 하는 것은 아니다."""
    t, _, out = after(real, lang, EAST[lang], said)
    cond = t.sess.cond
    assert cond.food_at == {"lunch": ["pork"], "dinner": ["pork"]} and cond.black_pork == ["dinner"]
    lunch = next(s["id"] for s in t.sess.plan["stops"] if s["meal"] == "lunch")
    assert "pork" in real.restaurants[lunch]["tags"] and {"ko": "2인분부터 주문을 받아 저녁은", "en": "so dinner stays at", "zh": "晚餐仍在"}[lang] in " ".join(out)


def test_no_pork_is_no_wish(real):
    t, _, _ = after(real, "en", EAST["en"], "No pork for dinner")
    assert t.sess.cond.food_avoid == ["pork"] and not t.sess.cond.black_pork


def test_pork_will_do(real):
    t, had, out = after(real, "ko", SOUTH["ko"], "그냥 돼지고기면 돼")
    lunch = next(s["id"] for s in t.sess.plan["stops"] if s["meal"] == "lunch")
    assert "pork" in real.restaurants[lunch]["tags"]


@pytest.mark.parametrize(("regions", "place", "end"), [(["south"], "seogwipo", 1020), (["west"], "hyeopjae", 1200)])
def test_a_bad_knee_still_sees_the_sea(real, regions, place, end):
    """걷기 쉬운 바다가 없으면 조금 힘든 구간이 있는 바다라도 한 곳은 넣고, 나머지는 쉬운 곳으로 채운다."""
    plan = make_plan(real, conditions(regions=regions, start_place=place, finish=place, start=700, now=700, end=end, children=0, interests=["sea"], easy_walk=True), {}).plan
    seen = [real.places[s["id"]] for s in plan["stops"] if s["kind"] == "place"]
    assert any("sea" in p["interests"] for p in seen) and all(p["walking"] == "easy" or "sea" in p["interests"] for p in seen)


def test_an_aching_leg_gets_no_harder_place(real):
    t, had, _ = after(real, "ko", WEST["ko"], "다리 아파 쉬엄쉬엄 가자")
    assert {*t.stops} < {*had}


@pytest.mark.parametrize(("lang", "said"), [("ko", "바다도 보고 싶어"), ("en", "We also want to see the coast"), ("zh", "也想看海")])
def test_the_sea_can_be_added(real, lang, said):
    t, had, _ = after(real, lang, SOUTH[lang], said)
    new = [real.places[i] for i in t.stops if i not in had]
    assert {*had} <= {*t.stops} and any("sea" in p["interests"] for p in new)


def test_a_sample_nobody_waited_for(real, monkeypatch):
    """기다리던 사람이 떠난 뒤에 잘못된 것도 남지 않는다."""
    async def run():
        agent = Agent(real, FakeModel(down=True))
        real_try = agent._try

        async def slow(*_):
            await asyncio.sleep(0.03)
            raise RuntimeError("broken")

        monkeypatch.setattr(agent, "_try", slow)
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(agent.sample("ko", TODAY, 760), 0.01)
        await asyncio.sleep(0.1)
        monkeypatch.setattr(agent, "_try", real_try)
        assert len(await agent.sample("ko", TODAY, 760)) == 3

    asyncio.run(run())
