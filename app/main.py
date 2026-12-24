"""웹 서버. 화면(static)과 대화 API를 함께 연다."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque
from collections.abc import AsyncIterator
from contextlib import aclosing, asynccontextmanager
from datetime import date, datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from pydantic import BaseModel, Field, ValidationError

from . import prompts
from .agent import Agent
from .clock import to_min
from .config import FONT, FONT_URL, NOW, OLLAMA_URL, PHOTOS, RATE_PER_MIN, STATIC, TODAY
from .forecast import keep_fresh
from .llm import Ollama
from .models import ChatIn, Lang
from .revise import fresh
from .store import REGIONS, Store

log = logging.getLogger("uvicorn.error")


KST = timezone(timedelta(hours=9))  # 서버가 어느 나라에 있어도 제주의 날짜와 시각을 쓴다
SAFE = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' https: data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer", "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
}
recent: dict[str, deque[float]] = {}  # 주소마다 최근 1분에 보낸 때


def today() -> date:
    return date.fromisoformat(TODAY) if TODAY else datetime.now(KST).date()


def now() -> int:
    if NOW:
        return to_min(NOW)
    t = datetime.now(KST)
    return t.hour * 60 + t.minute


def allow(who: str) -> bool:
    """한 주소에서 너무 자주 보내면 막는다."""
    if not RATE_PER_MIN:
        return True
    t = time.monotonic()
    if len(recent) > 10000:
        for k in [k for k, q in recent.items() if q[-1] < t - 60]:
            del recent[k]
    q = recent.setdefault(who, deque())
    while q and q[0] < t - 60:
        q.popleft()
    if len(q) >= RATE_PER_MIN:
        return False
    q.append(t)
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    llm = Ollama(OLLAMA_URL)
    app.state.agent = agent = Agent(Store(), llm)

    async def warm() -> None:
        while True:  # 모델을 받는 중이거나 Ollama가 늦게 켜져도, 준비되는 대로 쓴다
            rt = await agent.runtime()
            vectors = bool(rt["embed"]) and await agent.search.load_vectors(rt["embed"])
            if rt["ready"]:
                await llm.load(rt["model"], prompts.wishes("-"))
            if vectors and rt["ready"]:
                return
            await asyncio.sleep(30)

    tasks = [asyncio.create_task(warm()), asyncio.create_task(keep_fresh(agent.store)), asyncio.create_task(agent.keep_samples(lambda: (today(), now())))]
    yield
    for task in tasks:
        task.cancel()
    await llm.close()


app = FastAPI(title="Jeju AI Travel Copilot", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class Guard:
    """모든 응답에 보안 머리글을 붙이고 지나치게 큰 요청을 막는다. 답을 흘려보내는 중에 끊기는 일을 가리지 않게 ASGI로 바로 쓴다."""

    def __init__(self, inner) -> None:
        self.inner = inner

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        if any(k == b"transfer-encoding" for k, _ in scope["headers"]):  # 길이를 밝히지 않은 본문은 얼마나 클지 모른다
            return await JSONResponse({"detail": "length required"}, status_code=411)(scope, receive, send)
        size = next((v for k, v in scope["headers"] if k == b"content-length"), b"0")
        if not size.isdigit() or int(size) > 20_000:
            return await JSONResponse({"detail": "too large"}, status_code=413)(scope, receive, send)

        async def dressed(message) -> None:
            if message["type"] == "http.response.start":
                head = MutableHeaders(scope=message)
                for k, v in SAFE.items():
                    head.setdefault(k, v)
                if scope["path"].startswith("/api/"):
                    head.setdefault("Cache-Control", "no-store")
            await send(message)

        await self.inner(scope, receive, dressed)


app.add_middleware(Guard)


@app.get("/healthz")
async def healthz(request: Request) -> dict:
    """살아 있는지, 예보와 모델을 쓰고 있는지."""
    a: Agent = request.app.state.agent
    return {"ok": True, "forecast": bool(a.store.forecast), "model": (await a.runtime())["ready"]}


@app.exception_handler(ValidationError)
async def bad_condition(_: Request, exc: ValidationError) -> JSONResponse:
    return JSONResponse({"detail": [e["msg"] for e in exc.errors()]}, status_code=422)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    """받은 글을 되돌려 보내지 않는다. 짝이 깨진 글자가 섞여 있으면 답을 만들다 멈추기 때문이다."""
    return JSONResponse({"detail": [{"loc": [str(x) for x in e["loc"]], "msg": e["msg"]} for e in exc.errors()]}, status_code=422)


@app.get("/api/bootstrap")
async def bootstrap(request: Request) -> dict:
    """첫 화면에 필요한 자료를 한 번에 준다."""
    a: Agent = request.app.state.agent
    s = a.store
    keep = ("id", "name", "region", "area", "address_ko", "lat", "lng", "category", "setting", "rain", "hours", "closed_weekdays", "closed_monthly", "closed_dates", "closed_ranges", "holiday_rule", "closed_note", "fee", "minutes", "kids_fit", "kids_note", "kids_care", "stroller", "walking", "walking_note", "rain_note", "interests", "summary", "tip", "status", "status_note", "notices", "unverified", "show", "website", "phone", "daylight_only", "caution", "reservation", "checked")
    return {
        "places": [{**{k: p.get(k) for k in keep}, "source": p["sources"][0]["url"]} for p in s.places.values()],
        "restaurants": [{k: v for k, v in r.items() if k not in ("memo", "hidden")} for r in s.restaurants.values()], "hubs": list(s.hubs.values()), "regions": REGIONS,
        "weather": [{k: w[k] for k in ("id", "ko", "en", "zh")} for w in s.weather.values()], "photos": s.photos, "map": s.map,
        "examples": {lang: a.examples(lang, now()) for lang in s.examples}, "defaults": a.view(fresh(today(), now())),
    }


@app.get("/api/runtime")
async def runtime(request: Request) -> dict:
    """지금 쓰는 모델. 꺼져 있으면 답이 늦을 수 있어 첫 화면의 자료와 따로 준다."""
    a: Agent = request.app.state.agent
    rt = await a.runtime()
    if rt["embed"] and rt["embed"] not in a.search.vectors:
        await a.search.load_vectors(rt["embed"])
    return {"ready": rt["ready"]}


@app.post("/api/chat", response_class=EventSourceResponse)
async def chat(body: ChatIn, request: Request) -> AsyncIterator[ServerSentEvent]:
    a: Agent = request.app.state.agent
    if not allow(request.client.host if request.client else "-"):
        yield ServerSentEvent(raw_data=json.dumps({"code": "busy"}), event="error")
        return
    kept = a.sessions.get(body.session)
    if kept and kept.cond.today != today():  # 자정을 넘긴 일정은 이어 고칠 수 없다
        del a.sessions[body.session]
    elif kept and not kept.plan and not kept.cond.said:
        kept.cond = fresh(today(), now(), body.lang)
    if body.known and body.session not in a.sessions:
        yield ServerSentEvent(raw_data=json.dumps({"code": "lost"}), event="error")
        return
    sess = a.session(body.session, today(), now(), body.lang)
    queue: asyncio.Queue = asyncio.Queue()

    async def work() -> None:
        try:
            async with aclosing(a.handle(sess, body)) as events:
                async for event in events:
                    queue.put_nowait(event)
        except Exception as e:  # 어떤 일이 있어도 화면이 기다리다 멈추지 않게 끝을 알린다
            if not isinstance(e, ValueError):
                log.exception("대화를 처리하지 못했습니다")
            queue.put_nowait(("error", {"code": "failed"}))
        finally:
            queue.put_nowait(None)

    # 한 차례를 따로 돌린다. 여기서 바로 돌리면 답을 보내다 끊겼을 때 대화의 자물쇠가 풀리지 않아 다음 말에 답하지 못한다
    await sess.halt()
    task = sess.turn = asyncio.create_task(work())
    try:
        while (event := await queue.get()) is not None:
            yield ServerSentEvent(raw_data=json.dumps(event[1], ensure_ascii=False, default=str), event=event[0])
    finally:
        task.cancel()


class ResetIn(BaseModel):
    session: str = Field(min_length=8, max_length=64)
    lang: Lang = "ko"


@app.get("/api/sample")
async def sample(request: Request, lang: Lang = "ko") -> list[dict | None]:
    """첫 화면의 예시마다 미리 짠 일정. 예시 옆에 들르는 곳의 사진을 보이는 데 쓴다."""
    a: Agent = request.app.state.agent
    return await a.sample(lang, today(), now())


@app.get("/api/state")
async def state(session: str, request: Request) -> dict:
    """서버가 알고 있는 조건과 일정. 답을 멈추거나 연결이 끊긴 뒤 화면을 여기에 맞춘다."""
    a: Agent = request.app.state.agent
    sess = a.sessions.get(session)
    if not sess:
        raise HTTPException(404)
    await sess.halt()
    async with sess.lock:
        return {"conditions": a.view(sess.cond), "plan": a.decorate(sess.plan) if sess.plan else None, "undo": a.can_undo(sess)}


@app.post("/api/reset")
async def reset(body: ResetIn, request: Request) -> dict:
    a: Agent = request.app.state.agent
    a.sessions.pop(body.session, None)
    return a.view(fresh(today(), now(), body.lang))


@app.get("/photos/{name}")
async def photo(name: str) -> FileResponse:
    path = (PHOTOS / name).resolve()
    if path.parent != PHOTOS.resolve() or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, headers={"Cache-Control": "max-age=86400"})


@app.get("/fonts/jeju-gothic.woff2")
async def font() -> Response:
    """제목 글꼴(제주고딕). 받아 둔 것이 없으면 배포하는 곳으로 넘긴다."""
    if FONT.is_file():
        return FileResponse(FONT, media_type="font/woff2", headers={"Cache-Control": "max-age=86400"})
    return RedirectResponse(FONT_URL)


class Screen(StaticFiles):
    """화면 파일. 고친 것이 바로 보이도록 브라우저가 쓰기 전에 매번 확인하게 한다."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except (OSError, ValueError) as e:  # 윈도에서 파일 이름에 쓸 수 없는 글자가 든 주소
            raise HTTPException(404) from e

    def file_response(self, *args, **kwargs):
        res = super().file_response(*args, **kwargs)
        res.headers["Cache-Control"] = "no-cache"
        return res


app.mount("/", Screen(directory=STATIC, html=True), name="static")
