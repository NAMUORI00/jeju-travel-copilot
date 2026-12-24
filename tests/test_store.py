"""자료. 쉬는 날, 여는 시간, 이름 찾기가 맞는지 본다."""

from datetime import date

import pytest

from app.config import DATA


@pytest.mark.parametrize("pid, day, code", [
    ("jeju-museum-of-art", "2027-02-01", "closed_weekday"),  # 매주 월요일
    ("jeju-museum-of-art", "2027-02-08", None),  # 설 연휴 월요일에는 연다
    ("jeju-museum-of-art", "2027-02-10", "closed_weekday"),  # 대신 연휴 뒤 첫 비공휴일에 쉰다
    ("jeju-museum-of-art", "2027-02-07", "closed_holiday"),  # 설날
    ("jeju-national-museum", "2027-10-04", "closed_weekday"),  # 안내가 엇갈려 두 날 모두 피한다
    ("jeju-national-museum", "2027-10-05", "closed_weekday"),
    ("nexon-museum", "2027-10-05", None),
    ("podo-museum", "2027-02-09", None),  # 화요일이 공휴일이면 연다
    ("podo-museum", "2026-12-23", "closed_now"),  # 전시를 바꾸는 동안
    ("seongsan-ilchulbong", "2027-01-04", "closed_monthly"),  # 매월 첫째 월요일
    ("seongsan-ilchulbong", "2027-10-05", "closed_weekday"),
    ("jeju-aerospace-museum", "2027-01-18", "closed_monthly"),
])
def test_closing_days(store, pid, day, code):
    assert store.closed_reason(store.places[pid], date.fromisoformat(day)) == code


def test_places_that_need_daylight_close_at_sunset(store):
    (_, last, close), = store.open_windows("seopjikoji", date(2026, 12, 22))
    assert 1040 < close < 1060 and last <= close  # 동짓날 일몰은 17시 30분 안팎


def test_every_place_is_complete(store):
    for p in store.places.values():
        assert p["region"] in ("jeju-si", "east", "south", "west"), p["id"]
        assert 33.1 < p["lat"] < 33.6 and 126.1 < p["lng"] < 127.0, p["id"]
        assert all(p["name"][k] and p["summary"][k] for k in ("ko", "en", "zh")), p["id"]
        assert p["id"] in store.photos, p["id"]


def test_travel_table_covers_every_pair(store):
    ids = [*store.places, *store.restaurants, *store.hubs]
    assert store.nodes == set(ids)
    assert all(0 < store.minutes(a, b) < 150 for a in ids for b in ids if a != b)
    assert store.minutes("airport", "seongsan") > store.minutes("airport", "jeju-city")


def test_data_files_are_all_used(store):
    names = {p.name for p in DATA.glob("*.json")}
    assert names == {"places.json", "examples.json", "hubs.json", "restaurants.json", "weather.json", "travel.json", "legs.json", "map.json", "absent.json", "photos.json"}
