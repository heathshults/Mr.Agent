import pytest

from app.config import LOCAL_PLACEHOLDER_KEY, is_local_url, load_settings

ENV_KEYS = (
    "LLM_BASE_URL",
    "XAI_BASE_URL",
    "LLM_API_KEY",
    "XAI_API_KEY",
    "SPACEX_API_KEY",
    "LLM_MODEL",
)
LOCAL_URL = "http://localhost:12434/engines/v1"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.setattr("app.config.load_dotenv", lambda: None)
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://localhost:12434/engines/v1", True),
        ("http://127.0.0.1:11434/v1", True),
        ("http://host.docker.internal:12434/v1", True),
        ("https://api.x.ai/v1", False),
        ("https://localhost.evil.com/v1", False),
    ],
)
def test_is_local_url(url, expected):
    assert is_local_url(url) is expected


def test_spacex_api_key_is_accepted_as_alias_for_hosted(monkeypatch):
    monkeypatch.setenv("SPACEX_API_KEY", "alias-key")
    assert load_settings().llm_api_key == "alias-key"


def test_xai_api_key_takes_precedence_over_alias(monkeypatch):
    monkeypatch.setenv("SPACEX_API_KEY", "alias-key")
    monkeypatch.setenv("XAI_API_KEY", "primary-key")
    assert load_settings().llm_api_key == "primary-key"


def test_hosted_keys_are_never_used_for_a_local_endpoint(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", LOCAL_URL)
    monkeypatch.setenv("XAI_API_KEY", "secret-hosted-key")
    monkeypatch.setenv("SPACEX_API_KEY", "secret-hosted-key")
    settings = load_settings()
    assert settings.llm_api_key == LOCAL_PLACEHOLDER_KEY
    assert settings.llm_local
    assert settings.llm_configured


def test_explicit_llm_api_key_wins_everywhere(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", LOCAL_URL)
    monkeypatch.setenv("LLM_API_KEY", "explicit")
    monkeypatch.setenv("XAI_API_KEY", "other")
    assert load_settings().llm_api_key == "explicit"


def test_hosted_endpoint_without_a_key_is_not_configured():
    settings = load_settings()
    assert settings.llm_api_key is None
    assert not settings.llm_configured
    assert settings.llm_base_url == "https://api.x.ai/v1"


def test_legacy_xai_base_url_is_still_honoured(monkeypatch):
    monkeypatch.setenv("XAI_BASE_URL", "https://example.test/v1")
    assert load_settings().llm_base_url == "https://example.test/v1"
