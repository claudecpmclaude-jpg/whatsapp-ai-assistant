import os
import sys
from datetime import date

import pytest

os.environ["APP_AUTOCREATE"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.llm import ExtractiveResponder  # noqa: E402
from app.main import create_app  # noqa: E402

FIXED_TODAY = date(2026, 12, 14)  # a Monday


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "secret")
    settings = Settings(database_path=str(tmp_path / "test.db"), verify_token="verify-me")
    app = create_app(settings, responder=ExtractiveResponder(), today_fn=lambda: FIXED_TODAY)
    return TestClient(app)
