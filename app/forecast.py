"""기상 예보(Open-Meteo). 지역마다 시간별 강수량, 바람, 기온을 받아 자료(Store)에 둔다. 받지 못하면 앞서 받은 것을 쓰고, 오래되면 버린다."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import date

import httpx

from .config import FORECAST_KEY, FORECAST_URL
from .store import REGIONS, Store

log = logging.getLogger("uvicorn.error")
EVERY, AGAIN, STALE = 1800, 120, 6 * 3600  # 새로 받는 간격, 실패했을 때 다시 받는 간격, 버리는 나이(초)


def parse(rows: list[dict] | dict) -> dict[tuple[str, date], dict]:
    """응답을 (지역, 날짜)마다 24시간씩 나눈다. 빈칸이 있는 날은 버린다."""
    out = {}
    for region, row in zip(REGIONS, rows if isinstance(rows, list) else [rows], strict=True):
        h = row["hourly"]
        for i in range(0, len(h["time"]) - 23, 24):
            day = {k: h[name][i : i + 24] for k, name in (("rain", "precipitation"), ("wind", "wind_speed_10m"), ("temp", "temperature_2m"), ("cloud", "cloud_cover"))}
            if h["time"][i].endswith("T00:00") and all(x is not None for xs in day.values() for x in xs):
                out[region, date.fromisoformat(h["time"][i][:10])] = day
    return out


async def fetch(store: Store) -> dict[tuple[str, date], dict]:
    hubs = [store.hubs[r["hub"]] for r in REGIONS.values()]
    params = {
        "latitude": ",".join(str(h["lat"]) for h in hubs), "longitude": ",".join(str(h["lng"]) for h in hubs),
        "hourly": "precipitation,wind_speed_10m,temperature_2m,cloud_cover", "wind_speed_unit": "ms", "timezone": "Asia/Seoul", "forecast_days": 16,
    }
    if FORECAST_KEY:
        params["apikey"] = FORECAST_KEY
    async with httpx.AsyncClient(timeout=10) as http:
        r = await http.get(FORECAST_URL, params=params)
        r.raise_for_status()
        return parse(r.json())


async def keep_fresh(store: Store) -> None:
    """서버가 켜져 있는 동안 예보를 새로 받아 둔다."""
    while FORECAST_URL:
        wait = EVERY
        try:
            store.forecast, store.forecast_at = await fetch(store), time.time()
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
            log.warning("예보를 받지 못했습니다: %s", type(e).__name__)  # 주소에 열쇠가 들어 있을 수 있어 까닭만 적는다
            wait = AGAIN
            if time.time() - store.forecast_at > STALE:
                store.forecast = {}
        await asyncio.sleep(wait)
