"""실행: uv run python -m app [--port 8064] [--ollama http://127.0.0.1:11434] [--model qwen3:4b-instruct] """

from __future__ import annotations

import argparse
import os
from pathlib import Path

import uvicorn


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m app", description="제주 AI 여행 비서")
    ap.add_argument("--port", type=int, default=8064)
    ap.add_argument("--host", default="127.0.0.1", help="다른 기기에서 열려면 0.0.0.0")
    ap.add_argument("--ollama", help="Ollama 주소")
    ap.add_argument("--model", help="대화에 쓸 모델 이름")
    args = ap.parse_args()
    if args.ollama:
        os.environ["OLLAMA_URL"] = args.ollama
    if args.model:
        os.environ["LLM_MODEL"] = args.model
    root = str(Path(__file__).resolve().parent.parent)  # 어느 폴더에서 실행해도 app을 찾게 한다
    uvicorn.run("app.main:app", app_dir=root, host=args.host, port=args.port, log_level="warning", timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
