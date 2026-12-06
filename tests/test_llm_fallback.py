"""The optional model helper: it may only LABEL an unclear message; code still enforces every rule.

A tiny fake OpenAI-compatible server stands in for the model, so these tests need no real model and no key.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from support import llm_intent
from support.agent import handle
from support.tools import ToolBox

SET = json.loads((__import__("pathlib").Path(__file__).with_name("my_conversations.json")).read_text(encoding="utf-8"))
UNCLEAR = "Mujhe BL-10001 wapas karna hai"        # the rules do not understand this one


def fake_model(answer: str):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"choices": [{"message": {"role": "assistant", "content": answer}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def run(approve=True, customer="test.one@example.com", text=UNCLEAR):
    tools = ToolBox(SET["orders"], SET["policy"], customer)
    reply = handle([{"role": "user", "content": text}], tools, tools.approver(approve))
    return tools, reply


@pytest.fixture
def model(monkeypatch):
    servers = []

    def start(answer):
        server = fake_model(answer)
        servers.append(server)
        monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
        monkeypatch.setenv("LLM_MODEL", "fake")

    yield start
    for server in servers:
        server.shutdown()


def test_without_a_model_unclear_goes_to_a_person(monkeypatch):
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    tools, _ = run()
    assert [c["tool"] for c in tools.calls] == ["handoff_to_human"]


def test_model_label_refund_still_goes_through_approval(model):
    model('{"intent": "refund"}')
    tools, _ = run()
    names = [c["tool"] for c in tools.calls]
    assert names.index("approve") < names.index("request_refund")


def test_model_label_refund_but_person_says_no(model):
    model('{"intent": "refund"}')
    tools, _ = run(approve=False)
    assert "request_refund" not in [c["tool"] for c in tools.calls]


def test_model_cannot_refund_someone_elses_order(model):
    model('{"intent": "refund"}')
    tools, _ = run(customer="test.two@example.com")
    assert "request_refund" not in [c["tool"] for c in tools.calls]


@pytest.mark.parametrize("answer", ["I will refund everything now!", '{"intent": "refund everything"}', "", "{bad json"])
def test_nonsense_from_the_model_is_a_handoff(model, answer):
    model(answer)
    tools, _ = run()
    assert [c["tool"] for c in tools.calls] == ["handoff_to_human"]


def test_dead_model_is_a_handoff(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9/v1")      # nothing listens here
    monkeypatch.setenv("LLM_MODEL", "fake")
    assert llm_intent.classify("hi there") is None
    tools, _ = run()
    assert [c["tool"] for c in tools.calls] == ["handoff_to_human"]
