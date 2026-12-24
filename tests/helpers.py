"""시험에 함께 쓰는 도구. 모델 서버 없이 대화를 끝까지 돌려 본다."""

import asyncio
from datetime import date

from app.agent import Agent
from app.llm import LLMError
from app.models import ChatIn, Conditions
from app.store import Store

TODAY = date(2026, 12, 22)


def conditions(**change) -> Conditions:
    base = {"today": TODAY, "day": TODAY, "now": 760, "start": 760, "end": 1020, "start_place": "seongsan", "finish": "seongsan", "regions": ["east"], "adults": 2, "children": 2}
    return Conditions(**(base | change))


class FakeModel:
    """Ollama를 대신하는 가짜 모델. 정해 준 JSON과 글을 돌려준다. down이면 연결되지 않는 것처럼 군다."""

    def __init__(self, reads: dict | None = None, writes: str = "", down: bool = False) -> None:
        self.reads, self.writes, self.down, self.asked = reads or {}, writes, down, []

    async def models(self, again=False) -> list[dict]:
        if self.down:
            raise LLMError("offline")
        return [{"name": "fake:1b", "gb": 0.1, "params": "1B"}]

    async def chat_json(self, model, messages, schema, limit=300) -> dict:
        return self.reads

    async def chat_stream(self, model, messages, temperature=0.3, limit=420):
        self.asked.append(messages[-1]["content"])
        for ch in self.writes:
            yield ch

    async def embed(self, model, texts):
        raise LLMError("offline")

    async def load(self, model, messages) -> None: ...

    async def close(self) -> None: ...


class Talk:
    """이어지는 대화 하나. say는 그 차례에 나온 사건을 모두 모아 돌려준다."""

    def __init__(self, store: Store, model: FakeModel | None = None, lang: str = "ko") -> None:
        self.agent, self.lang = Agent(store, model or FakeModel(down=True)), lang
        self.sess = self.agent.session("test-session", TODAY, lang=lang)

    def say(self, message: str = "", **body) -> list[tuple[str, dict]]:
        async def run():
            return [e async for e in self.agent.handle(self.sess, ChatIn(session="test-session", message=message, lang=self.lang, **body))]

        return asyncio.run(run())

    @property
    def stops(self) -> list[str]:
        return [s["id"] for s in self.sess.plan["stops"]] if self.sess.plan else []


def texts(events: list[tuple[str, dict]]) -> list[str]:
    return [d["text"] for name, d in events if name == "say"]
