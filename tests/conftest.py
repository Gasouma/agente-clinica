import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setenv("AGENDA_DB", str(tmp_path / "agenda.db"))
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "token-teste")
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "segredo-teste")
    monkeypatch.setenv("WHATSAPP_TOKEN", "tok-wa")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "12345")
    monkeypatch.setenv("RATE_LIMIT_MAX", "50")
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    monkeypatch.setattr("app.main.load_dotenv", lambda *a, **k: False)


@pytest.fixture
def agenda(tmp_path):
    from app.agenda import Agenda
    return Agenda(tmp_path / "t.db")


@pytest.fixture
def cliente():
    from fastapi.testclient import TestClient
    from app.main import criar_app
    return TestClient(criar_app())
