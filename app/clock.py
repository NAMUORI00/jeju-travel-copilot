"""시각은 모두 '자정부터 몇 분'인 정수로 다룬다."""

from __future__ import annotations

import math
from datetime import date

GRID = 5  # 일정표의 최소 눈금(분)

# 음력 명절. 휴관일 판정에만 쓴다.
LUNAR = {
    "seollal": {2026: date(2026, 2, 17), 2027: date(2027, 2, 7), 2028: date(2028, 1, 27)},
    "chuseok": {2026: date(2026, 9, 25), 2027: date(2027, 9, 15), 2028: date(2028, 10, 3)},
}


# 관공서 공휴일(우주항공청 2027년 월력요항). 쉬는 요일이 공휴일과 겹칠 때 언제 쉬는지 정하는 데 쓴다.
HOLIDAYS = {
    "2026-12-25", "2027-01-01", "2027-02-06", "2027-02-07", "2027-02-08", "2027-02-09", "2027-03-01", "2027-05-01", "2027-05-03", "2027-05-05", "2027-05-13",
    "2027-06-06", "2027-07-17", "2027-07-19", "2027-08-15", "2027-08-16", "2027-09-14", "2027-09-15", "2027-09-16", "2027-10-03", "2027-10-04", "2027-10-09", "2027-10-11", "2027-12-25", "2027-12-27",
}


def is_holiday(day: date) -> bool:
    return day.isoformat() in HOLIDAYS


def to_min(text: str) -> int:
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def hhmm(t: int) -> str:
    return f"{t // 60:02d}:{t % 60:02d}"


def ceil_grid(t: float, grid: int = GRID) -> int:
    return int(math.ceil(t / grid) * grid)


def nth_weekday(day: date) -> int:
    """그 달의 몇 번째 해당 요일인가."""
    return (day.day - 1) // 7 + 1


def is_lunar_holiday(day: date, name: str) -> bool:
    """설날, 추석 당일인가."""
    base = LUNAR[name].get(day.year)
    return bool(base) and day == base


def sun_times(day: date, lat: float = 33.38, lng: float = 126.55) -> tuple[int, int]:
    """일출과 일몰(한국 시각, 분). NOAA 간이식이며 오차는 몇 분 안쪽이다."""
    n = day.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1 + 0.5)
    eqtime = 229.18 * (
        0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
        - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g)
    )
    decl = (
        0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
        + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g)
    )
    la = math.radians(lat)
    ha = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(decl)) - math.tan(la) * math.tan(decl)))
    noon = 720 - 4 * lng - eqtime + 9 * 60
    return round(noon - 4 * ha), round(noon + 4 * ha)

