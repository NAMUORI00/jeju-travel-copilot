"""이름은 대지 않고 '폭포 하나 더'처럼 어떤 곳인지만 말해 넣거나 바꾸는 부탁."""

import pytest
from helpers import FakeModel, Talk

FIRST = {"ko": "내일 부모님과 서귀포를 천천히 둘러보고 싶어. 저녁 7시까지", "en": "Tomorrow in Seogwipo with my parents until 7 pm", "zh": "明天和父母逛西归浦，到晚上7点"}


def started(store, lang):
    talk = Talk(store, FakeModel(down=True), lang)
    talk.say(FIRST[lang])
    return talk, set(talk.stops)


@pytest.mark.parametrize(
    ("lang", "text", "kind"),
    [
        ("ko", "폭포 하나 더 넣어 줘", "waterfall"), ("ko", "카페 하나 추가해 줘", "cafe"), ("ko", "미술관 한 곳 더 가고 싶어", "gallery"), ("ko", "오름도 하나 넣어 줘", "oreum"), ("ko", "수족관 말고 폭포 하나 더 넣어 줘", "waterfall"),
        ("en", "Add one more waterfall", "waterfall"), ("en", "Can we fit in a beach?", "beach"), ("en", "add a cafe", "cafe"), ("zh", "再加一个瀑布", "waterfall"), ("zh", "想再去一个咖啡馆", "cafe"),
    ],
)
def test_a_place_of_that_kind_is_added(store, lang, text, kind):
    talk, had = started(store, lang)
    talk.say(text)
    assert (set(talk.stops) - had) & set(store.of_kind(kind))
    assert not talk.sess.plan["unmet"]
    assert all(c["ok"] for c in talk.sess.plan["checks"])


@pytest.mark.parametrize(("lang", "text"), [("ko", "왈종미술관을 폭포로 바꿔 줘"), ("en", "swap Walart Museum for a waterfall"), ("zh", "把曰钟美术馆换成瀑布")])
def test_swapping_for_a_kind(store, lang, text):
    talk, had = started(store, lang)
    assert "walart-museum" in had
    talk.say(text)
    assert "walart-museum" not in talk.stops
    assert (set(talk.stops) - had) & set(store.of_kind("waterfall"))


@pytest.mark.parametrize(("lang", "text", "kind"), [("ko", "폭포 하나 더 넣지 마", "waterfall"), ("en", "don't add another museum", "museum"), ("zh", "别再加瀑布了", "waterfall")])
def test_a_refusal_adds_none_of_that_kind(store, lang, text, kind):
    talk, had = started(store, lang)
    talk.say(text)
    assert not (set(talk.stops) - had) & set(store.of_kind(kind))


def test_nothing_left_of_that_kind(store):
    talk, had = started(store, "ko")
    talk.sess.cond = talk.sess.cond.model_copy(update={"exclude": [i for i in store.of_kind("waterfall") if i not in had]})
    said = [d["text"] for name, d in talk.say("폭포 하나 더 넣어 줘") if name == "say"]
    assert set(talk.stops) == had
    assert "더 찾지 못했습니다" in said[0]
