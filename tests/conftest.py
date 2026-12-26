from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import ROOT_DIR, Settings
from app.factory import create_app


class FakeNimClient:
    def __init__(self, responses: list[str] | None = None):
        self.responses = list(responses or [])
        self.calls: list[list[dict[str, str]]] = []

    async def generate(self, messages):
        self.calls.append(
            [{"role": message.role, "content": message.content} for message in messages]
        )
        if not self.responses:
            raise AssertionError("No fake NIM response queued")
        return self.responses.pop(0)


def make_settings(tmp_path: Path, **overrides) -> Settings:
    data = {
        "app_name": "Test Sales Bot",
        "store_name": "StyleHub",
        "store_hours": "Mon-Sat 10:00 AM - 9:00 PM",
        "return_policy": "Exchange within 7 days on unused items with receipt.",
        "payment_methods": ["COD", "Bank Transfer"],
        "delivery_areas": ["Karachi"],
        "promotions": ["EID15 - 15% off select clothing"],
        "currency_label": "Rs.",
        "support_phone": "+92 300 1234567",
        "db_path": tmp_path / "bot.sqlite3",
        "master_prompt_path": ROOT_DIR / "MASTER_PROMPT.txt",
        "twilio_auth_token": "test-token",
        "nim_api_url": "https://example.invalid/v1/chat/completions",
        "nim_api_key": "test-key",
        "nim_model": "meta/llama-3.1-70b-instruct",
        "nim_timeout_seconds": 30.0,
        "admin_title": "Test Admin",
    }
    data.update(overrides)
    return Settings(**data)


@pytest.fixture
def fake_nim() -> FakeNimClient:
    return FakeNimClient([])


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture
def app(settings: Settings, fake_nim: FakeNimClient):
    return create_app(settings=settings, nim_client=fake_nim)


@pytest.fixture
def client(app):
    return TestClient(app)

