"""환경 변수로 바꿀 수 있는 설정."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FONT = DATA / "fonts" / "jeju-gothic.woff2"  # 제목 글꼴. 받아 두지 않았으면 아래 주소의 것을 쓴다
FONT_URL = "https://cdn.jsdelivr.net/npm/@noonnu/jeju-gothic@0.1.0/fonts/jeju-gothic-400.woff2"
PHOTOS = DATA / "photos"  # tools/fetch_photos.py로 내려받은 사진
CACHE = ROOT / ".cache"
STATIC = Path(__file__).resolve().parent / "static"

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
# qwen3:4b 태그는 생각 과정을 끌 수 없는 thinking 판이라 instruct 판을 쓴다
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3:4b-instruct")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "qwen3-embedding:0.6b")
NUM_CTX = int(os.environ.get("NUM_CTX", "8192"))
TODAY = os.environ.get("APP_TODAY", "")  # 시험할 때 오늘 날짜를 고정한다(예: 2026-12-22). 비워 두면 한국 날짜를 쓴다
NOW = os.environ.get("APP_NOW", "")  # 시험할 때 지금 시각을 고정한다(예: 12:40)
# 예보. 상업용으로 열 때는 Open-Meteo의 유료 주소와 열쇠를 넣는다. 주소를 비우면 예보를 받지 않는다
FORECAST_URL = os.environ.get("FORECAST_URL", "https://api.open-meteo.com/v1/forecast")
FORECAST_KEY = os.environ.get("FORECAST_KEY", "")
# 모델이 이 시간(초) 안에 답하지 않으면 말은 규칙으로 읽고 답은 정해 둔 문장으로 쓴다
READ_WAIT = float(os.environ.get("READ_WAIT", "12"))
WRITE_WAIT = float(os.environ.get("WRITE_WAIT", "40"))
RETRY_WITHIN = float(os.environ.get("RETRY_WITHIN", "8"))  # 모델의 문장이 모두 막혔을 때, 여기까지 걸린 시간이 이보다 짧으면 한 번 더 쓰게 한다
LLM_PARALLEL = int(os.environ.get("LLM_PARALLEL", "2"))  # 한꺼번에 모델에 묻는 수. Ollama의 OLLAMA_NUM_PARALLEL과 맞춘다
SEAT_WAIT = float(os.environ.get("SEAT_WAIT", "6"))  # 모델에 물을 차례를 기다리는 시간(초)
# 접속 관리
MAX_SESSIONS = int(os.environ.get("MAX_SESSIONS", "5000"))
SESSION_HOURS = float(os.environ.get("SESSION_HOURS", "12"))  # 말이 없는 대화를 지우기까지의 시간
RATE_PER_MIN = int(os.environ.get("RATE_PER_MIN", "60"))  # 한 주소에서 1분에 보낼 수 있는 말의 수. 0이면 세지 않는다
