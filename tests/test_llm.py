"""Ollama 연결. 컴퓨터 안에 띄운 작은 가짜 서버로, 이상한 응답에도 정해 둔 오류로만 끝나는지 본다."""

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.llm import LLMError, Ollama


class Fake(BaseHTTPRequestHandler):
    reply = (200, "")  # 시험마다 바꾼다
    seen: list = []

    def do_GET(self):
        self.answer()

    def do_POST(self):
        Fake.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.answer()

    def answer(self):
        code, body = Fake.reply
        self.send_response(code)
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args): ...


@pytest.fixture(scope="module")
def url():
    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def run(url, code, body, job):
    async def go():
        Fake.reply, Fake.seen = (code, body), []
        llm = Ollama(url)
        try:
            return await job(llm)
        finally:
            await llm.close()

    return asyncio.run(go())


async def all_of(stream):
    return "".join([x async for x in stream])


def lines(*texts):
    return "\n".join(json.dumps({"message": {"content": t}}, ensure_ascii=False) for t in texts)


ASK = [{"role": "user", "content": "안녕"}]


def test_reading_and_writing(url):
    body = json.dumps({"message": {"content": '<think>음</think>{"intent": "plan"}'}})
    assert run(url, 200, body, lambda m: m.chat_json("x", ASK, {"type": "object"})) == {"intent": "plan"}
    sent = Fake.seen[0]
    assert sent["think"] is False and sent["format"] == {"type": "object"} and sent["options"]["temperature"] == 0


def test_thoughts_are_hidden_even_when_cut_in_the_middle(url):
    got = run(url, 200, lines("<th", "ink>속으로 ", "생각</thi", "nk>\n제주는 ", "좋습니다."), lambda m: all_of(m.chat_stream("x", ASK)))
    assert got == "제주는 좋습니다."


@pytest.mark.parametrize("code, body, name", [
    (200, "<html>다른 서버</html>", "model"), (200, "{}", "model"), (200, "[]", "model"), (404, '{"error":"no such model"}', "model"), (200, '{"message":{"content":null}}', "json"), (200, '{"message":{"content":"일정입니다"}}', "json"), (200, '{"message":{"content":"[1]"}}', "json"),
])
def test_strange_answers_end_as_known_errors(url, code, body, name):
    with pytest.raises(LLMError) as e:
        run(url, code, body, lambda m: m.chat_json("x", ASK, {}))
    assert e.value.code == name


def test_strange_answers_elsewhere(url):
    for body, job in [("<html>", lambda m: m.models()), ("{}", lambda m: m.models()), ('{"models":[1]}', lambda m: m.models()), ("{}", lambda m: m.embed("x", ["a"])), ('{"embeddings":[]}', lambda m: m.embed("x", ["a"])), ("[1]", lambda m: all_of(m.chat_stream("x", ASK))), ("not json", lambda m: all_of(m.chat_stream("x", ASK))), ('{"error":"out of memory"}', lambda m: all_of(m.chat_stream("x", ASK)))]:
        with pytest.raises(LLMError):
            run(url, 200, body, job)


def test_no_model_yet_and_empty_pieces(url):
    assert run(url, 200, '{"models":null}', lambda m: m.models()) == []
    assert run(url, 200, '{"message":{"content":null}}\n{"message":{"content":"좋습니다."}}', lambda m: all_of(m.chat_stream("x", ASK))) == "좋습니다."


def test_nobody_is_listening():
    async def go():
        llm = Ollama("http://127.0.0.1:9")
        with pytest.raises(LLMError) as e:
            await llm.models()
        await llm.close()
        return e.value.code

    assert asyncio.run(go()) == "offline"
