"""Credential selection: `ant auth login` sign-in vs API key. No network, no real credentials."""

import pytest

from app import config
from app.llm import auth, claude


@pytest.fixture
def env(monkeypatch, tmp_path):
    """A fake CLI config dir; no credentials anywhere unless a test adds them."""
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(claude, "_client", None)
    monkeypatch.setattr(claude, "_client_id", None)
    config.update({"claude_auth": "auto"})
    made = []

    class FakeAnthropic:
        def __init__(self, **kwargs):
            made.append(kwargs)

    monkeypatch.setattr(claude.anthropic, "Anthropic", FakeAnthropic)
    yield tmp_path, made
    config.update({"claude_auth": "auto"})


def sign_in(config_dir, profile="default"):
    (config_dir / "configs").mkdir(exist_ok=True)
    (config_dir / "configs" / f"{profile}.json").write_text("{}")


def test_nothing_configured(env):
    info = auth.resolve()
    assert info["method"] == "none" and not info["signed_in"] and not info["key_in_env"]
    with pytest.raises(claude.LLMError, match="ant auth login"):
        claude.client()


def test_signin_is_preferred_and_passed_explicitly(env, monkeypatch):
    cfg, made = env
    sign_in(cfg)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-should-not-be-used")
    info = auth.resolve()
    assert info == {"mode": "auto", "method": "signin", "profile": "default", "signed_in": True, "key_in_env": True}
    claude.client()
    # The profile is passed explicitly so the env key can't shadow it, and the key is never handed over.
    assert made == [{"profile": "default", "max_retries": 3}]


def test_active_profile_pointer_and_env(env, monkeypatch):
    cfg, made = env
    sign_in(cfg, "work")
    (cfg / "active_config").write_text("work\n")
    assert auth.resolve()["profile"] == "work"
    monkeypatch.setenv("ANTHROPIC_PROFILE", "default")
    assert auth.resolve()["method"] == "none"  # 'default' has no config file


def test_unsafe_profile_name_is_rejected(env, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_PROFILE", "../../etc/passwd")
    assert auth.active_profile() is None
    assert auth.resolve()["method"] == "none"


def test_api_key_fallback_and_modes(env, monkeypatch):
    cfg, made = env
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    assert auth.resolve()["method"] == "api_key"
    claude.client()
    assert made[-1] == {"api_key": "sk-ant-test", "max_retries": 3}

    config.update({"claude_auth": "signin"})  # sign-in only: the key is ignored
    assert auth.resolve()["method"] == "none"
    with pytest.raises(claude.LLMError, match="Not signed in"):
        claude.client()

    sign_in(cfg)
    config.update({"claude_auth": "api_key"})  # key only, even though signed in
    assert auth.resolve()["method"] == "api_key"


def test_signing_in_needs_no_restart(env):
    cfg, made = env
    with pytest.raises(claude.LLMError):
        claude.client()
    sign_in(cfg)
    claude.client()
    assert made == [{"profile": "default", "max_retries": 3}]


def test_invalid_mode_is_not_saved(env):
    config.update({"claude_auth": "something-else"})
    assert config.get("claude_auth") == "auto"


def test_signin_errors_tell_user_to_sign_in_again(env):
    cfg, _ = env
    sign_in(cfg)
    claude.client()
    err = claude._friendly(claude.anthropic.CredentialsError("refresh token expired"), "claude-opus-5-5")
    assert "ant auth login" in str(err)


def test_health_reports_method_without_secrets(env, monkeypatch):
    from helpers import local_client

    from app.main import app

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-value")
    body = local_client(app).get("/api/health").json()
    assert body["claude_ready"] is True
    assert body["claude_auth"]["method"] == "api_key"
    assert "sk-ant-secret-value" not in str(body)


def test_real_sdk_sends_signin_token_not_env_key(monkeypatch, tmp_path):
    """End to end with the real SDK and a throwaway fake profile against a local fake API."""
    import json
    import os
    import threading
    import time
    from http.server import BaseHTTPRequestHandler, HTTPServer

    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            seen["auth"] = self.headers.get("Authorization")
            seen["x-api-key"] = self.headers.get("x-api-key")
            body = json.dumps({"data": [{"id": "claude-opus-5-5", "type": "model", "display_name": "Opus",
                                         "created_at": "2026-01-01T00:00:00Z"}],
                               "has_more": False, "first_id": None, "last_id": None}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        (tmp_path / "configs").mkdir()
        (tmp_path / "credentials").mkdir(mode=0o700)
        (tmp_path / "configs" / "default.json").write_text(json.dumps(
            {"authentication": {"type": "user_oauth"}, "base_url": f"http://127.0.0.1:{server.server_port}"}))
        os.chmod(tmp_path / "configs" / "default.json", 0o644)
        creds = tmp_path / "credentials" / "default.json"
        creds.write_text(json.dumps({"access_token": "fake-signin-token", "expires_at": int(time.time()) + 3600}))
        os.chmod(creds, 0o600)

        for var in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_BASE_URL"):
            monkeypatch.delenv(var, raising=False)
        monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-stray-key")
        monkeypatch.setattr(claude, "_client", None)
        monkeypatch.setattr(claude, "_client_id", None)
        config.update({"claude_auth": "auto"})

        assert claude.list_models() == ["claude-opus-5-5"]
        assert seen["auth"] == "Bearer fake-signin-token"
        assert seen["x-api-key"] is None
    finally:
        server.shutdown()
        monkeypatch.setattr(claude, "_client", None)
        monkeypatch.setattr(claude, "_client_id", None)


def test_low_credit_balance_is_explained(env):
    import httpx

    cfg, _ = env
    sign_in(cfg)
    claude.client()
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    resp = httpx.Response(400, request=req)
    e = claude.anthropic.BadRequestError(
        "Your credit balance is too low to access the Anthropic API.", response=resp, body=None)
    msg = str(claude._friendly(e, "claude-opus-5-5"))
    assert "No Claude API credits" in msg and "signed in to" in msg
