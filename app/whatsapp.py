"""WhatsApp Cloud API helpers: parse webhooks, verify signatures, send messages."""

from __future__ import annotations

import hashlib
import hmac
import logging
from dataclasses import dataclass

import httpx

log = logging.getLogger(__name__)
GRAPH_URL = "https://graph.facebook.com/v21.0"


@dataclass
class IncomingMessage:
    message_id: str
    sender: str
    text: str


def parse_webhook(payload: dict) -> list[IncomingMessage]:
    """Extracts text messages from a WhatsApp webhook payload; ignores statuses and media."""
    messages = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                if msg.get("type") == "text":
                    messages.append(IncomingMessage(msg["id"], msg["from"], msg["text"]["body"]))
    return messages


def valid_signature(app_secret: str, body: bytes, header: str | None) -> bool:
    """Checks Meta's X-Hub-Signature-256 header so only Meta can call the webhook."""
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


class WhatsAppClient:
    def __init__(self, token: str, phone_number_id: str, dry_run: bool):
        self.token = token
        self.phone_number_id = phone_number_id
        self.dry_run = dry_run
        self.outbox: list[dict] = []  # kept in dry-run mode, handy for demos and tests

    def send_text(self, to: str, body: str) -> None:
        message = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body},
        }
        if self.dry_run:
            log.info("[dry-run] to=%s: %s", to, body)
            self.outbox.append(message)
            return
        response = httpx.post(
            f"{GRAPH_URL}/{self.phone_number_id}/messages",
            json=message,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=10,
        )
        response.raise_for_status()
