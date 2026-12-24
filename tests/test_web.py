"""웹 서버. 화면 파일, 사진, 대화 API가 약속한 모양으로 나오는지 본다."""

import asyncio
import json
import re
import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient
from helpers import FakeModel

from app import main
from app.agent import Agent
from app.config import DATA
from app.store import photo_file


@pytest.fixture(scope="module")
def web():
    real, main.Ollama = main.Ollama, lambda url: FakeModel(down=True)
    with TestClient(main.app) as c:
        yield c
    main.Ollama = real


def events(res) -> list[tuple[str, dict]]:
    out = []
    for block in res.text.replace("\r\n", "\n").strip().split("\n\n"):
        rows = dict(line.split(": ", 1) for line in block.split("\n") if ": " in line)
        if "event" in rows:
            out.append((rows["event"], json.loads(rows["data"])))
    return out


def test_first_screen(web):
    d = web.get("/api/bootstrap").json()
    assert len(d["places"]) >= 50 and web.get("/api/runtime").json()["ready"] is False
    assert {p["id"] for p in d["places"]} <= d["photos"].keys()  # 관광지마다 사진이 있다
    assert all(p["address_ko"] for p in d["places"])  # 택시 기사에게 보일 한국어 주소
    assert all({"author", "license", "license_url", "page"} <= p.keys() and len(p["size"]) == 2 for p in d["photos"].values())


def test_page_files_are_checked_every_time(web):
    for path in ("/", "/js/app.js", "/style.css"):
        r = web.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"


def test_chat_stream(web):
    r = web.post("/api/chat", json={"session": "web-test-1", "message": "비 오는데 아이 둘이랑 동부, 5시까지", "lang": "ko"})
    ev = events(r)
    assert r.headers["content-type"].startswith("text/event-stream")
    assert ev[-1][0] == "done" and [n for n, _ in ev].count("plan") == 1
    plan = next(d["plan"] for n, d in ev if n == "plan")
    assert len(plan["lines"]) == len(plan["stops"]) + 1 and all(line["line"] for line in plan["lines"] if line)  # 지도에 그릴 길


def test_a_broken_turn_does_not_break_the_talk(web, monkeypatch):
    ask = {"session": "web-test-3", "message": "비 오는데 아이 둘이랑 동부, 5시까지", "lang": "ko"}
    web.post("/api/chat", json=ask)
    monkeypatch.setattr("app.agent.make_plan", lambda *a, **k: 1 / 0)
    assert events(web.post("/api/chat", json={**ask, "message": "섭지코지 넣어 줘"}))[-1][0] == "error"
    monkeypatch.undo()
    ev = events(web.post("/api/chat", json={**ask, "message": "섭지코지 넣어 줘"}))
    assert ev[-1][0] == "done" and any(s["id"] == "seopjikoji" for n, d in ev if n == "plan" for s in d["plan"]["stops"])


def test_title_font(web, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "FONT", tmp_path / "title.woff2")
    r = web.get("/fonts/jeju-gothic.woff2", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == main.FONT_URL
    main.FONT.write_bytes(b"font")
    assert web.get("/fonts/jeju-gothic.woff2").content == b"font"


class Slow(FakeModel):
    """답이 느린 모델. 말을 읽는 데서 멈추거나 답을 쓰는 데서 멈춘다."""

    def __init__(self, reading: bool) -> None:
        super().__init__()
        self.reading = reading

    async def chat_json(self, model, messages, schema, limit=300) -> dict:
        await asyncio.sleep(30 if self.reading else 0)
        return {}

    async def chat_stream(self, model, messages, temperature=0.3, limit=420):
        await asyncio.sleep(30)
        yield ""


async def leave(message: str, at: int) -> None:
    """말을 보낸 뒤 사건을 at개 받고 자리를 뜬다. 웹 서버가 끊긴 연결을 다루는 방식 그대로다."""
    body, asked, gone, got = json.dumps({"session": "web-stop-1", "message": message}).encode(), [], asyncio.Event(), []

    async def receive():
        if not asked:
            asked.append(1)
            return {"type": "http.request", "body": body, "more_body": False}
        await gone.wait()
        return {"type": "http.disconnect"}

    async def send(m):
        got.append(m.get("body", b"").count(b"event: "))
        if sum(got) >= at:
            gone.set()

    await main.app({"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1", "method": "POST", "path": "/api/chat", "raw_path": b"/api/chat", "query_string": b"", "headers": [(b"content-type", b"application/json")], "scheme": "http", "server": ("t", 80), "client": ("c", 1), "root_path": ""}, receive, send)


@pytest.mark.parametrize("message, at, reading", [
    ("딸은 우주에 푹 빠졌는데 저는 바다나 멍하니 보고 싶네요. 동쪽이요", 1, True), ("동쪽에서 오후 6시까지 놀 거야", 1, False), ("동쪽에서 오후 6시까지 놀 거야", 9, False),
], ids=["reading", "planning", "saying"])
def test_stopping_does_not_hold_the_talk(web, monkeypatch, store, message, at, reading):
    """어디에서 멈춰도 다음 말에 바로 답할 수 있고, 조건과 일정이 어긋난 채 남지 않는다."""
    async def go():
        agent, t = Agent(store, Slow(reading)), time.perf_counter()
        monkeypatch.setitem(main.app.state._state, "agent", agent)
        await leave(message, at)
        sess = agent.sessions["web-stop-1"]
        await sess.halt()
        assert not sess.lock.locked() and time.perf_counter() - t < 5
        assert bool(sess.plan) == bool(sess.cond.regions) == (not reading)

    asyncio.run(go())


@pytest.mark.parametrize("path", ["/%2a", "/%3f", "/js/%3c.js", "/%00", "/con", "/..%2f..%2fagent.py", "/photos/%2a"])
def test_strange_addresses_are_not_found(web, path):
    assert web.get(path).status_code == 404


@pytest.mark.parametrize("body", ['{"session":"lone-0001","message":"\\ud800"}', '{"session":"lone-\\ud800x","message":"hi"}', "not json", '{"session":"short","message":"hi"}'])
def test_unreadable_bodies_are_refused(web, body):
    assert web.post("/api/chat", content=body, headers={"content-type": "application/json"}).status_code == 422


@pytest.mark.parametrize("body", [
    {"patch": {"adults": 500}}, {"patch": {"day": "내일"}}, {"action": {"op": "add", "id": "nowhere"}}, {"action": {"op": "explode", "id": "udo-island"}}, {"patch": {"weather": "snow"}}, {"patch": {"start_place": "mars"}},
    {"patch": {"regions": ["mars"]}}, {"patch": {"avoid": None}}, {"patch": {"end": 99999}}, {"action": {"op": "remove", "id": []}}, {"action": {"op": "swap", "id": "udo-island", "to": "atlantis"}},
])
def test_bad_requests_end_with_an_error_event(web, body):
    r = web.post("/api/chat", json={"session": "web-test-2", "lang": "ko", **body})
    assert r.status_code in (200, 422)
    if r.status_code == 200:
        assert events(r)[-1][0] == "error"


def test_photo_files(web, monkeypatch, tmp_path, store):
    monkeypatch.setattr(main, "PHOTOS", tmp_path / "photos")
    (tmp_path / "photos").mkdir()
    (tmp_path / "photos" / "a.jpg").write_bytes(b"jpg")
    (tmp_path / "secret.txt").write_text("no")
    assert web.get("/photos/a.jpg").content == b"jpg"
    for name in ("b.jpg", "..%2Fsecret.txt", "..%5Csecret.txt"):
        assert web.get(f"/photos/{name}").status_code == 404
    assert (DATA / "photos.json").exists() and photo_file("x", {"small": "http://h/1.JPG", "large": "http://h/2.png"}, "small") == "x-small.jpg"


def test_samples_are_what_the_examples_give(web):
    for lang in ("ko", "en", "zh"):
        samples = web.get(f"/api/sample?lang={lang}").json()
        rows = web.app.state.agent.store.examples[lang]
        assert len(samples) == len(rows) == 3
        for i, (sample, (_, text, *_)) in enumerate(zip(samples, rows)):
            ev = events(web.post("/api/chat", json={"session": f"sample-{lang}-{i}", "message": text, "lang": lang}))
            plan = next(d["plan"] for n, d in ev if n == "plan")
            assert [(s["id"], s["start"], s["end"]) for s in sample["stops"]] == [(s["id"], s["start"], s["end"]) for s in plan["stops"]]


def test_starting_over(web):
    first = web.post("/api/reset", json={"session": "clock-0001", "lang": "ko"}).json()
    assert first["now"] == first["start"] == 760 and first["sky"]["from"] == "none"
    assert web.get("/api/state?session=clock-0001").status_code == 404  # 다시 부탁할 때까지는 아무것도 두지 않는다
    web.post("/api/chat", json={"session": "clock-0001", "message": "동쪽에서 6시까지", "lang": "ko"})
    web.post("/api/reset", json={"session": "clock-0001", "lang": "ko"})
    assert web.get("/api/state?session=clock-0001").status_code == 404


def test_the_evening_plans_tomorrow(web, monkeypatch):
    monkeypatch.setattr(main, "NOW", "18:10")
    first = web.post("/api/reset", json={"session": "clock-0002", "lang": "ko"}).json()
    assert (first["day"], first["start"], first["end"]) == ("2026-12-23", 540, 1080)
    assert web.get("/api/bootstrap").json()["examples"]["ko"][0][1].startswith("내일")


def test_a_plan_from_yesterday_is_over(web, monkeypatch):
    web.post("/api/chat", json={"session": "midnight-01", "message": "동쪽에서 6시까지", "lang": "ko"})
    monkeypatch.setattr(main, "TODAY", "2026-12-23")
    ev = events(web.post("/api/chat", json={"session": "midnight-01", "message": "2번 빼 줘", "lang": "ko", "known": True}))
    assert ev == [("error", {"code": "lost"})]


def test_too_many_messages(web, monkeypatch):
    monkeypatch.setattr(main, "RATE_PER_MIN", 2)
    main.recent.clear()
    say = lambda: events(web.post("/api/chat", json={"session": "hurry-0001", "message": "고마워", "lang": "ko"}))  # noqa: E731
    assert say()[-1][0] == say()[-1][0] == "done" and say() == [("error", {"code": "busy"})]


def test_every_answer_has_safe_headers(web):
    for path in ("/", "/api/bootstrap", "/healthz", "/nothing"):
        head = web.get(path).headers
        assert head["x-content-type-options"] == "nosniff" and "frame-ancestors 'none'" in head["content-security-policy"]
    assert web.post("/api/chat", content="x" * 30000).status_code == 413
    assert web.post("/api/chat", content=iter([b"x" * 30000])).status_code == 411


KEYS = """
import { TEXT } from %r;
const keys = (o, p = '') => Object.entries(o).flatMap(([k, v]) => (v && typeof v === 'object' && !Array.isArray(v) ? keys(v, `${p}${k}.`) : [`${p}${k}:${typeof v}`]));
console.log(JSON.stringify(Object.fromEntries(Object.entries(TEXT).map(([k, v]) => [k, keys(v).sort()]))));
"""


def test_screen_words_are_the_same_in_three_languages(tmp_path):
    """화면 글의 이름표가 세 언어에 빠짐없이 있고, js에서 쓰는 이름표가 모두 있다. node가 없으면 건너뛴다."""
    if not (node := shutil.which("node")):
        pytest.skip("node가 없음")
    js = main.STATIC / "js"
    (script := tmp_path / "keys.mjs").write_text(KEYS % (js / "i18n.js").as_uri(), encoding="utf-8")
    got = json.loads(subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True).stdout)
    assert got["ko"] == got["en"] == got["zh"]
    have = {k.split(":")[0] for k in got["ko"]}
    top = {k.split(".")[0] for k in have}
    used = {m for f in js.glob("*.js") if f.name != "i18n.js" for m in re.findall(r"(?<![\w.])(?:app\.)?t\.([A-Za-z0-9]+)", f.read_text(encoding="utf-8"))}
    assert used - {"set", "value"} <= top, used - top
