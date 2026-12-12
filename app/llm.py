"""Answer generation (the "G" in RAG).

Two interchangeable responders share one method, `answer(question, passages)`:
- ClaudeResponder: asks Claude to answer using only the retrieved passages.
- ExtractiveResponder: no API needed, returns the best passage. Used in tests,
  in local demos and as a safety net if the API call fails.
"""

from __future__ import annotations

import logging
from typing import Protocol

from .knowledge import Passage

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Você é a recepcionista virtual de uma clínica odontológica e responde pelo WhatsApp. "
    "Responda em português do Brasil, em no máximo 3 frases curtas e cordiais. "
    "Use somente as informações do contexto. Se a resposta não estiver no contexto, diga que "
    "vai encaminhar a pergunta para a equipe. Nunca dê diagnóstico nem invente preços."
)


class Responder(Protocol):
    def answer(self, question: str, passages: list[Passage]) -> str: ...


class ExtractiveResponder:
    def answer(self, question: str, passages: list[Passage]) -> str:
        return passages[0].text


class ClaudeResponder:
    def __init__(self, model: str, fallback: Responder | None = None):
        import anthropic  # imported lazily so the app runs without the SDK configured

        self._anthropic = anthropic
        self._client = anthropic.Anthropic()
        self._model = model
        self._fallback = fallback or ExtractiveResponder()

    def answer(self, question: str, passages: list[Passage]) -> str:
        context = "\n\n".join(f"### {p.title}\n{p.text}" for p in passages)
        try:
            response = self._client.beta.messages.create(
                model=self._model,
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                output_config={"effort": "low"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                messages=[
                    {
                        "role": "user",
                        "content": (
                            f"<contexto>\n{context}\n</contexto>\n\n"
                            f"Pergunta do paciente: {question}"
                        ),
                    }
                ],
            )
        except self._anthropic.APIError as exc:  # network, rate limit, server error...
            log.warning("Claude call failed, using extractive answer: %s", exc)
            return self._fallback.answer(question, passages)

        if response.stop_reason == "refusal":
            return self._fallback.answer(question, passages)
        text = "".join(block.text for block in response.content if block.type == "text").strip()
        return text or self._fallback.answer(question, passages)
