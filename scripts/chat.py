"""Chat with the assistant in the terminal, without WhatsApp: python scripts/chat.py"""

import os
import sys
import tempfile

os.environ["APP_AUTOCREATE"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

db = os.path.join(tempfile.mkdtemp(), "chat.db")
client = TestClient(create_app(Settings(database_path=db)))
print("Type a message (Ctrl+C to quit). Try: oi | aceitam amil? | agendar")
try:
    while True:
        text = input("you> ").strip()
        if text:
            print(
                "bot>",
                client.post("/simulate", json={"phone": "terminal", "text": text}).json()["reply"],
            )
except (KeyboardInterrupt, EOFError):
    print()
