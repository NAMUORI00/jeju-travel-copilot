"""예보를 읽고 일정에 쓰는지 본다."""

from datetime import date

import pytest
from helpers import TODAY, Talk, conditions, texts

from app.forecast import parse
from app.sky import mood, report, source
from app.store import REGIONS
from app.trip import make_plan


def day(rain=0.0, wind=4.0, cloud=20, since=0):
    return {"rain": [rain if h >= since else 0.0 for h in range(24)], "wind": [wind] * 24, "temp": [9.0] * 24, "cloud": [cloud] * 24}


@pytest.fixture
def cast(store):
    def _cast(**kw):
        store.forecast = {(r, TODAY): day(**kw) for r in REGIONS}
        return store
    yield _cast
    store.forecast = {}


def test_reading_the_answer():
    hours = [f"2026-12-22T{h:02d}:00" for h in range(24)] + [f"2026-12-23T{h:02d}:00" for h in range(24)]
    row = {"hourly": {"time": hours, "precipitation": [0.2] * 48, "wind_speed_10m": [3.0] * 48, "temperature_2m": [8.0] * 48, "cloud_cover": [50] * 47 + [None]}}
    out = parse([row] * 4)
    assert {k[1] for k in out} == {date(2026, 12, 22)} and len(out) == 4  # 빈칸이 있는 날은 쓰지 않는다


@pytest.mark.parametrize("kw, word", [({}, "clear"), ({"cloud": 90}, "cloudy"), ({"rain": 2.0}, "rain"), ({"rain": 2.0, "since": 15}, "rain-pm"), ({"wind": 16.0}, "wind")])
def test_one_word_for_the_day(cast, kw, word):
    s = cast(**kw)
    assert mood(s, conditions()) == word and source(s, conditions()) == "forecast"


def test_rain_in_the_forecast_keeps_the_trip_dry(cast):
    s = cast(rain=3.0)
    plan = make_plan(s, conditions(), {}).plan
    assert all(s.places[x["id"]]["rain"] != "bad" for x in plan["stops"] if x["kind"] == "place")
    assert all(x["weather"]["temp"] == 9 for x in plan["stops"])


def test_the_traveler_knows_better(cast):
    s = cast(rain=0.0)
    said = conditions(weather="rain")
    assert mood(s, said) == "rain" and report(s, said)["from"] == "said" and report(s, said)["temp"]


def test_asking_about_the_sky(cast):
    t = Talk(cast(rain=2.0, since=15))
    t.say("동쪽에서 6시까지")
    assert "오후부터 비" in " ".join(texts(t.say("오늘 날씨 어때?")))


def test_no_forecast_is_said_so(store):
    t = Talk(store)
    t.say("동쪽에서 6시까지")
    assert "확인할 수 없습니다" in " ".join(texts(t.say("오늘 날씨 어때?")))
