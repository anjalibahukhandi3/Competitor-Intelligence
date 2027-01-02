import pytest

from src.config import Settings


def _settings(monkeypatch, **overrides):
    values = {
        "ENV": "production",
        "DEBUG": "false",
        "JWT_SECRET_KEY": "a" * 64,
        "JWT_ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
        "CORS_ALLOWED_ORIGINS": "https://app.example.com",
        "RESEND_API_KEY": "re_a_real_key",
        "SENDER_EMAIL": "alerts@orbitdesk.io",
    }
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    return Settings(_env_file=None)


def test_production_configuration_accepts_secure_values(monkeypatch):
    settings = _settings(monkeypatch)

    assert settings.env == "production"
    assert settings.debug is False
    assert settings.cors_allowed_origins == "https://app.example.com"


@pytest.mark.parametrize(
    "overrides",
    [
        {"DEBUG": "true"},
        {"JWT_SECRET_KEY": "local_development_only_replace_with_random_secret"},
        {"JWT_ALGORITHM": "none"},
        {"ACCESS_TOKEN_EXPIRE_MINUTES": "0"},
        {"CORS_ALLOWED_ORIGINS": "*"},
        {"CORS_ALLOWED_ORIGINS": "http://app.example.com"},
        {"RESEND_API_KEY": ""},
        {"RESEND_API_KEY": "REPLACE_WITH_RESEND_KEY"},
        {"SENDER_EMAIL": "alerts@example.com"},
    ],
)
def test_production_configuration_rejects_unsafe_values(monkeypatch, overrides):
    with pytest.raises(ValueError):
        _settings(monkeypatch, **overrides)


def test_a_private_trial_can_go_without_email(monkeypatch):
    settings = _settings(monkeypatch, RESEND_API_KEY="", REQUIRE_EMAIL_VERIFICATION="false")

    assert not settings.email_verification_required


def test_keys_left_at_their_example_values_are_named(monkeypatch):
    settings = _settings(
        monkeypatch,
        GEMINI_API_KEY="REPLACE_WITH_GEMINI_KEY",
        FIRECRAWL_API_KEY="your_firecrawl_api_key_here",
        TAVILY_API_KEY="tvly-real",
    )

    assert settings.missing_service_keys == ["GEMINI_API_KEY", "FIRECRAWL_API_KEY"]
