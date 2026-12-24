"""사진과 제목 글꼴을 data/에 내려받는다. 본문 글꼴은 그대로 구글 글꼴 주소에서 불러온다.

    uv run python tools/fetch_photos.py

받을 곳과 장수를 보여 주고 물어본 뒤에 받는다. 이미 받은 것은 건너뛴다.
사진의 저작자와 이용 조건은 data/photos.json에 있고, 제목 글꼴(제주고딕)은 SIL OFL 1.1이다.
"""

from __future__ import annotations

import argparse
import http.client
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import FONT, FONT_URL  # noqa: E402
from app.store import photo_file  # noqa: E402

OUT = ROOT / "data" / "photos"
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; photo-fetch/1.0)"}
WAITS = (5, 20, 60)  # 서버가 바쁘다고 할 때 쉬는 초


def fetch(url: str) -> bytes:
    """파일 하나. 서버가 바쁘면 쉬었다가 세 번까지, 연결이 끊기면 한 번 더 받아 본다."""
    dropped = False
    for turn in range(len(WAITS) + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30) as r:
                if not r.headers.get_content_type().startswith(("image/", "font/")):
                    raise ValueError(f"사진이나 글꼴이 아님: {r.headers.get_content_type()}")
                body = r.read()
            if not body:
                raise ValueError("빈 파일")
            return body
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            asked = e.headers.get("Retry-After") or ""
            wait = min(int(asked), 120) if asked.isdigit() else WAITS[min(turn, len(WAITS) - 1)]
        except (OSError, http.client.HTTPException):
            if dropped:
                raise
            dropped, wait = True, WAITS[0]
        if turn < len(WAITS):
            time.sleep(wait)
    raise TimeoutError("서버가 계속 바쁨")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="사진과 제목 글꼴을 data/에 내려받는다.")
    ap.add_argument("--yes", action="store_true", help="묻지 않고 바로 받는다")
    args = ap.parse_args(argv)
    photos = json.loads((ROOT / "data" / "photos.json").read_text(encoding="utf-8"))
    todo = {OUT / photo_file(pid, p, size): p[size] for pid, p in photos.items() for size in ("small", "large")} | {FONT: FONT_URL}
    todo = {path: url for path, url in todo.items() if not path.exists()}
    print("받을 파일", len(todo), "개:", ", ".join(f"{host} {n}개" for host, n in Counter(urlsplit(u).hostname for u in todo.values()).items()) or "없음")
    if not todo or not args.yes and not agreed():
        return
    total, failed = 0, []
    for i, (path, url) in enumerate(todo.items(), 1):
        name = path.name
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            body = fetch(url)
        except (OSError, ValueError, http.client.HTTPException) as e:
            failed.append(name)
            print(f"{i}/{len(todo)} {name} 받지 못함: {e}")
            continue
        tmp = path.with_name(f"{name}.part")
        tmp.write_bytes(body)
        tmp.replace(path)
        total += len(body)
        print(f"{i}/{len(todo)} {name} {len(body) // 1024}KB")
        time.sleep(1)
    print(f"끝. {total / 1e6:.1f}MB, 받지 못한 파일 {len(failed)}개")


def agreed() -> bool:
    try:
        return input("내려받을까요? (y/N) ").strip().lower() in ("y", "yes", "네", "예")
    except EOFError:  # 물어볼 사람이 없는 자리에서는 받지 않는다
        print("\n받지 않았습니다. 바로 받으려면 --yes를 붙이세요.")
        return False


if __name__ == "__main__":
    main()
