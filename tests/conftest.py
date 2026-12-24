import os
from pathlib import Path

os.environ |= {"FORECAST_URL": "", "APP_TODAY": "2026-12-22", "APP_NOW": "12:40", "RATE_PER_MIN": "0"}  # 시험은 바깥과 이어지지 않고 같은 날 같은 시각에 돈다

import pytest
from helpers import FakeModel, Talk, conditions

from app.store import Store  # noqa: I001
from app.trip import make_plan


DATA = Path(__file__).parent / "data"  # 음식점과 이동시간을 고정해 둔 시험용 자료


@pytest.fixture(scope="session")
def store() -> Store:
    return Store(DATA)


@pytest.fixture(scope="session")
def real() -> Store:
    """서비스가 쓰는 자료 그대로."""
    return Store()


@pytest.fixture(scope="session")
def rainy_plan(store):
    """비 오는 날, 아이 둘, 동부. 섭지코지는 비를 맞는 야외지만 꼭 가고 싶다고 한 일정."""
    cond = conditions(weather="rain", must=["seopjikoji", "aqua-planet-jeju"])
    return cond, make_plan(store, cond, {}).plan


@pytest.fixture
def talk(store):
    """모델이 꺼진 채로 나누는 대화를 연다."""
    return lambda lang="ko": Talk(store, FakeModel(down=True), lang)
