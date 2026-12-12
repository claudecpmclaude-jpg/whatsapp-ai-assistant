from types import SimpleNamespace

import anthropic

from app.knowledge import Passage
from app.llm import ClaudeResponder

PASSAGES = [Passage("Estacionamento", "Temos estacionamento gratuito.")]


class FakeMessages:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def make_responder(monkeypatch, messages):
    fake_client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    monkeypatch.setattr(anthropic, "Anthropic", lambda: fake_client)
    return ClaudeResponder("claude-opus-5-5")


def test_uses_claude_text_and_sends_context(monkeypatch):
    response = SimpleNamespace(
        stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Sim, é grátis!")]
    )
    messages = FakeMessages(response)
    responder = make_responder(monkeypatch, messages)
    assert responder.answer("tem estacionamento?", PASSAGES) == "Sim, é grátis!"
    sent = messages.calls[0]["messages"][0]["content"]
    assert "Temos estacionamento gratuito." in sent


def test_falls_back_on_refusal(monkeypatch):
    response = SimpleNamespace(stop_reason="refusal", content=[])
    responder = make_responder(monkeypatch, FakeMessages(response))
    assert responder.answer("?", PASSAGES) == "Temos estacionamento gratuito."


def test_falls_back_on_api_error(monkeypatch):
    error = anthropic.APIConnectionError(request=None)
    responder = make_responder(monkeypatch, FakeMessages(error=error))
    assert responder.answer("?", PASSAGES) == "Temos estacionamento gratuito."
