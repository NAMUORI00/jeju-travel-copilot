"""모델이 찾은 취향. 글에 정말 있고, 원한다는 뜻으로 한 말일 때만 받는지 본다."""

import pytest
from helpers import FakeModel, Talk, conditions, texts

from app import understand


@pytest.mark.parametrize("text, words, tag, taken", [
    ("지느러미 달린 것들 구경하고 싶어", "지느러미 달린 것들", "animals", True),
    ("I want to stare at the waves all day", "stare at the waves", "sea", False),  # 규칙이 이미 읽은 말
    ("파릇파릇한 데서 숨 돌리고 싶어", "숲속 산책", "nature", False),  # 글에 없는 말
    ("북적이는 데는 싫어", "북적이는 데", "shopping", False),  # 싫다고 했다
    ("파릇파릇한 데서 숨 돌리고 싶어", "숨 돌리고", "healing", True),
    ("파릇파릇한 데서 숨 돌리고 싶어", "숨 돌리고", "없는갈래", False),
])
def test_a_wish_is_taken_only_when_it_was_said(store, text, words, tag, taken):
    cond = conditions()
    p = understand.by_rules(text, store, cond, None, "ko")
    before = list(p.likes)
    understand.merge(p, [{"words": words, "tag": tag}], store, cond, None)
    assert (tag in p.likes and tag not in before) is taken
    if tag in understand.INTERESTS and not taken and tag not in before:
        assert p.fixes == [{"words": words, "tag": tag}] or any(m.value == tag for m in p.mentions)


def test_the_model_adds_a_taste_to_what_the_rules_read(store):
    t = Talk(store, FakeModel(reads={"wishes": [{"words": "숨 돌리고", "tag": "healing"}]}))
    ev = t.say("서쪽에서 6시까지 파릇파릇한 데서 숨 돌리고 싶어")
    read = next(d for n, d in ev if n == "step" and d["name"] == "read" and d["state"] == "done")
    assert t.sess.cond.interests == ["healing"] and t.sess.cond.end == 1080 and t.sess.cond.regions == ["west"]
    assert read["with"] == "model" and read["fixes"] == []


def test_a_question_is_not_sent_to_the_model(store):
    asked = []

    class Spy(FakeModel):
        async def chat_json(self, model, messages, schema, limit=300):
            asked.append(messages[-1]["content"])
            return {"wishes": []}

    t = Talk(store, Spy())
    t.say("아쿠아플라넷 입장료 얼마야?")
    assert asked == [] and texts(t.say("고마워"))
