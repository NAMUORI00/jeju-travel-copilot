"""검산. 일부러 어긋나게 만든 일정을 잡아내는지 본다."""

import copy

import pytest
from helpers import conditions

from app.trip import make_plan
from app.verify import check


@pytest.fixture
def good(store):
    cond = conditions(weather="rain")
    return cond, copy.deepcopy(make_plan(store, cond, {}).plan)


def failed(store, cond, plan) -> list[str]:
    return [c["code"] for c in check(store, cond, plan) if not c["ok"]]


def test_a_good_plan_passes(store, good):
    assert failed(store, *good) == []


def test_visit_after_last_entry(store, good):
    cond, plan = good
    plan["stops"][-1] |= {"start": 1130, "end": 1190}
    plan["finish"]["t"] = 1200
    assert failed(store, cond, plan) == ["hours", "finish"]


def test_closed_day(store, good):
    cond, plan = good
    plan["day"] = "2026-12-21"  # 월요일
    plan["stops"][-1]["id"] = "jeju-haenyeo-museum"
    assert "hours" in failed(store, cond, plan)


def test_gap_shorter_than_the_drive(store, good):
    cond, plan = good
    plan["stops"][1]["start"] = plan["stops"][0]["end"] + 1
    assert "travel" in failed(store, cond, plan)


def test_open_air_place_in_the_rain(store, good):
    cond, plan = good
    plan["stops"][-1]["id"] = "seopjikoji"
    assert "weather" in failed(store, cond, plan)


def test_wrong_sum_and_blown_budget(store, good):
    cond, plan = good
    plan["totals"]["cost"] += 1000
    row = next(c for c in check(store, cond.model_copy(update={"budget": 1000}), plan) if c["code"] == "cost")
    assert [b["why"] for b in row["bad"]] == ["sum", "over"]


def test_same_place_twice(store, good):
    cond, plan = good
    plan["stops"].append(dict(plan["stops"][-1]))
    assert "repeat" in failed(store, cond, plan)


def test_steps_for_someone_who_cannot_walk_far(store, good):
    cond, plan = good
    plan["stops"][-1]["id"] = "seongsan-ilchulbong"
    tired = cond.model_copy(update={"easy_walk": True, "weather": "clear"})
    assert "walking" in failed(store, tired, plan)
    asked = tired.model_copy(update={"must": ["seongsan-ilchulbong"]})
    row = next(c for c in check(store, asked, plan) if c["code"] == "walking")
    assert row["ok"] and [n["id"] for n in row["note"]] == ["seongsan-ilchulbong"]  # 알고 부탁한 곳은 알려만 준다
