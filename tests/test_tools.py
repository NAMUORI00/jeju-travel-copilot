"""사진과 글꼴 내려받기. 컴퓨터 안에 띄운 작은 서버에서만 받는다."""

import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


class Photos(BaseHTTPRequestHandler):
    busy = 1  # 처음 한 번은 바쁘다고 답한다
    drop = 1  # 처음 한 번은 보내다 만다
    asked = 0

    def do_GET(self):
        Photos.asked += 1
        if self.path == "/busy.jpg" and Photos.busy:
            Photos.busy -= 1
            self.send_response(429)
            self.send_header("Retry-After", "Wed, 23 Dec 2026 07:28:00 GMT")  # 초가 아니라 날짜로 답하는 서버도 있다
            self.end_headers()
            return
        if self.path == "/cut.jpg" and Photos.drop:
            Photos.drop -= 1
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", "999")
            self.end_headers()
            self.wfile.write(b"pho")
            return
        if self.path == "/gone.jpg":
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html" if self.path == "/page.jpg" else "font/woff2" if self.path == "/font.woff2" else "image/jpeg")
        self.end_headers()
        self.wfile.write(b"" if self.path == "/empty.jpg" else b"photo" + self.path.encode())

    def log_message(self, *args): ...


@pytest.fixture
def tool(tmp_path, monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), Photos)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{server.server_port}"
    spec = importlib.util.spec_from_file_location("fetch_photos", ROOT / "tools" / "fetch_photos.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    monkeypatch.setattr(mod, "OUT", tmp_path / "data" / "photos")
    monkeypatch.setattr(mod, "FONT", tmp_path / "data" / "fonts" / "title.woff2")
    monkeypatch.setattr(mod, "FONT_URL", f"{at}/font.woff2")
    (tmp_path / "data").mkdir()
    Photos.busy, Photos.drop, Photos.asked = 1, 1, 0
    names = {"one": ("a.JPG", "a.JPG"), "two": ("busy.jpg", "b.png"), "three": ("gone.jpg", "page.jpg"), "four": ("cut.jpg", "empty.jpg")}
    (tmp_path / "data" / "photos.json").write_text(json.dumps({k: {"small": f"{at}/{s}", "large": f"{at}/{l}"} for k, (s, l) in names.items()}), encoding="utf-8")
    yield mod
    server.shutdown()


def test_photos_are_saved_once(tool, capsys):
    tool.main(["--yes"])
    saved = {p.name: p.read_bytes() for p in tool.OUT.iterdir()}
    # 없는 사진, 사진이 아닌 것, 빈 파일은 남기지 않고, 보내다 만 사진은 다시 받는다
    assert saved == {"one-large.jpg": b"photo/a.JPG", "two-small.jpg": b"photo/busy.jpg", "two-large.png": b"photo/b.png", "four-small.jpg": b"photo/cut.jpg"}
    assert tool.FONT.read_bytes() == b"photo/font.woff2"
    assert "받지 못한 파일 3개" in capsys.readouterr().out
    tool.main(["--yes"])
    assert "받을 파일 3 개" in capsys.readouterr().out  # 받은 것은 다시 받지 않는다


@pytest.mark.parametrize("answer", ["", "n", None])
def test_nothing_is_fetched_without_a_yes(tool, monkeypatch, answer):
    def ask(_):
        if answer is None:
            raise EOFError
        return answer

    monkeypatch.setattr("builtins.input", ask)
    tool.main([])
    assert not tool.OUT.exists() and not tool.FONT.exists() and Photos.asked == 0


def test_help_fetches_nothing(tool):
    with pytest.raises(SystemExit):
        tool.main(["--help"])
    assert not tool.OUT.exists() and not tool.FONT.exists() and Photos.asked == 0


def test_downloaded_photos_come_first(tmp_path, monkeypatch):
    from app import store as mod

    monkeypatch.setattr(mod, "PHOTOS", tmp_path)
    before = mod.Store().photos["aqua-planet-jeju"]
    name = mod.photo_file("aqua-planet-jeju", before, "small")
    (tmp_path / name).write_bytes(b"jpg")
    after = mod.Store().photos["aqua-planet-jeju"]
    assert before["small"].startswith("http") and after["small"] == f"/photos/{name}"
