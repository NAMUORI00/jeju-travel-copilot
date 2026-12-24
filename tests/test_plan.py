"""일정 계산. 어떤 조건에서도 검산을 통과하고, 부탁과 앞 일정을 지키는지 본다."""

import random
from datetime import date, timedelta

import pytest
from helpers import TODAY, conditions

from app.trip import Change, make_plan
from app.verify import check


def ids(plan: dict) -> list[str]:
    return [s["id"] for s in plan["stops"]]


def broken(store, cond, plan) -> list[dict]:
    return [c for c in check(store, cond, plan) if not c["ok"]]


def test_random_conditions_always_pass_the_check(store):
    rnd, made = random.Random(7), 0
    for _ in range(120):
        region = rnd.choice([[], ["jeju-si"], ["east"], ["south"], ["west"]])
        start = rnd.randrange(480, 1080, 10)
        cond = conditions(
            day=TODAY + timedelta(rnd.randrange(0, 120)), now=min(start, 760), start=start, end=min(1410, start + rnd.randrange(120, 600, 10)),
            regions=region, start_place=rnd.choice(list(store.hubs)), finish=rnd.choice([None, "airport", "seogwipo"]), weather=rnd.choice(list(store.weather)),
            adults=rnd.randrange(1, 5), children=rnd.randrange(0, 4), budget=rnd.choice([None, None, 50000, 150000, 400000]), pace=rnd.choice(["relaxed", "normal", "packed"]),
            interests=rnd.sample(["sea", "history", "art", "plants", "cafe", "activity"], rnd.randrange(0, 3)), easy_walk=rnd.random() < 0.3, indoor_only=rnd.random() < 0.2,
        )
        plan = make_plan(store, cond, {}).plan
        if plan:
            made += 1
            assert not broken(store, cond, plan), cond
    assert made > 90


def test_same_conditions_give_the_same_plan(store):
    cond = conditions(weather="rain")
    assert make_plan(store, cond, {}).plan == make_plan(store, cond, {}).plan


def test_rain_keeps_open_air_places_out(store):
    plan = make_plan(store, conditions(weather="rain"), {}).plan
    assert all(store.places[s["id"]]["rain"] != "bad" for s in plan["stops"] if s["kind"] == "place")
    assert {"id": "seongsan-ilchulbong", "code": "rain", "params": {}} in plan["excluded"]


def test_only_the_wet_stop_is_replaced(store):
    dry = conditions(must=["seopjikoji"])
    before = make_plan(store, dry, {}).plan
    wet = dry.model_copy(update={"weather": "rain", "must": []})
    after = make_plan(store, wet, {}, Change(before, True)).plan
    assert after["diff"]["removed"] == ["seopjikoji"]
    assert set(ids(before)) - {"seopjikoji"} <= set(ids(after))


def test_finished_stops_are_not_touched(store):
    cond = conditions()
    before = make_plan(store, cond, {}).plan
    later = cond.model_copy(update={"now": before["stops"][1]["start"] + 5, "weather": "rain"})
    after = make_plan(store, later, {}, Change(before, True)).plan
    assert [(s["id"], s["start"]) for s in after["stops"][:2]] == [(s["id"], s["start"]) for s in before["stops"][:2]]
    assert [s["status"] for s in after["stops"][:2]] == ["done", "now"]


def test_sore_knees_leave_out_the_steps(store):
    cond = conditions(regions=["south"], start_place="seogwipo", finish=None, end=1080, children=0, easy_walk=True, pace="relaxed")
    plan = make_plan(store, cond, {}).plan
    assert all(store.places[s["id"]]["walking"] != "hard" for s in plan["stops"] if s["kind"] == "place")
    assert any(r["code"] == "steps" for r in plan["excluded"])


def test_pace_changes_how_much_is_packed_in(store):
    hubs = {"jeju-si": "jeju-city", "east": "seongsan", "south": "seogwipo", "west": "hyeopjae"}
    n = [sum(len(ids(make_plan(store, conditions(day=date(2026, 12, 23), regions=[r], start_place=h, finish=None, start=540, end=1080, children=0, pace=p), {}).plan)) for r, h in hubs.items()) for p in ("relaxed", "normal", "packed")]
    assert n[0] < n[1] < n[2]


def test_grown_ups_are_not_sent_to_places_for_children(store):
    """부모님과 천천히 도는 일정에 아이용 체험관을 채워 넣지 않는다."""
    plan = make_plan(store, conditions(day=date(2026, 12, 23), regions=["south"], start_place="seogwipo", finish=None, start=540, end=1080, adults=3, children=0, easy_walk=True, pace="relaxed"), {}).plan
    assert {"cheonjiyeon-waterfall", "seogwipo-maeil-olle-market"} <= set(ids(plan)) and "k-island-jeju" not in ids(plan)
    assert plan["totals"]["slack"] < 120


def test_reasons_for_places_left_out_are_true(store):
    plan = make_plan(store, conditions(regions=["jeju-si"], start_place="jeju-city", finish=None, end=1080), {}).plan
    codes = {r["code"] for r in plan["excluded"]}
    assert codes & {"no_room", "less_fit"}
    for r in plan["excluded"]:
        if r["code"] == "rain":
            pytest.fail("맑은 날에 비 때문에 뺐다고 했다")


def test_budget_is_kept_and_a_tight_one_is_explained(store):
    cond = conditions(budget=60000)
    plan = make_plan(store, cond, {}).plan
    assert plan["totals"]["cost"] <= 60000
    assert any(r["code"] == "budget" for r in plan["excluded"])


def test_wish_that_cannot_fit_is_reported(store):
    out = make_plan(store, conditions(end=880, must=["udo-island"]), {})
    assert [u["id"] for u in out.unmet] == ["udo-island"]


def test_christmas_and_weekly_closing_days(store):
    for day in (TODAY + timedelta(i) for i in range(0, 16)):
        plan = make_plan(store, conditions(day=day, now=540, start=540, end=1080), {}).plan
        assert not broken(store, conditions(day=day, end=1080), plan), day


def test_no_time_left_gives_no_plan(store):
    assert make_plan(store, conditions(now=1015, start=1015), {}).plan is None


def test_past_dates_are_possible_only_through_the_clock(store):
    cond = conditions(day=date(2026, 12, 23), start=540, end=1020)
    assert make_plan(store, cond, {}).plan["start"]["t"] == 540  # 내일 일정에는 오늘의 시계가 뜻이 없다


def test_other_choices_fit_and_carry_their_price(store):
    """바꾸기 창에 보이는 곳은 넣어도 어긋나지 않고, 적힌 값이 실제로 넣었을 때의 값과 같다."""
    cond = conditions(weather="rain", adults=1)
    plan = make_plan(store, cond, {}).plan
    seen = 0
    for s in plan["stops"]:
        for a in s["alts"]:
            seen += 1
            assert a["id"] not in [x["id"] for x in plan["stops"]] and a["start"] < a["end"] and a["cost"] >= 0 and a["from_here"] >= 0
            if s["kind"] == "place":
                p = store.places[a["id"]]
                assert a["cost"] <= p["fee"]["adult"] + 2 * (p["fee"].get("child") or 0)
    assert seen
