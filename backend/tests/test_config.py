import pytest
from pydantic import ValidationError

from config import Settings


def test_settings_defaults(monkeypatch):
    monkeypatch.delenv("MONGODB_URI", raising=False)
    monkeypatch.delenv("MONGODB_DB_NAME", raising=False)
    monkeypatch.delenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", raising=False)
    monkeypatch.delenv("MYMEMORY_CONTACT_EMAIL", raising=False)
    monkeypatch.delenv("MYMEMORY_API_URL", raising=False)
    monkeypatch.delenv("MYMEMORY_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("MYMEMORY_MAX_RETRIES", raising=False)

    settings = Settings(_env_file=None)

    assert settings.mongodb_uri == "mongodb://localhost:27017"
    assert settings.mongodb_db_name == "sciencenet"
    assert settings.mongodb_server_selection_timeout_ms == 5000
    assert settings.mymemory_contact_email == ""
    assert settings.mymemory_api_url == "https://api.mymemory.translated.net/get"
    assert settings.mymemory_timeout_seconds == 10.0
    assert settings.mymemory_max_retries == 3


def test_settings_reads_environment(monkeypatch):
    monkeypatch.setenv("MONGODB_URI", "mongodb://example-host:27017")
    monkeypatch.setenv("MONGODB_DB_NAME", "custom_db")
    monkeypatch.setenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "2500")
    monkeypatch.setenv("MYMEMORY_CONTACT_EMAIL", "dev@example.com")
    monkeypatch.setenv("MYMEMORY_TIMEOUT_SECONDS", "5.5")
    monkeypatch.setenv("MYMEMORY_MAX_RETRIES", "2")

    settings = Settings(_env_file=None)

    assert settings.mongodb_uri == "mongodb://example-host:27017"
    assert settings.mongodb_db_name == "custom_db"
    assert settings.mongodb_server_selection_timeout_ms == 2500
    assert settings.mymemory_contact_email == "dev@example.com"
    assert settings.mymemory_timeout_seconds == 5.5
    assert settings.mymemory_max_retries == 2


@pytest.mark.parametrize("max_retries", [-1, 6])
def test_settings_rejects_out_of_range_translation_retries(max_retries):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, mymemory_max_retries=max_retries)
