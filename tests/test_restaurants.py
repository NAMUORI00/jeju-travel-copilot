"""음식점 자료와, 그 자료로 짠 일정을 본다."""

from datetime import timedelta

import pytest
from helpers import TODAY, conditions

from app.clock import to_min
from app.store import REGIONS, Store
from app.trip import make_plan
from app.understand import by_rules
from app.verify import check


def test_every_restaurant_is_complete(real):
    assert len(real.restaurants) >= 30 and {r["region"] for r in real.restaurants.values()} == set(REGIONS)
    for rid, r in real.restaurants.items():
        assert all(r[k] for k in ("ko", "en", "zh", "address_ko", "phone", "source", "checked", "minutes")), rid
        assert set(r["menu"]) == {"ko", "en", "zh"} and 5000 <= r["adult"] <= 40000 and 33.1 < r["lat"] < 33.6 and 126.1 < r["lng"] < 127, rid
        assert to_min(r["open"]) < to_min(r["close"]) and set(r["closed_weekdays"]) <= set(range(1, 8)), rid
        assert "?" not in r["ko"] and rid in real._ix, rid


def test_hours_that_change_by_the_day(real):
    saturday = TODAY + timedelta(4)
    assert saturday.isoweekday() == 6
    assert max(w[2] for w in real.open_windows("r-jeongseong-jejuguk", saturday)) == 900
    assert real.open_windows("r-doldam-kalguksu-sehwa", TODAY + timedelta(5)) == []  # 쉰다는 말이 엇갈리는 일요일


@pytest.mark.parametrize("region", list(REGIONS))
@pytest.mark.parametrize("kids", [0, 2])
def test_plans_hold_all_week(real, region, kids):
    for d in range(7):
        cond = conditions(day=TODAY + timedelta(d), regions=[region], children=kids, start=600, end=1200, lunch="yes", dinner="yes")
        plan = make_plan(real, cond, {}).plan
        assert plan and all(c["ok"] for c in check(real, cond, plan)), (region, d)
        assert sum(s["kind"] == "meal" for s in plan["stops"]) == 2, (region, d)


@pytest.mark.parametrize("said, lang", [("밥집만 바꿔 줘", "ko"), ("식당은 다른 데로", "ko"), ("change the restaurant", "en"), ("换一家餐厅", "zh")])
def test_any_restaurant_can_be_changed(real, said, lang):
    """어느 가게가 들어 있어도 이름 대신 부른 말로 바꿀 수 있다."""
    for rid in real.restaurants:
        plan = {"stops": [{"id": rid, "start": 780, "end": 825, "kind": "meal", "meal": "lunch", "status": "todo"}]}
        p = by_rules(said, real, conditions(lang=lang), plan, lang)
        assert [(e["op"], e["id"]) for e in p.edits] == [("swap", rid)], (rid, p.edits)


def test_short_names(real):
    plan = {"stops": [{"id": "r-hyeopjae-suudong", "start": 780, "end": 825, "kind": "meal", "meal": "lunch", "status": "todo"}]}
    for said in ("수우동은 빼 줘", "협재수우동 빼 줘", "돈가스 정식집 빼 줘"):
        assert by_rules(said, real, conditions(), plan, "ko").edits[0]["id"] == "r-hyeopjae-suudong"
