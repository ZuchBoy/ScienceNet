import pytest
from pydantic import ValidationError

from config import Settings


def test_settings_defaults(monkeypatch):
    monkeypatch.delenv("MONGODB_URI", raising=False)
    monkeypatch.delenv("MONGODB_DB_NAME", raising=False)
    monkeypatch.delenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_URL", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("GROQ_BATCH_SIZE", raising=False)
    monkeypatch.delenv("GROQ_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("GROQ_MAX_RETRIES", raising=False)

    settings = Settings(_env_file=None)

    assert settings.mongodb_uri == "mongodb://localhost:27017"
    assert settings.mongodb_db_name == "sciencenet"
    assert settings.mongodb_server_selection_timeout_ms == 5000
    assert settings.groq_api_key == ""
    assert settings.groq_api_url == "https://api.groq.com/openai/v1"
    assert settings.groq_model == "openai/gpt-oss-20b"
    assert settings.groq_batch_size == 5
    assert settings.groq_timeout_seconds == 30.0
    assert settings.groq_max_retries == 3


def test_settings_reads_environment(monkeypatch):
    monkeypatch.setenv("MONGODB_URI", "mongodb://example-host:27017")
    monkeypatch.setenv("MONGODB_DB_NAME", "custom_db")
    monkeypatch.setenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "2500")
    monkeypatch.setenv("GROQ_API_KEY", "test-token")
    monkeypatch.setenv("GROQ_API_URL", "https://groq.example.test/openai/v1")
    monkeypatch.setenv("GROQ_MODEL", "test/model")
    monkeypatch.setenv("GROQ_BATCH_SIZE", "2")
    monkeypatch.setenv("GROQ_TIMEOUT_SECONDS", "5.5")
    monkeypatch.setenv("GROQ_MAX_RETRIES", "2")

    settings = Settings(_env_file=None)

    assert settings.mongodb_uri == "mongodb://example-host:27017"
    assert settings.mongodb_db_name == "custom_db"
    assert settings.mongodb_server_selection_timeout_ms == 2500
    assert settings.groq_api_key == "test-token"
    assert settings.groq_api_url == "https://groq.example.test/openai/v1"
    assert settings.groq_model == "test/model"
    assert settings.groq_batch_size == 2
    assert settings.groq_timeout_seconds == 5.5
    assert settings.groq_max_retries == 2


@pytest.mark.parametrize("max_retries", [-1, 6])
def test_settings_rejects_out_of_range_groq_retries(max_retries):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, groq_max_retries=max_retries)


@pytest.mark.parametrize("batch_size", [0, -1])
def test_settings_rejects_non_positive_groq_batch_size(batch_size):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, groq_batch_size=batch_size)


@pytest.mark.parametrize("timeout", [0, -1, float("inf"), float("nan")])
def test_settings_rejects_non_positive_or_non_finite_groq_timeout(timeout):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, groq_timeout_seconds=timeout)


@pytest.mark.parametrize(
    "api_url",
    [
        "http://insecure.example.test/v1",
        "https://",
        "https://user:password@groq.example.test/v1",
    ],
)
def test_settings_rejects_invalid_groq_url(api_url):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, groq_api_url=api_url)


def test_settings_rejects_blank_groq_model():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, groq_model="   ")
