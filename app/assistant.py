"""Routes each incoming message: greeting, booking flow, FAQ (RAG) or human handoff."""

from __future__ import annotations

from .booking import BookingFlow
from .knowledge import KnowledgeBase
from .llm import Responder

GREETINGS = {"oi", "ola", "olá", "bom dia", "boa tarde", "boa noite", "menu", "inicio", "início"}

MENU = (
    "Olá! Sou a assistente virtual da Clínica Sorriso. Posso:\n"
    "• Tirar dúvidas (horários, convênios, preços, tratamentos)\n"
    "• Agendar uma consulta: é só escrever *agendar*"
)

HANDOFF = (
    "Não encontrei essa informação. Vou encaminhar sua mensagem para a nossa equipe, "
    "que responde em horário comercial."
)


class Assistant:
    def __init__(self, knowledge: KnowledgeBase, responder: Responder, booking: BookingFlow):
        self.knowledge = knowledge
        self.responder = responder
        self.booking = booking

    def reply(self, phone: str, text: str) -> str:
        clean = text.strip().lower().rstrip("!.")
        if self.booking.store.get_state(phone):
            return self.booking.handle(phone, text)
        if clean in GREETINGS:
            return MENU
        if BookingFlow.wants_booking(text):
            return self.booking.start(phone)
        passages = [p for p, _ in self.knowledge.search(text)]
        if not passages:
            return HANDOFF
        return self.responder.answer(text, passages)
