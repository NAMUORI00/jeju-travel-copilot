"""검색. 이미 조건으로 읽은 말은 점수에 끼어들지 않고, 취향을 말한 낱말만 순서를 정하는가."""

import asyncio

import pytest

from app import search as module
from app.search import Search, _meaning, leftover, tokens


@pytest.fixture(scope="module")
def search(store):
    return Search(store, None)


def rank(search, text):
    rows, how = asyncio.run(search.rank(text, None))
    return [r["id"] for r in rows], how


@pytest.mark.parametrize("text", [
    "내일 부모님과 서귀포를 천천히 둘러보고 싶어. 어머니가 무릎이 안 좋으셔.",
    "오늘 비가 오는데 오후 5시까지 다녀올 수 있는 여행 코스를 추천해 줘.",
    "친구들이랑 서쪽을 저렴하게 알차게 돌고 싶어요",
    "Tomorrow with my parents in Seogwipo, slowly please. My mother has bad knees.",
    "Plan a relaxed day in the west until 6 pm for a couple.",
    "明天和父母慢慢逛西归浦。妈妈膝盖不好。",
])
def test_condition_words_do_not_score(search, text):
    assert rank(search, text)[1] == "none"


@pytest.mark.parametrize("text, first", [
    ("해녀 이야기 궁금해", "jeju-haenyeo-museum"),
    ("기차 타고 숲 도는 거 하고 싶어", "ecoland-theme-park"),
    ("어머니가 무릎이 안 좋으신데 녹차 마시고 쉬고 싶어 하세요", "osulloc-tea-museum"),
    ("my mum adores camellias", "camellia-hill"),
    ("想喝绿茶", "osulloc-tea-museum"),
])
def test_wish_leads(search, text, first):
    ids, how = rank(search, text)
    assert how == "lexical" and ids[0] == first


def test_a_cut_off_cache_is_made_again(store, monkeypatch, tmp_path):
    class Vectors:
        asked = 0

        async def embed(self, model, texts):
            self.asked += 1
            return [[1.0, 0.0]] * len(texts)

    monkeypatch.setattr(module, "CACHE", tmp_path)
    llm = Vectors()
    for n in (1, 1):  # 두 번째는 남겨 둔 것을 읽는다
        assert asyncio.run(Search(store, llm).load_vectors("m")) and llm.asked == n
    kept = next(tmp_path.glob("vectors-*.json"))
    kept.write_text(kept.read_text(encoding="utf-8")[:20], encoding="utf-8")  # 쓰다가 끊긴 파일
    assert asyncio.run(Search(store, llm).load_vectors("m")) and llm.asked == 2


def test_meaning_counts_less_when_nothing_stands_out():
    """어느 곳도 유난히 가깝지 않으면 뜻 점수를 가운데로 모아 순서를 흔들지 않는다."""
    flat = _meaning({"a": 0.41, "b": 0.40, "c": 0.39})
    clear = _meaning({"a": 0.80, "b": 0.30, "c": 0.28})
    assert max(flat.values()) - min(flat.values()) < 0.1 and clear["a"] - clear["c"] > 0.9
    assert _meaning({}) == {}


@pytest.mark.parametrize("text", [
    "아이 두 명과 제주 동부를 여행하고 있어. 오늘 비가 오는데 오후 5시까지 다녀올 수 있는 여행 코스를 추천해 줘.",
    "I'm traveling in eastern Jeju with two children. It's raining today. Can you suggest a course that gets us back by 5 pm?",
    "不想去，换一个吧",
])
def test_conditions_leave_nothing_to_search(text):
    assert tokens(leftover(text)) == []


def test_words_of_a_wish_stay():
    assert "사건" in tokens(leftover("4.3 사건 공부하고 싶습니다"))
    assert "海" in tokens(leftover("三个朋友想在西部看海，到晚上8点"))
