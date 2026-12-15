"""Claude Code backend, tested against a fake `claude` program (no subscription usage, no network)."""

import json
import stat
import sys
import textwrap

import pytest

from app import config, db
from app.llm import claude, claude_code
from app.schemas import DrillCheck

FAKE = textwrap.dedent('''\
    #!{python}
    import json, os, sys
    args = sys.argv[1:]
    if args == ["--version"]:
        print(os.environ.get("FAKE_CC_VERSION", "2.1.347") + " (Claude Code)")
        sys.exit(0)
    if args[:2] == ["auth", "status"]:
        print(os.environ.get("FAKE_CC_AUTH") or json.dumps({{
            "loggedIn": True, "authMethod": "claude.ai", "email": "someone@example.com",
            "orgId": "org-1", "subscriptionType": "pro"}}))
        sys.exit(0)
    prompt_file = args[args.index("--system-prompt-file") + 1]
    with open(os.environ["FAKE_CC_LOG"], "w") as log:
        json.dump({{"args": args, "stdin": sys.stdin.read(), "cwd": os.getcwd(),
                   "system": open(prompt_file).read(), "system_file": prompt_file,
                   "env_keys": sorted(os.environ)}}, log)
    print(open(os.environ["FAKE_CC_RESPONSE"]).read())
''')

OK_RESPONSE = {
    "type": "result", "subtype": "success", "is_error": False, "stop_reason": "tool_use",
    "result": "", "structured_output": {"correct": True, "feedback": "Good.", "better_version": "Fine."},
    "usage": {"input_tokens": 10, "output_tokens": 20, "cache_read_input_tokens": 5, "cache_creation_input_tokens": 100},
    "modelUsage": {"claude-opus-5-5": {}}, "total_cost_usd": 0.01,
}


@pytest.fixture
def fake_cc(monkeypatch, tmp_path):
    script = tmp_path / "claude"
    script.write_text(FAKE.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    log, response = tmp_path / "log.json", tmp_path / "response.json"
    response.write_text(json.dumps(OK_RESPONSE))
    monkeypatch.setenv("CELPIP_CLAUDE_CLI", str(script))
    monkeypatch.setenv("FAKE_CC_LOG", str(log))
    monkeypatch.setenv("FAKE_CC_RESPONSE", str(response))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-must-not-reach-claude-code")
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setattr(claude_code, "_status_cache", None)
    config.update({"claude_backend": "claude_code", "claude_model": "claude-opus-5-5"})

    def set_response(data):
        response.write_text(json.dumps(data))

    yield log, set_response
    config.update({"claude_backend": "api"})
    claude_code._status_cache = None


def test_generate_runs_claude_code_safely(fake_cc):
    log, _ = fake_cc
    parsed, usage = claude.generate(DrillCheck, "RUBRIC TEXT", "the user prompt", effort="high", purpose="test-cc")
    assert parsed == DrillCheck(correct=True, feedback="Good.", better_version="Fine.")

    call = json.loads(log.read_text())
    args = call["args"]
    assert args[0] == "-p" and call["stdin"] == "the user prompt" and call["system"] == "RUBRIC TEXT"
    for flag, value in [("--tools", ""), ("--setting-sources", ""), ("--model", "claude-opus-5-5"),
                        ("--effort", "high"), ("--output-format", "json")]:
        assert args[args.index(flag) + 1] == value
    for flag in ("--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"):
        assert flag in args
    schema = json.loads(args[args.index("--json-schema") + 1])
    assert set(schema["properties"]) == {"correct", "feedback", "better_version"}
    # Runs from the app's own empty folder; the temporary rubric file is cleaned up.
    assert call["cwd"].endswith("claude_code")
    assert not __import__("os").path.exists(call["system_file"])
    # No API key or parent Claude Code session variables reach the CLI.
    assert not any(k.startswith("ANTHROPIC_") or k == "CLAUDECODE" for k in call["env_keys"])

    assert usage["provider"] == "claude_code" and usage["cost_usd"] is None
    row = db.query_one("SELECT * FROM usage WHERE purpose='test-cc' ORDER BY id DESC LIMIT 1")
    assert row["provider"] == "claude_code" and row["output_tokens"] == 20 and row["cost_usd"] is None


def test_generate_text_and_models(fake_cc):
    _, set_response = fake_cc
    set_response({**OK_RESPONSE, "structured_output": None, "result": "<svg></svg>"})
    text, _ = claude.generate_text("draw", "a park", effort="low", purpose="test-svg")
    assert text == "<svg></svg>"
    assert claude.list_models() == claude_code.MODELS


def test_usage_limit_is_explained(fake_cc):
    _, set_response = fake_cc
    set_response({"type": "result", "subtype": "success", "is_error": True, "api_error_status": 429,
                  "result": "You've hit your limit · resets 3pm"})
    with pytest.raises(claude.LLMError, match="usage limit.*resets 3pm"):
        claude.generate(DrillCheck, "s", "u", effort="low", purpose="t")


def test_bad_output_is_a_friendly_error(fake_cc):
    _, set_response = fake_cc
    set_response({**OK_RESPONSE, "structured_output": {"correct": "maybe"}})
    with pytest.raises(claude.LLMError, match="unexpected format"):
        claude.generate(DrillCheck, "s", "u", effort="low", purpose="t")


def test_old_version_and_logged_out_are_reported(fake_cc, monkeypatch):
    monkeypatch.setenv("FAKE_CC_VERSION", "2.1.203")
    st = claude_code.status(refresh=True)
    assert not st["ready"] and "claude update" in st["problem"]
    with pytest.raises(claude.LLMError, match="claude update"):
        claude.generate(DrillCheck, "s", "u", effort="low", purpose="t")

    monkeypatch.setenv("FAKE_CC_VERSION", "2.1.347")
    monkeypatch.setenv("FAKE_CC_AUTH", json.dumps({"loggedIn": False}))
    st = claude_code.status(refresh=True)
    assert not st["ready"] and "/login" in st["problem"]

    monkeypatch.setenv("FAKE_CC_AUTH", json.dumps({"loggedIn": True, "authMethod": "api_key"}))
    assert "not a claude.ai subscription" in claude_code.status(refresh=True)["problem"]


def test_missing_cli(monkeypatch, tmp_path):
    monkeypatch.setenv("CELPIP_CLAUDE_CLI", str(tmp_path / "nope"))
    monkeypatch.setattr(claude_code, "_status_cache", None)
    st = claude_code.status(refresh=True)
    assert not st["found"] and "isn't installed" in st["problem"]
    claude_code._status_cache = None


def test_health_shows_claude_code_without_personal_details(fake_cc):
    from helpers import local_client

    from app.main import app

    body = local_client(app).get("/api/health").json()
    assert body["claude_backend"] == "claude_code" and body["claude_ready"] is True
    assert body["claude_code"]["subscription"] == "pro" and body["claude_code"]["version"] == "2.1.347"
    assert "someone@example.com" not in json.dumps(body) and "org-1" not in json.dumps(body)


def test_invalid_backend_is_not_saved(fake_cc):
    config.update({"claude_backend": "gemini"})
    assert config.get("claude_backend") == "claude_code"
