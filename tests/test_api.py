import hashlib
import hmac
import json


def webhook_payload(text, msg_id="wamid.1", sender="5561999990000"):
    return {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {
                                    "id": msg_id,
                                    "from": sender,
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ]
                        }
                    }
                ]
            }
        ]
    }


def test_health(client):
    assert client.get("/health").json()["dry_run"] is True


def test_webhook_verification(client):
    ok = client.get(
        "/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "42"},
    )
    assert ok.status_code == 200 and ok.text == "42"
    bad = client.get(
        "/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "42"},
    )
    assert bad.status_code == 403


def test_greeting_and_faq(client):
    assert (
        "assistente virtual"
        in client.post("/simulate", json={"phone": "1", "text": "Oi"}).json()["reply"]
    )
    assert (
        "Pix"
        in client.post(
            "/simulate", json={"phone": "1", "text": "quais formas de pagamento?"}
        ).json()["reply"]
    )


def test_unknown_question_goes_to_human(client):
    reply = client.post("/simulate", json={"phone": "1", "text": "vocês vendem pizza?"}).json()[
        "reply"
    ]
    assert "equipe" in reply


def test_webhook_replies_once_even_if_delivered_twice(client):
    payload = webhook_payload("tem estacionamento?")
    client.post("/webhook", json=payload)
    client.post("/webhook", json=payload)
    outbox = client.app.state.whatsapp.outbox
    assert len(outbox) == 1
    assert "estacionamento" in outbox[0]["text"]["body"].lower()


def test_signature_is_checked_when_secret_is_set(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.llm import ExtractiveResponder
    from app.main import create_app

    monkeypatch.setenv("WHATSAPP_APP_SECRET", "s3cret")
    app = create_app(Settings(database_path=str(tmp_path / "db")), responder=ExtractiveResponder())
    c = TestClient(app)
    body = json.dumps(webhook_payload("oi")).encode()
    assert (
        c.post("/webhook", content=body, headers={"Content-Type": "application/json"}).status_code
        == 401
    )
    sig = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    ok = c.post(
        "/webhook",
        content=body,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
    )
    assert ok.status_code == 200


def test_appointments_need_admin_token(client):
    assert client.get("/appointments").status_code == 403
    assert client.get("/appointments", headers={"X-Admin-Token": "secret"}).json() == []
