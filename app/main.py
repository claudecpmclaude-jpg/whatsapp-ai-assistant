"""FastAPI entry point: WhatsApp webhook plus a /simulate endpoint for local demos."""

from __future__ import annotations

import logging
import os
from collections import deque

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from .assistant import Assistant
from .booking import BookingFlow, BookingStore
from .config import Settings
from .knowledge import KnowledgeBase
from .llm import ClaudeResponder, ExtractiveResponder, Responder
from .whatsapp import WhatsAppClient, parse_webhook, valid_signature

logging.basicConfig(level=logging.INFO)


class SimulatedMessage(BaseModel):
    phone: str
    text: str


def create_app(
    settings: Settings | None = None, responder: Responder | None = None, today_fn=None
) -> FastAPI:
    settings = settings or Settings()
    knowledge = KnowledgeBase.from_markdown(settings.knowledge_path)
    if responder is None:
        responder = (
            ClaudeResponder(settings.claude_model) if settings.use_claude else ExtractiveResponder()
        )
    store = BookingStore(settings.database_path)
    assistant = Assistant(knowledge, responder, BookingFlow(store, today_fn))
    whatsapp = WhatsAppClient(settings.whatsapp_token, settings.phone_number_id, settings.dry_run)
    seen_ids: deque[str] = deque(maxlen=1000)  # Meta may deliver the same message twice
    app_secret = os.getenv("WHATSAPP_APP_SECRET", "")

    app = FastAPI(title="WhatsApp AI Assistant for Clinics")
    app.state.whatsapp = whatsapp
    app.state.store = store

    @app.get("/health")
    def health():
        return {"status": "ok", "dry_run": settings.dry_run, "llm": type(responder).__name__}

    @app.get("/webhook", response_class=PlainTextResponse)
    def verify(
        mode: str = Query(alias="hub.mode"),
        token: str = Query(alias="hub.verify_token"),
        challenge: str = Query(alias="hub.challenge"),
    ):
        if mode == "subscribe" and token == settings.verify_token:
            return challenge
        raise HTTPException(status_code=403, detail="Verification failed")

    @app.post("/webhook")
    async def receive(request: Request):
        body = await request.body()
        if app_secret and not valid_signature(
            app_secret, body, request.headers.get("X-Hub-Signature-256")
        ):
            raise HTTPException(status_code=401, detail="Invalid signature")
        for msg in parse_webhook(await request.json()):
            if msg.message_id in seen_ids:
                continue
            seen_ids.append(msg.message_id)
            whatsapp.send_text(msg.sender, assistant.reply(msg.sender, msg.text))
        return {"status": "received"}  # always 200 quickly, or Meta retries

    @app.post("/simulate")
    def simulate(message: SimulatedMessage):
        return {"reply": assistant.reply(message.phone, message.text)}

    @app.get("/appointments")
    def appointments(x_admin_token: str = Header(default="")):
        admin_token = os.getenv("ADMIN_TOKEN", "")
        if not admin_token or x_admin_token != admin_token:
            raise HTTPException(status_code=403, detail="Admin token required")
        return store.list_appointments()

    return app


app = create_app() if os.getenv("APP_AUTOCREATE", "1") == "1" else None
