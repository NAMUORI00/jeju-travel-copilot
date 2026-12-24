"""앱 안에서 주고받는 자료의 모양."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Lang = Literal["ko", "en", "zh"]
Pace = Literal["relaxed", "normal", "packed"]

INTERESTS = [
    "kids", "nature", "sea", "walk", "hiking", "history", "culture", "art", "media-art", "science",
    "animals", "plants", "food", "cafe", "shopping", "photo", "activity", "healing", "local-life",
]
AVOIDS = ["museum", "walk", "outdoor", "sea", "shopping", "activity", "hiking"]
FOODS = ["pork", "seafood", "noodle", "vegetarian", "chicken", "beef"]


class Conditions(BaseModel):
    """여행 조건. 화면의 조건 줄과 대화가 함께 고치는 하나뿐인 상태다."""

    lang: Lang = "ko"
    today: date  # 한국 날짜
    day: date  # 여행하는 날
    now: int = 760  # 일정을 짠 시각(자정부터 몇 분). 여행하는 날이 오늘일 때만 뜻이 있다
    start: int = 760
    end: int = 1080
    start_place: str = "jeju-city"
    finish: str | None = None  # 끝나고 돌아갈 곳. 없으면 마지막 방문지에서 끝난다
    regions: list[str] = Field(default_factory=list)  # 비어 있으면 섬 전체
    away: list[str] = Field(default_factory=list)  # 가지 않겠다고 한 지역. 음식점도 그쪽에서는 고르지 않는다
    adults: int = Field(1, ge=0, le=30)
    children: int = Field(0, ge=0, le=30)
    budget: int | None = Field(None, ge=0)
    thrifty: bool = False
    weather: str = "forecast"  # 예보를 따르거나(forecast), 여행자가 말한 날씨
    interests: list[str] = Field(default_factory=list)
    avoid: list[str] = Field(default_factory=list)
    indoor_only: bool = False
    easy_walk: bool = False
    pace: Pace = "normal"
    lunch: Literal["auto", "yes", "no"] = "auto"
    dinner: Literal["auto", "yes", "no"] = "auto"
    food: list[str] = Field(default_factory=list)
    food_at: dict[str, list[str]] = Field(default_factory=dict)  # 끼니를 밝혀 말한 음식. {"lunch": ["pork"]}
    black_pork: list[str] = Field(default_factory=list)  # 돼지고기 가운데서도 흑돼지라고 말한 끼니. 돈가스나 고기국수로는 답이 되지 않는다
    food_avoid: list[str] = Field(default_factory=list)
    meal_at: dict[str, int] = Field(default_factory=dict)  # 먹고 싶다고 한 시각. {"dinner": 1140}
    seat: dict[str, str] = Field(default_factory=dict)  # 꼭 갈 음식점을 넣을 끼니. {"r-dongmun-noodle": "dinner"}
    stay: dict[str, int] = Field(default_factory=dict)  # 머물고 싶다고 한 시간. {"aqua-planet-jeju": 60}
    order: list[tuple[str, str]] = Field(default_factory=list)  # (먼저, 나중). "*"는 다른 모든 곳, lunch와 dinner는 그 끼니다
    must: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    said: list[str] = Field(default_factory=list)  # 사용자가 직접 말하거나 고른 항목 이름


class ChatIn(BaseModel):
    session: str = Field(min_length=8, max_length=64)
    message: str = Field("", max_length=500)
    lang: Lang = "ko"
    patch: dict | None = None  # 화면에서 바꾼 조건
    known: bool = False  # 화면이 이 대화를 이어 왔는가. 서버를 다시 켜서 앞 일정을 잊었으면 그렇다고 알린다
    action: dict | None = None  # 일정표 단추: {"op": "add"|"remove"|"swap"|"undo", "id": 장소, "to": 바꿀 곳}
