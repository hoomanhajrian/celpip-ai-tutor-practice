"""Gemini through the Antigravity CLI, tested against a fake `agy` program (no Google account, no network)."""

import json
import stat
import sys
import textwrap

import pytest
from helpers import local_client

from app import config, db, profiles
from app.llm import antigravity, claude
from app.main import app
from app.schemas import DrillCheck

FAKE = textwrap.dedent('''\
    #!{python}
    import json, os, sys
    args = sys.argv[1:]
    if args == ["--version"]:
        print("agy 1.6.2"); sys.exit(0)
    if args == ["login", "--status"]:
        sys.exit(1 if os.environ.get("FAKE_AGY_LOGGED_OUT") else 0)
    if args[:3] == ["conversations", "clean", "--yes"]:
        open(os.environ["FAKE_AGY_LOG"] + ".cleaned", "w").write(" ".join(args[3:])); sys.exit(0)
    if args == ["models"]:
        print("Fetching available models...")  # the real CLI: tab-separated (1.6.1)
        print("gemini-4-neon-high\tGemini Neon (High)")
        print("gemini-helium-medium          Gemini Helium (Medium)")  # as in Google's docs
        print("Orchestrator (Neon)\tOrchestrator (Neon)")
        sys.exit(0)
    stdin = sys.stdin.read()
    with open(os.environ["FAKE_AGY_LOG"], "w") as log:
        json.dump({{"args": args, "stdin": stdin, "cwd": os.getcwd(), "env_keys": sorted(os.environ)}}, log)
    print(json.dumps({{"event": "init", "init": {{"cwd": os.getcwd(), "tools": []}}}}))
    print(json.dumps({{"event": "step_update", "step_update": {{"text_delta": "..."}}}}))
    print(json.dumps({{"event": "result", "result": json.loads(open(os.environ["FAKE_AGY_RESULT"]).read())}}))
''')

OK = {"conversation_id": "c1", "status": "SUCCESS", "response": "",
      "structured_output": {"correct": True, "feedback": "Good.", "better_version": "Fine."},
      "usage": {"input_tokens": 12, "output_tokens": 30, "thinking_tokens": 8, "cache_read_tokens": 4, "total_tokens": 54}}


@pytest.fixture
def fake_agy(monkeypatch, tmp_path):
    script = tmp_path / "agy"
    script.write_text(FAKE.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    log, result = tmp_path / "log.json", tmp_path / "result.json"
    result.write_text(json.dumps(OK))
    monkeypatch.setenv("CELPIP_AGY_CLI", str(script))
    monkeypatch.setenv("FAKE_AGY_LOG", str(log))
    monkeypatch.setenv("FAKE_AGY_RESULT", str(result))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("GEMINI_API_KEY", "must-not-reach-agy")
    monkeypatch.setenv("AGY_ADC_AUTH", "true")
    monkeypatch.setattr(antigravity, "_status_cache", None)
    monkeypatch.setattr(antigravity, "_models_cache", None)
    config.update({"claude_backend": "antigravity", "agy_model": "gemini-4-neon-high"})

    def set_result(data):
        result.write_text(json.dumps(data))

    yield log, set_result
    config.update({"claude_backend": "api", "agy_model": ""})


def test_generate_runs_agy_headless_with_every_tool_denied(fake_agy):
    log, _ = fake_agy
    parsed, usage = claude.generate(DrillCheck, "RUBRIC TEXT", "the user prompt", effort="high", purpose="test-agy")
    assert parsed == DrillCheck(correct=True, feedback="Good.", better_version="Fine.")
    call = json.loads(log.read_text())
    args = call["args"]
    assert args[0] == "--print="  # print mode; the prompt itself goes on stdin
    for flag, value in [("--input-format", "stream-json"), ("--output-format", "stream-json"), ("--model", "gemini-4-neon-high")]:
        assert args[args.index(flag) + 1] == value
    assert "--disable-slash-commands" in args
    settings = json.loads(args[args.index("--settings") + 1])
    assert settings["toolPermission"] == "strict" and settings["agentMode"] == ""
    assert set(settings["permissions"]["deny"]) == {"read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)",
                                                    "command(*)", "mcp(*)"}
    schema = json.loads(args[args.index("--json-schema") + 1])
    assert set(schema["properties"]) == {"correct", "feedback", "better_version"}
    # The prompt goes on stdin (no length limit), the rubric first.
    sent = json.loads(call["stdin"])
    assert sent["event"] == "user"
    content = sent["message"]["content"]
    assert content.index("RUBRIC TEXT") < content.index("the user prompt") and "Do not use any tools" in content
    # Always the Google sign-in: no API key or Cloud project switch reaches the CLI.
    assert "GEMINI_API_KEY" not in call["env_keys"] and "AGY_ADC_AUTH" not in call["env_keys"]
    # Runs from its own empty folder outside the project, so no repository AGENTS.md / GEMINI.md is read.
    assert call["cwd"] == str(antigravity.work_dir()) and not antigravity.work_dir().is_relative_to(db.BASE_DIR)
    # The call's conversation is removed from agy's local history afterwards.
    assert (log.parent / "log.json.cleaned").read_text() == "c1"
    row = db.query_one("SELECT * FROM usage WHERE purpose='test-agy' ORDER BY id DESC")
    assert row["provider"] == "antigravity" and row["model"] == "gemini-4-neon-high" and row["cost_usd"] is None
    assert row["input_tokens"] == 12 and row["output_tokens"] == 38 and row["cache_read_tokens"] == 4


def test_text_answers_and_fenced_json(fake_agy):
    _, set_result = fake_agy
    set_result({**OK, "structured_output": None, "response": '```json\n{"correct": false, "feedback": "x", "better_version": "y"}\n```'})
    parsed, _ = claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")
    assert parsed.correct is False and parsed.better_version == "y"
    set_result({**OK, "structured_output": None, "response": "<svg></svg>"})
    text, _ = claude.generate_text("S", "U", effort="low", purpose="t")
    assert text == "<svg></svg>"


def test_errors_are_explained(fake_agy, monkeypatch):
    _, set_result = fake_agy
    set_result({"conversation_id": "", "status": "ERROR", "response": "", "error": "RESOURCE_EXHAUSTED: weekly quota"})
    with pytest.raises(claude.LLMError, match="usage limit"):
        claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")
    set_result({"conversation_id": "", "status": "ERROR", "response": "", "error": "invalid model selection"})
    with pytest.raises(claude.LLMError, match="Pick another model"):
        claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")
    monkeypatch.setenv("FAKE_AGY_LOGGED_OUT", "1")
    monkeypatch.setattr(antigravity, "_status_cache", None)
    with pytest.raises(claude.LLMError, match="agy login"):
        claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")


def test_not_installed(monkeypatch, tmp_path):
    monkeypatch.setenv("CELPIP_AGY_CLI", str(tmp_path / "missing"))
    monkeypatch.setattr(antigravity, "_status_cache", None)
    info = antigravity.status()
    assert info["found"] is False and antigravity.INSTALL_COMMAND in info["problem"]


def test_models_health_and_settings(fake_agy):
    c = local_client(app)
    body = c.get("/api/models").json()
    assert body["backend"] == "antigravity"
    assert body["models"] == ["gemini-4-neon-high", "gemini-helium-medium"]
    assert body["names"]["gemini-helium-medium"] == "Gemini Helium (Medium)"
    health = c.get("/api/health").json()
    assert health["claude_backend"] == "antigravity" and health["claude_ready"] is True
    assert health["antigravity"]["version"] == "1.6.2" and health["antigravity_allowed"] is True
    assert c.put("/api/settings", json={"agy_model": "--dangerously-skip-permissions"}).json()["settings"]["agy_model"] == "gemini-4-neon-high"
    assert c.put("/api/settings", json={"agy_model": "Orchestrator (Neon)"}).json()["settings"]["agy_model"] == "Orchestrator (Neon)"


def test_only_the_computer_profile_can_use_it(fake_agy):
    """agy has one Google sign-in per computer account, and Google doesn't allow sharing a plan."""
    other = profiles.create("Gemini friend")
    try:
        with profiles.use(other):
            config.update({"claude_backend": "antigravity"})
            assert antigravity.status()["ready"] is False and not antigravity.allowed()
            with pytest.raises(claude.LLMError, match="only works in the profile"):
                claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")
        # Moving this computer's sign-ins away from a profile on Antigravity switches it back to Claude.
        profiles.update(other["id"], computer_login=True)
        with profiles.use(profiles.get(other["id"])):
            assert antigravity.allowed()
        me = profiles.get("00000001")
        with profiles.use(me):
            assert config.get("claude_backend") == "claude_code"
    finally:
        profiles.update("00000001", computer_login=True)
        with profiles.use(profiles.get("00000001")):
            config.update({"claude_backend": "antigravity", "claude_auth": "auto"})
        profiles.delete(other["id"])


def test_new_profiles_never_inherit_antigravity(fake_agy):
    new = profiles.create("Copy of agy")
    try:
        with profiles.use(new):
            assert config.get("claude_backend") == "claude_code"
    finally:
        profiles.delete(new["id"])
