"""그날의 날씨를 한 낱말로 간추린다. 예보나 여행자가 말한 날씨를 다른 모듈이 같은 말로 다루게 한다."""

from __future__ import annotations

from .models import Conditions
from .store import Store


def main_region(store: Store, cond: Conditions) -> str:
    """하루의 날씨를 말할 때 기준으로 삼는 지역."""
    return cond.regions[0] if cond.regions else store.region_of(cond.start_place)


def daytime(cond: Conditions) -> range:
    return range(cond.start // 60, min(23, max(cond.start, cond.end - 1) // 60) + 1)


def source(store: Store, cond: Conditions) -> str:
    """날씨의 근거. said는 여행자가 말한 것, forecast는 예보, none은 예보를 받지 못한 날이다."""
    if cond.weather != "forecast":
        return "said"
    return "forecast" if (main_region(store, cond), cond.day) in store.forecast else "none"


def mood(store: Store, cond: Conditions) -> str:
    """clear, cloudy, rain, rain-pm, wind 가운데 하나. 예보가 없으면 맑은 날로 보고 짠다."""
    if cond.weather != "forecast":
        return cond.weather
    w, hours = store.sky("forecast", cond.day, main_region(store, cond)), daytime(cond)
    wet = [h for h in hours if w["rain"][h] >= store.rain_mm]
    if wet:
        return "rain-pm" if wet[0] >= 12 and wet[0] - hours[0] >= 2 else "rain"
    if any(w["wind"][h] >= store.wind_ms for h in hours):
        return "wind"
    return "cloudy" if "cloud" in w and sum(w["cloud"][h] for h in hours) / len(hours) >= 70 else "clear"


def report(store: Store, cond: Conditions) -> dict:
    """화면에 보일 날씨. 여행자가 말한 날씨에는 강수량 같은 숫자를 붙이지 않는다."""
    src, w = source(store, cond), store.sky(cond.weather, cond.day, main_region(store, cond))
    return {"id": mood(store, cond), "from": src, "rain": w["rain"], "wind": w["wind"], "temp": w["temp"]}
