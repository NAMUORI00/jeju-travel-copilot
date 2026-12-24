"""모델이 쓴 문장을 사실과 견주는 검사. 작은 모델이 실제로 틀렸던 문장을 본으로 삼는다."""

from datetime import date

import pytest
from helpers import conditions

from app import answers, claims, guard, narrate
from app.facts import Facts, ask_facts, plan_facts
from app.guard import objection, split_sentences
from app.trip import make_plan
from app.wording import josa, left_out, listing, polite


@pytest.fixture(scope="module")
def facts(store, rainy_plan):
    cond, plan = rainy_plan
    return plan_facts(store, cond, plan, "ko")


OK = [
    "아쿠아플라넷 제주는 아이들과 함께 보기 좋은 실내 관광지입니다.",
    "아쿠아플라넷 제주는 비가 와도 편하게 볼 수 있습니다.",
    "섭지코지는 비를 맞는 야외이니 우산을 챙기시는 것이 좋습니다.",
    "성산일출봉은 비가 와서 넣지 않았습니다.",
]
BAD = [
    ("한림공원도 함께 둘러보세요.", "place"),  # 사실에 없는 곳
    ("성산일출봉도 함께 둘러보세요.", "place"),  # 비가 와서 뺀 곳을 권했다
    ("아쿠아플라넷 제주는 11:11에 입장이 끝납니다.", "time"),
    ("입장료는 모두 12,345원입니다.", "money"),
    ("이동에는 4시간 7분이 걸립니다.", "span"),
    ("섭지코지는 비가 와도 괜찮습니다.", "weather"),
    ("비가 오는 대로 가실 수 있습니다.", "weather"),  # 일정에 비를 맞는 곳이 있는데 뭉뚱그려 괜찮다고 했다
    ("아쿠아플라넷 제주를 관람했습니다.", "tone"),
    ("아쿠아플라넷 제주는 아이가 좋아해.", "tone"),
    ("아쿠아플라넷 제주는 適合합니다.", "script"),
    ("가람정원에서 꽃을 볼 수 있습니다.", "place"),  # 본보기에 쓴 지어낸 이름
]


@pytest.mark.parametrize("sentence", OK)
def test_true_sentences_pass(store, facts, sentence):
    assert objection(store, facts, sentence, "ko") is None


@pytest.mark.parametrize("sentence, why", BAD)
def test_false_sentences_are_blocked(store, facts, sentence, why):
    assert objection(store, facts, sentence, "ko") == why


@pytest.mark.parametrize("sentence, lang, why", [
    ("Seopjikoji is a great choice for the rain.", "en", "weather"),
    ("Aqua Planet Jeju is a great choice for the rain, and Seopjikoji lets the children run around.", "en", None),
    ("涉地可支下雨也能参观。", "zh", "weather"),
    ("Aqua Planet济州下雨也能参观。", "zh", None),
])
def test_weather_claims_in_other_languages(store, rainy_plan, sentence, lang, why):
    cond, plan = rainy_plan
    assert objection(store, plan_facts(store, cond, plan, lang), sentence, lang) == why


@pytest.mark.parametrize("text, done, rest", [
    ("하나입니다. 둘입니다. 셋", ["하나입니다.", "둘입니다."], " 셋"),
    ("It opens at 9 a.m. and closes at 6.5 p.m. today. Next", ["It opens at 9 a.m. and closes at 6.5 p.m. today."], " Next"),
    ("第一句。第二句", ["第一句。"], "第二句"),
])
def test_split_sentences(text, done, rest):
    assert split_sentences(text) == (done, rest)


@pytest.mark.parametrize("raw, fixed", [
    ("성산일출봉은 지금 일정에 없어.", "성산일출봉은 지금 일정에 없습니다."),
    ("입장은 무료야.", "입장은 무료입니다."),
    ("숲길을 걷을 수 있습니다!", "숲길을 걸을 수 있습니다."),
    ("바다 · 오름을 볼 수 있습니다.", "바다, 오름을 볼 수 있습니다."),
])
def test_clean_fixes_small_slips(raw, fixed):
    assert guard.clean(raw) == fixed


@pytest.mark.parametrize("question, answer", [
    ("섭지코지 비 와도 괜찮아?", "섭지코지는 비를 맞는 야외라 비가 오면 권하지 않습니다."),
    ("섭지코지 입장료가 얼마야?", "섭지코지 요금은 무료입니다."),
    ("섭지코지는 얼마나 걸려?", "섭지코지는 보통 1시간 머뭅니다."),
])
def test_answers_without_a_model_fit_the_question(store, rainy_plan, question, answer):
    assert answers.template_ask(store, rainy_plan[0], question, ["seopjikoji"], ["seopjikoji"], [], "ko") == [answer]


def test_why_question_gets_only_the_reason(store, rainy_plan):
    assert answers.template_ask(store, rainy_plan[0], "성산일출봉은 왜 없어?", ["seongsan-ilchulbong"], ["seongsan-ilchulbong"], ["까닭"], "ko") == ["까닭"]


@pytest.mark.parametrize("text, right", [
    ("숲길이 완만하다.", "숲길이 완만합니다."), ("바다가 푸르다.", "바다가 푸릅니다."), ("볼거리가 많다.", "볼거리가 많습니다."), ("해설을 들려준다.", "해설을 들려줍니다."), ("오르기 힘들다.", "오르기 힘듭니다."),
    ("그늘이 없다. 물을 챙긴다.", "그늘이 없습니다. 물을 챙깁니다."), ("이미 좋습니다.", "이미 좋습니다."), ("걷기 편한 길이다.", "걷기 편한 길입니다."), ("파도가 크다.", "파도가 큽니다."),
])
def test_notes_are_turned_into_polite_speech(text, right):
    assert polite(text) == right


@pytest.mark.parametrize("word, pair, right", [("만장굴", ("은", "는"), "만장굴은"), ("섭지코지", ("을", "를"), "섭지코지를"), ("서귀포", ("으로", "로"), "서귀포로"), ("협재굴", ("으로", "로"), "협재굴로"), ("9.81파크", ("이", "가"), "9.81파크가"), ("Museum", ("은", "는"), "Museum은")])
def test_korean_particles(word, pair, right):
    assert josa(word, *pair) == right


@pytest.mark.parametrize("items, lang, right", [(["A", "B"], "ko", "A, B"), (["A", "B"], "zh", "A、B"), (["A", "B"], "en", "A and B"), (["A", "B", "C"], "en", "A, B, and C"), (["flowers and plants", "the sea"], "en", "flowers and plants, and the sea"), (["A"], "en", "A")])
def test_lists_of_names(items, lang, right):
    assert listing(items, lang) == right


def test_reason_for_leaving_out_is_a_full_sentence():
    assert left_out("성산일출봉", "rain", "ko") == "성산일출봉은 비가 오면 보기 어려운 야외라 뺐습니다."
    assert left_out("Udo Island", "time", "en", "wanted") == "Udo Island could not be included because there is not enough time to get there and back."


@pytest.mark.parametrize("sentence, why", [
    ("고성 고기국수집은 유명한 맛집입니다.", "claim"),  # 지어낸 음식점을 이름난 곳이라고 했다
    ("아쿠아플라넷 제주는 아이들에게 인기 있는 곳입니다.", None),
    ("[사실]에 따르면 아쿠아플라넷 제주는 실내입니다.", "prompt"),
    ("주어진 사실에는 그 내용이 없습니다.", "prompt"),
    ("야외에서 바다를 보실 수 있습니다.", None),
])
def test_other_slips_of_the_model(store, facts, sentence, why):
    assert objection(store, facts, sentence, "ko") == why


def test_empty_praise_and_repetition_are_caught(store):
    assert guard._bare(store, "아쿠아플라넷 제주와 섭지코지를 추천합니다.")
    assert not guard._bare(store, "아쿠아플라넷 제주는 큰 수조가 있어 추천합니다.")
    said = ["아쿠아플라넷 제주는 큰 수조와 공연이 있어 아이와 보기 좋습니다."]
    assert guard.repeats(store, "섭지코지는 큰 수조와 공연이 있어 아이와 보기 좋습니다.", said)
    assert not guard.repeats(store, "섭지코지는 등대까지 이어진 바닷길이 완만합니다.", said)


def test_care_and_tips_come_from_the_data(store):
    cond = conditions(weather="rain")
    plan = make_plan(store, cond, {}).plan
    care, where = narrate.care_lines(store, cond, plan, "ko")
    assert care == [store.places[where]["kids_care"]["ko"]]
    tips = narrate.tip_lines(store, cond, plan, "ko", skip=where)
    assert all(any(t == store.places[s["id"]]["tip"]["ko"] for s in plan["stops"] if s["kind"] == "place" and s["id"] != where) for t in tips)
    assert narrate.care_lines(store, cond.model_copy(update={"children": 0}), plan, "ko") == ([], None)


def test_wet_place_put_in_on_request_comes_with_a_warning(store):
    cond = conditions(weather="rain", must=["seopjikoji"])
    plan = make_plan(store, cond, {}).plan
    assert narrate.asked_lines(store, cond, plan, "ko") == ["섭지코지는 비를 맞는 야외이니 우산이나 비옷을 챙기세요."]


@pytest.mark.parametrize("lang", ["ko", "en", "zh"])
def test_every_code_has_words(lang):
    from app.wording import WHY, WHY_NOT, why, why_not

    assert all(why(c, lang) for c in WHY) and all(why_not(c, lang) for c in WHY_NOT)
    assert all(left_out("A", c, lang) for c in WHY_NOT)


INVENTED = {  # 비 오는 날 동부 일정을 두고 지어낸 말
    "ko": [
        "섭지코지는 실내라서 비를 맞지 않습니다.", "아쿠아플라넷 제주는 야외 수족관입니다.", "아쿠아플라넷 제주는 매주 화요일에 쉽니다.", "성산일출봉은 오늘 쉬는 날이라 뺐습니다.", "성산일출봉은 예산을 넘어 뺐습니다.",
        "아쿠아플라넷 제주에서는 2시간 45분 머무릅니다.", "아쿠아플라넷 제주까지 차로 47분 걸립니다.", "오늘은 금요일입니다.", "어른 다섯 명이 함께 보기 좋습니다.", "아이 셋이 보기 좋습니다.", "일정은 제주국제공항에서 끝납니다.",
        "섭지코지에는 엘리베이터가 있습니다.", "모두 제주 서부에 있어 이동이 편합니다.", "세 곳 모두 입장료가 없습니다.", "섭지코지에 들른 다음에 아쿠아플라넷 제주에 갑니다.", "아쿠아플라넷 제주는 아이 한 명에 만원입니다.",
    ],
    "en": [
        "Seopjikoji is indoors, so you will stay dry.", "Aqua Planet Jeju is closed every Tuesday.", "All the places are on the west coast.", "Three adults can enjoy it together.", "The trip ends at Jeju International Airport.",
        "Seongsan Ilchulbong was left out because it is closed today.", "You can take a cable car up Seopjikoji.", "All of the stops are free.", "Today is a Friday.",
    ],
    "zh": ["涉地可支在室内，不会淋雨。", "Aqua Planet济州每周二休息。", "这些地方都是免费的。", "这些地方都在济州西部。", "今天是星期五。", "行程在济州国际机场结束。", "Seopjikoji is a very beautiful seaside walk near the lighthouse.", "三位大人一起去很合适。"],
}


@pytest.mark.parametrize("lang, sentence", [(k, s) for k, rows in INVENTED.items() for s in rows])
def test_invented_claims_are_blocked(store, rainy_plan, lang, sentence):
    cond, plan = rainy_plan
    assert objection(store, plan_facts(store, cond, plan, lang), sentence, lang)


@pytest.mark.parametrize("lang, sentence", [
    ("ko", "섭지코지는 실내가 아니니 비옷을 챙기세요."), ("ko", "아쿠아플라넷 제주에 들른 다음에 섭지코지에 갑니다."), ("ko", "성산일출봉은 비가 와서 뺐습니다."), ("ko", "어른 두 명과 아이 둘이 함께 보기 좋습니다."), ("ko", "모두 제주 동쪽에 있습니다."),
    ("ko", "아쿠아플라넷 제주에서는 휠체어를 빌릴 수 있습니다."), ("en", "Seopjikoji is not indoors, so bring a raincoat."), ("en", "All the places are on the east coast."), ("zh", "Aqua Planet济州在室内。"), ("zh", "两位大人和两个孩子一起去很合适。"),
])
def test_true_claims_pass(store, rainy_plan, lang, sentence):
    cond, plan = rainy_plan
    assert objection(store, plan_facts(store, cond, plan, lang), sentence, lang) is None


def test_what_the_data_says_is_not_blocked(store):
    """그 장소의 자료에 적힌 글은 그 장소를 이야기할 때 그대로 통과한다."""
    for lang in ("ko", "en", "zh"):
        for pid, p in store.places.items():
            facts = ask_facts(store, conditions(lang=lang), None, [pid], [], lang)
            for text in (p["summary"], p["rain_note"], p["kids_note"], p["walking_note"], p["closed_note"]):
                for s in split_sentences(text[lang] + "\n")[0]:
                    assert claims.wrong(store, facts, guard.clean(s), {pid}, lang) is None, s


@pytest.mark.parametrize("sentence, why", [
    ("빛의 벙커는 바다가 한눈에 보이는 곳입니다.", "claim"),  # 그곳에 없는 볼거리
    ("빛의 벙커에서 폭포를 보실 수 있습니다.", "claim"),
    ("아쿠아플라넷 제주에서는 물고기를 가까이 볼 수 있습니다.", None),
    ("섭지코지에서는 바다를 보며 걸을 수 있습니다.", None),
])
def test_sights_that_are_not_there(store, sentence, why):
    cond = conditions(must=["bunker-des-lumieres", "aqua-planet-jeju", "seopjikoji"], lunch="no", end=1080)
    assert objection(store, plan_facts(store, cond, make_plan(store, cond, {}).plan, "ko"), sentence, "ko") == why


def test_food_of_a_made_up_restaurant_is_not_praised(store, facts):
    assert objection(store, facts, "고성 고기국수집의 국물은 진한 맛이 일품입니다.", "ko") == "claim"
    assert objection(store, facts, "고성 고기국수집은 아이가 먹기 좋은 메뉴를 냅니다.", "ko") is None


def test_places_in_the_plan_are_not_said_to_be_left_out(store, facts):
    assert objection(store, facts, "아쿠아플라넷 제주는 일정에서 제외했습니다.", "ko") is not None
    assert claims.TAKEN_OUT.search("성산일출봉은 뺐습니다.") and not claims.TAKEN_OUT.search("성산일출봉을 빼고 싶으면 말씀해 주세요.")


def test_different_numbers_are_not_a_repetition(store):
    said = ["아쿠아플라넷 제주의 어른 입장료는 45,500원입니다."]
    assert not guard.repeats(store, "빛의 벙커의 어른 입장료는 19,000원입니다.", said)
    assert guard.repeats(store, "아쿠아플라넷 제주의 어른 입장료는 45,500원입니다.", said)


@pytest.mark.parametrize("text, polite_talk", [("고마워!", True), ("안녕하세요", True), ("hello", True), ("谢谢你", True), ("비가 그쳤어", False), ("얼마야?", False)])
def test_courtesy(text, polite_talk):
    assert answers.courtesy(text) is polite_talk


@pytest.mark.parametrize(("lang", "sentence", "why"), [
    ("ko", "예약하거나 전화하거나 나중에 알려 줄 수는 없으니 해 두었다거나 해 주겠다고 하지 마세요.", "prompt"), ("ko", "다른 부탁이면 제주 여행만 도울 수 있다고 하세요.", "prompt"), ("ko", "장소 이름이나 숫자는 쓰지 마세요.", "prompt"),
    ("en", "You cannot book, call, or notify anyone, so never say you did or will.", "prompt"), ("zh", "你不能预订、打电话或通知，不要说已经做了或会去做。", "prompt"),
    ("ko", "비가 온 뒤에는 바닥이 미끄러우니 뛰지 마세요.", None), ("ko", "죄송하지만 제주 여행만 도울 수 있습니다.", None), ("en", "Sorry, I can only help with trips on Jeju Island.", None), ("zh", "抱歉，我只能帮忙安排济州岛的旅行。", None),
])
def test_the_task_is_not_read_aloud(store, lang, sentence, why):
    """모델이 받은 지시문을 여행자에게 되뇌지 않는다. 여행자에게 하는 당부는 그대로 둔다."""
    from app.facts import Facts

    assert objection(store, Facts().finish(), sentence, lang) == why


@pytest.mark.parametrize(("sentence", "lang", "why"), [
    ("동문재래시장에서는 현금이 필요합니다.", "ko", "claim"), ("Most places accept cards or digital payments.", "en", "claim"), ("这里只能用现金。", "zh", "claim"),
    ("모든 장소에서 유모차로 다닐 수 있습니다.", "ko", "claim"), ("Every stop has parking.", "en", "claim"), ("所有景点都可以推婴儿车。", "zh", "claim"),
    ("아쿠아플라넷 제주는 교통이 편리합니다.", "ko", "claim"), ("Aqua Planet Jeju is conveniently located.", "en", "claim"), ("Aqua Planet济州交通便利。", "zh", "claim"),
    ("Seopjikoji is safe in the rain.", "en", "weather"), ("涉地可支下雨也很安全。", "zh", "weather"), ("섭지코지는 강풍일 때도 안정적입니다.", "ko", "weather"), ("아쿠아플라넷 제주는 실내라 안정감 있습니다.", "ko", "tone"), ("섭지코지는 흐림 날에도 산책할 수 있습니다.", "ko", "tone"), ("섭지코지는 비가 와도 사진을 잘 찍을 수 있습니다.", "ko", "weather"),
    ("I cannot plan it from the provided facts.", "en", "prompt"),
    ("제주목 관아는 사적이라 역사감이 있습니다.", "ko", "tone"),
    ("아쿠아플라넷 제주는 실내에 있고 " + "아이들과 함께 보기 좋으며 " * 6 + "편안합니다.", "ko", "tone"),
    ("Aqua Planet Jeju keeps everyone dry.", "en", None), ("Aqua Planet济州很适合孩子。", "zh", None),
])
def test_claims_without_a_source(store, rainy_plan, sentence, lang, why):
    """실제 대화에서 새어 나온 문장들. 자료에 없거나 이 일정에 맞지 않는 말이다."""
    cond, plan = rainy_plan
    assert objection(store, plan_facts(store, cond, plan, lang), sentence, lang) == why


@pytest.mark.parametrize("sentence", ["行程中不再包含曰钟美术馆。", "예산을 5만원으로 줄였습니다."])
def test_the_model_does_not_retell_the_change(sentence):
    assert guard.RETOLD.search(sentence)


@pytest.mark.parametrize(("sentence", "lang", "why"), [
    ("협재해수욕장은 노을을 보기에 좋습니다.", "ko", "time"), ("Hyeopjae Beach is lovely as the sun sets.", "en", "time"), ("挟才海水浴场适合拍照看日落。", "zh", "time"),
    ("협재해수욕장은 해돋이를 보기에 좋습니다.", "ko", "time"), ("협재해수욕장은 물이 얕고 모래가 흽니다.", "ko", None),
])
def test_the_sun_is_not_there_at_that_hour(real, sentence, lang, why):
    """낮에 들르는 곳에서 해가 뜨고 지는 모습을 본다고 하지 않는다."""
    cond = conditions(regions=["west"], start_place="hyeopjae", day=date(2026, 12, 23), start=540, end=1140)
    plan = make_plan(real, cond, {}).plan
    f = plan_facts(real, cond, plan, lang)
    f.visit["hyeopjae-beach"] = {600, 630}
    f.ids.add("hyeopjae-beach")
    assert (objection(real, f, sentence, lang) == "time") == (why == "time")


@pytest.mark.parametrize(("lang", "text", "why"), [
    ("ko", "우도는 야경을 감상할 수 있는 곳입니다.", "time"), ("en", "Udo Island provides dramatic night views of the sea.", "time"), ("zh", "牛岛有夜景灯光。", "time"),
    ("ko", "우도는 밤까지 여는 곳입니다.", "time"), ("en", "Udo Island gives you a striking night-time scene.", "time"),
    ("ko", "우도는 바람이 불어도 풀밭이 아름답습니다.", "weather"), ("en", "Udo Island is perfect for a calm, wind-resistant stop.", "weather"), ("en", "Udo Island gives a calm start to the day in strong wind.", "weather"), ("zh", "牛岛适合在风中感受大海。", "weather"),
    ("ko", "우도는 버스 정류장에서 가깝습니다.", "claim"), ("en", "Udo Island is close to a bus stop.", "claim"), ("zh", "牛岛就在公交站旁边。", "claim"), ("en", "Udo Island has three waterfalls.", "claim"),
    ("ko", "우도는 섬을 한 바퀴 돌며 바다를 볼 수 있습니다.", None),
])
def test_claims_the_data_does_not_hold(real, lang, text, why):
    """밤 풍경, 바람을 막아 준다는 말, 버스 정류장은 자료에 없다."""
    cond = conditions(lang=lang, children=0, start=540, end=1080, now=0, day=date(2026, 12, 23), must=["udo-island"])
    assert objection(real, plan_facts(real, cond, make_plan(real, cond, {}).plan, lang), text, lang) == why


def test_night_views_where_the_lights_are_on(real):
    facts = Facts(day=date(2026, 12, 22), ids={"cheonjiyeon-waterfall"}, visit={"cheonjiyeon-waterfall": {1140, 1200}})
    assert not guard.wrong_light(real, facts, {"cheonjiyeon-waterfall"}, "천지연폭포에서 야경을 볼 수 있습니다.")
    facts.visit = {"cheonjiyeon-waterfall": {550, 600}}
    assert guard.wrong_light(real, facts, {"cheonjiyeon-waterfall"}, "천지연폭포에서 야경을 볼 수 있습니다.")


def test_a_stroller_at_every_stop(real):
    easy, hard = ([{"id": i, "kind": "place"} for i, p in real.places.items() if (p["stroller"] == "ok") == ok][:3] for ok in (True, False))
    say = "모든 장소에 유모차로 다닐 수 있습니다."
    assert guard.every_stop(real, Facts(plan={"stops": easy}), say) and not guard.every_stop(real, Facts(plan={"stops": easy + hard}), say)


def test_a_name_that_starts_like_a_linking_word(real):
    """문장 앞의 So를 떼면서 Soesokkak의 앞 글자까지 떼지 않는다."""
    assert guard.LINK.sub("", "Soesokkak Estuary is a deep inlet.") == "Soesokkak Estuary is a deep inlet."
    assert guard.LINK.sub("", "So, the market is next.") == "the market is next."
    assert guard.LINK.sub("", "所以，市场很近。") == "市场很近。"


@pytest.mark.parametrize(("lang", "sentence"), [("ko", "고성 고기국수집에서 고기국수를 드시면 흑돼지 맛을 느낄 수 있습니다."), ("ko", "고성 고기국수집은 지역 동부에 있습니다.")])
def test_a_taste_nobody_wrote_down(store, facts, lang, sentence):
    assert objection(store, facts, sentence, lang)
