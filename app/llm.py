"""Ollama 연결."""

from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx

from .config import LLM_PARALLEL, NUM_CTX, READ_WAIT, SEAT_WAIT, WRITE_WAIT

OFF_FOR = 15  # 꺼져 있던 모델 서버를 다시 찾아보기까지 쉬는 시간(초)
THINK = re.compile(r"<think>.*?</think>\s*", re.S)


class LLMError(RuntimeError):
    """모델을 쓸 수 없을 때. code는 화면 문구를 고르는 데 쓴다."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code


def _read(r: httpx.Response, *path: str):
    """응답에서 필요한 값을 꺼낸다. 모양이 다르면(다른 프로그램이 그 포트를 쓰는 때 등) LLMError로 알린다."""
    try:
        out = r.json()
        for key in path:
            out = out[key]
        return out
    except (ValueError, KeyError, TypeError, IndexError) as e:
        raise LLMError("model", r.text[:200]) from e


class Ollama:
    def __init__(self, url: str) -> None:
        self.seats = asyncio.Semaphore(LLM_PARALLEL)  # 한꺼번에 모델에 묻는 수. 자리가 나지 않으면 정해 둔 문장으로 답한다
        near = httpx.URL(url).host in ("127.0.0.1", "localhost", "::1")
        self.connect = 1 if near else 3  # 이 컴퓨터에서 도는 서버는 켜져 있으면 곧바로 이어진다
        self.http = httpx.AsyncClient(base_url=url, timeout=httpx.Timeout(WRITE_WAIT, connect=self.connect))
        self.off_until = 0.0

    async def close(self) -> None:
        await self.http.aclose()

    @asynccontextmanager
    async def _seat(self, wait: float):
        try:
            await asyncio.wait_for(self.seats.acquire(), wait)
        except TimeoutError as e:
            raise LLMError("slow", "묻는 사람이 많음") from e
        try:
            yield
        finally:
            self.seats.release()

    async def models(self, again: bool = False) -> list[dict]:
        """설치된 모델 목록. Ollama가 꺼져 있으면 LLMError("offline").

        꺼진 것을 알면 한동안은 다시 묻지 않는다. 단추를 누를 때마다 기다리게 하지 않으려는 것이고, again이면 바로 다시 묻는다.
        """
        if not again and time.monotonic() < self.off_until:
            raise LLMError("offline")
        try:
            r = await self.http.get("/api/tags", timeout=httpx.Timeout(3, connect=self.connect))
            r.raise_for_status()
        except httpx.HTTPError as e:
            self.off_until = time.monotonic() + OFF_FOR
            raise LLMError("offline", str(e)) from e
        self.off_until = 0.0
        try:
            return [
                {"name": str(m["name"]), "gb": round((m.get("size") or 0) / 1e9, 1), "params": (m.get("details") or {}).get("parameter_size", "")}
                for m in _read(r, "models") or []
            ]
        except (KeyError, TypeError, AttributeError) as e:
            raise LLMError("offline", "Ollama의 답이 아님") from e

    async def load(self, model: str, messages: list[dict]) -> None:
        """모델을 미리 메모리에 올리고 한 번 써 본다. 첫 질문이 모델을 읽어 들이느라 늦어지지 않게 한다."""
        try:
            await self.http.post("/api/chat", json=self._body(model, messages, False, 0, 1), timeout=300)
        except httpx.HTTPError:
            pass  # 올리지 못해도 규칙과 정해 둔 문장으로 답할 수 있다

    def _body(self, model: str, messages: list[dict], stream: bool, temperature: float, limit: int, schema: dict | None = None) -> dict:
        body = {
            "model": model, "messages": messages, "stream": stream, "think": False, "keep_alive": "30m",
            "options": {"temperature": temperature, "num_ctx": NUM_CTX, "num_predict": limit},
        }
        if schema:
            body["format"] = schema
        return body

    async def chat_json(self, model: str, messages: list[dict], schema: dict, limit: int = 300, wait: float = READ_WAIT) -> dict:
        try:
            async with self._seat(SEAT_WAIT / 3):  # 말을 읽는 일은 규칙으로도 되니 오래 기다리지 않는다
                r = await self.http.post("/api/chat", json=self._body(model, messages, False, 0, limit, schema), timeout=httpx.Timeout(wait, connect=self.connect))
        except httpx.HTTPError as e:
            raise LLMError("slow" if isinstance(e, httpx.ReadTimeout) else "offline", str(e)) from e
        if r.status_code != 200:
            raise LLMError("model", r.text[:200])
        text = THINK.sub("", str(_read(r, "message", "content") or "")).strip()
        try:
            out = json.loads(text)
        except ValueError as e:
            raise LLMError("json", text[:200]) from e
        if not isinstance(out, dict):
            raise LLMError("json", text[:200])
        return out

    async def chat_stream(self, model: str, messages: list[dict], temperature: float = 0, limit: int = 420) -> AsyncIterator[str]:
        """생각 구간을 걷어 낸 본문만 흘려보낸다."""
        try:
            async with self._seat(SEAT_WAIT), self.http.stream("POST", "/api/chat", json=self._body(model, messages, True, temperature, limit)) as r:
                if r.status_code != 200:
                    raise LLMError("model", (await r.aread()).decode("utf-8", "replace")[:200])
                hidden, held = False, ""
                async for line in r.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        row = json.loads(line)
                        wrong, more = row.get("error"), str((row.get("message") or {}).get("content") or "")
                    except (ValueError, AttributeError) as e:
                        raise LLMError("model", line[:200]) from e
                    if wrong:
                        raise LLMError("model", str(wrong)[:200])
                    held += more
                    if not hidden and "<think>" in held:
                        before, held = held.split("<think>", 1)
                        hidden = True
                        if before:
                            yield before
                    if hidden:
                        if "</think>" not in held:
                            continue
                        held, hidden = held.split("</think>", 1)[1].lstrip(), False
                    if held and not held.endswith(("<", "<t", "<th", "<thi", "<thin", "<think")):
                        yield held
                        held = ""
                if held and not hidden:
                    yield held
        except httpx.HTTPError as e:
            raise LLMError("slow" if isinstance(e, httpx.ReadTimeout) else "offline", str(e)) from e

    async def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        try:
            r = await self.http.post("/api/embed", json={"model": model, "input": texts, "keep_alive": "30m"}, timeout=httpx.Timeout(READ_WAIT if len(texts) == 1 else 120, connect=self.connect))
        except httpx.HTTPError as e:
            raise LLMError("offline", str(e)) from e
        if r.status_code != 200:
            raise LLMError("embed", r.text[:200])
        rows = _read(r, "embeddings")
        if not isinstance(rows, list) or len(rows) != len(texts):
            raise LLMError("embed", "임베딩의 수가 맞지 않음")
        return rows
