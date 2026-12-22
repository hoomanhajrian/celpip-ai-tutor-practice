"""Gemini through the Antigravity CLI, tested against a fake `agy` program (no Google account, no network)."""

import json
import os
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
    own = os.environ["HOME"] != os.environ["FAKE_OWNER_HOME"]  # a profile's own login (HOME is its folder)
    if args == ["login", "--status"]:
        if os.environ.get("FAKE_AGY_LOGGED_OUT") or (own and not os.path.exists(os.path.join(os.environ["HOME"], ".fake-login"))):
            print("Error: not signed in; run 'agy login' to sign in"); sys.exit(1)
        who = "owner" if not own or os.environ.get("FAKE_SAME") else "friend-" + os.path.basename(os.path.dirname(os.environ["HOME"]))
        print(f"Signed in as {{who}}@example.com (Google OAuth)."); sys.exit(0)
    if args and args[0] == "--no-server":
        args = args[1:]
    if args[:3] == ["conversations", "clean", "--yes"]:
        open(os.environ["FAKE_AGY_LOG"] + ".cleaned", "w").write(" ".join(args[3:])); sys.exit(0)
    if args == ["models"]:
        print("Fetching available models...")  # the real CLI: tab-separated (1.6.1)
        print("gemini-4-neon-high\tGemini Neon (High)")
        print("gemini-helium-medium          Gemini Helium (Medium)")  # as in Google's docs
        print("Orchestrator (Neon)\tOrchestrator (Neon)")
        sys.exit(0)
    stdin = sys.stdin.read()
    if "image generation tool" in stdin:  # the image tool saves its picture in agy's own folder, not where asked
        conv, sub = "11111111-2222-3333-4444-555555555555", "66666666-7777-8888-9999-000000000000"
        brain = os.path.join(os.environ["HOME"], ".gemini", "antigravity-cli", "brain")
        for c in (conv, sub):
            os.makedirs(os.path.join(brain, c), exist_ok=True)
        if not os.environ.get("FAKE_NO_IMAGE"):
            with open(os.path.join(brain, conv, "park_scene_1797911254039.jpg"), "wb") as f:
                f.write(bytes([255, 216, 255, 224]) + b"0" * 100)
        with open(os.environ["FAKE_AGY_LOG"], "w") as log:
            json.dump({{"args": sys.argv[1:], "stdin": stdin, "home": os.environ["HOME"]}}, log)
        print(json.dumps({{"event": "step_update", "step_update": {{"tool_name": "invoke_subagent",
                          "subagent_info": {{"subagents": [{{"conversation_id": sub, "type_name": "image-generator"}}]}}}}}}))
        print(json.dumps({{"event": "result", "result": {{"conversation_id": conv, "status": "SUCCESS", "response": "DONE",
                          "usage": {{"input_tokens": 5, "output_tokens": 7}}}}}}))
        sys.exit(0)
    with open(os.environ["FAKE_AGY_LOG"], "w") as log:
        json.dump({{"args": sys.argv[1:], "stdin": stdin, "cwd": os.getcwd(), "env_keys": sorted(os.environ),
                   "home": os.environ["HOME"], "dbus": os.environ.get("DBUS_SESSION_BUS_ADDRESS")}}, log)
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
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "owner-config"))
    monkeypatch.setenv("FAKE_OWNER_HOME", os.environ["HOME"])
    monkeypatch.setattr(antigravity, "_status_cache", {})
    monkeypatch.setattr(antigravity, "_models_cache", {})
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
    assert call["home"] == os.environ["HOME"]  # this computer's own sign-in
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
    assert call["cwd"] == str(antigravity.work_dir(None)) and not antigravity.work_dir(None).is_relative_to(db.BASE_DIR)
    # The call's conversation is removed from agy's local history afterwards.
    assert (log.parent / "log.json.cleaned").read_text() == "c1"
    row = db.query_one("SELECT * FROM usage WHERE purpose='test-agy' ORDER BY id DESC")
    assert row["provider"] == "antigravity" and row["model"] == "gemini-4-neon-high" and row["cost_usd"] is None
    assert row["input_tokens"] == 12 and row["output_tokens"] == 38 and row["cache_read_tokens"] == 4


def test_without_a_chosen_model_the_app_picks_one_so_results_can_name_it(fake_agy):
    log, _ = fake_agy
    config.update({"agy_model": ""})
    _parsed, usage = claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")
    args = json.loads(log.read_text())["args"]
    assert args[args.index("--model") + 1] == "gemini-4-neon-high" and usage["model"] == "gemini-4-neon-high"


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
    monkeypatch.setattr(antigravity, "_status_cache", {})
    with pytest.raises(claude.LLMError, match="agy login"):
        claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")


def test_not_installed(monkeypatch, tmp_path):
    monkeypatch.setenv("CELPIP_AGY_CLI", str(tmp_path / "missing"))
    monkeypatch.setattr(antigravity, "_status_cache", {})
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


@pytest.fixture
def friend_profile():
    other = profiles.create("Gemini friend")
    yield other
    if profiles.get(other["id"]):
        profiles.delete(other["id"])


def test_each_profile_signs_in_with_its_own_google_account(fake_agy, friend_profile):
    """Another profile runs agy with its own HOME and the keyring out of reach, so its login is its own."""
    log, _ = fake_agy
    home = profiles.folder(friend_profile) / "antigravity"
    with profiles.use(friend_profile):
        config.update({"claude_backend": "antigravity"})
        info = antigravity.status()
        assert info["allowed"] and info["own_login"] and not info["logged_in"]
        cmd = antigravity.login_command()
        assert f"HOME={home}" in cmd and "DBUS_SESSION_BUS_ADDRESS=unix:path=" in cmd and cmd.endswith("agy login --no-browser")
        assert cmd in info["problem"]
        with pytest.raises(claude.LLMError, match="isn't signed in"):
            claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")
        (home / ".fake-login").write_text("")  # the friend ran the command and signed in
        assert antigravity.status(refresh=True)["ready"] is True
        parsed, _ = claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")
        assert parsed.correct is True
    call = json.loads(log.read_text())
    assert call["home"] == str(home) and call["dbus"] == f"unix:path={home / 'no-keyring'}"
    assert call["args"][0] == "--no-server"  # never attaches to a shared agy server signed in as someone else
    assert "XDG_CONFIG_HOME" not in call["env_keys"]  # config follows the profile's HOME
    assert call["cwd"] == str(antigravity.work_dir(home)) != str(antigravity.work_dir(None))


def test_two_profiles_on_one_google_account_are_refused(fake_agy, friend_profile, monkeypatch):
    home = profiles.folder(friend_profile) / "antigravity"
    home.mkdir(parents=True)
    (home / ".fake-login").write_text("")
    monkeypatch.setenv("FAKE_SAME", "1")
    with profiles.use(friend_profile):
        info = antigravity.status()
    assert info["ready"] is False and "same Google account" in info["problem"] and "Test" in info["problem"]
    assert "example.com" not in json.dumps(info)  # the account itself is never shown
    assert antigravity.status()["ready"] is True  # this computer's own profile is fine


def test_without_separate_logins_only_the_computer_profile_can_use_it(fake_agy, friend_profile, monkeypatch):
    """macOS and Windows: agy always uses the system keychain, so one Google sign-in per computer account."""
    monkeypatch.setattr(antigravity, "OWN_LOGIN_SUPPORTED", False)
    with profiles.use(friend_profile):
        config.update({"claude_backend": "antigravity"})
        assert antigravity.status()["ready"] is False and not antigravity.allowed()
        with pytest.raises(claude.LLMError, match="one Google sign-in"):
            claude.generate(DrillCheck, "S", "U", effort="low", purpose="t")
    new = profiles.create("Copy of agy")
    try:
        with profiles.use(new):
            assert config.get("claude_backend") == "claude_code"  # never inherits what it can't use
    finally:
        profiles.delete(new["id"])
    try:
        profiles.update(friend_profile["id"], computer_login=True)
        with profiles.use(profiles.get("00000001")):
            assert config.get("claude_backend") == "claude_code"  # lost the computer's sign-in
    finally:
        profiles.update("00000001", computer_login=True)
        with profiles.use(profiles.get("00000001")):
            config.update({"claude_backend": "antigravity", "claude_auth": "auto"})


def test_new_profiles_keep_antigravity_where_they_can_sign_in(fake_agy):
    new = profiles.create("Copy of agy")
    try:
        with profiles.use(new):
            assert config.get("claude_backend") == "antigravity"  # they sign in with their own Google account
    finally:
        profiles.delete(new["id"])


def test_deleting_a_profile_removes_its_google_login(fake_agy, friend_profile):
    home = profiles.folder(friend_profile) / "antigravity"
    home.mkdir(parents=True)
    (home / ".fake-login").write_text("")
    profiles.delete(friend_profile["id"])
    assert not home.exists()
    assert "antigravity" in profiles._LEGACY_ENTRIES and "claude-code" in profiles._LEGACY_ENTRIES


@pytest.fixture
def fake_home(fake_agy, monkeypatch, tmp_path):
    """This computer's HOME, for agy's own folders (never the real one in tests)."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("FAKE_OWNER_HOME", str(home))
    return home


def test_gemini_makes_the_speaking_picture_and_cleans_up(fake_agy, fake_home):
    log, _ = fake_agy
    data, suffix, usage = claude.make_image("A busy park on a sunny morning.", purpose="draw-scene")
    assert data.startswith(bytes([255, 216, 255])) and suffix == ".jpg"
    assert usage["provider"] == "antigravity" and usage["model"] == "gemini-4-neon-high"
    call = json.loads(log.read_text())
    settings = json.loads(call["args"][call["args"].index("--settings") + 1])
    assert {"command(*)", "write_file(*)", "read_url(*)", "execute_url(*)", "mcp(*)"} <= set(settings["permissions"]["deny"])
    assert "A busy park on a sunny morning." in json.loads(call["stdin"])["message"]["content"]
    brain = fake_home / ".gemini" / "antigravity-cli" / "brain"
    assert brain.is_dir() and list(brain.iterdir()) == []  # its conversation and sub-conversation folders are gone


def test_no_picture_means_words(fake_agy, fake_home, monkeypatch):
    monkeypatch.setenv("FAKE_NO_IMAGE", "1")
    with pytest.raises(claude.LLMError, match="described in words"):
        claude.make_image("A park.", purpose="draw-scene")


def _speaking_task(*a, **k):
    from app.schemas import SpeakingTaskGen
    return SpeakingTaskGen(title="Park", instructions="Describe the scene.", requirements=["Describe people"],
                           scene_description="A busy park with a man and his dog.", options=[], third_option=None), {}


def test_speaking_pictures_come_from_gemini_and_words_from_claude(fake_agy, monkeypatch):
    from app.services import generation

    class Job:
        def progress(self, *a):
            pass

    monkeypatch.setattr(claude, "generate", _speaking_task)
    monkeypatch.setattr(claude, "make_image", lambda d, **k: (bytes([255, 216, 255, 224]) + b"x", ".jpg", {}))
    task_id = generation.create_placeholder("s3")
    generation._gen_speaking(Job(), "s3", task_id)
    payload = db.query_one("SELECT payload FROM tasks WHERE id=?", (task_id,))["payload"]
    assert payload["image"] == f"task_{task_id}.jpg" and payload["image_by"] == "Gemini"
    assert (db.image_dir() / payload["image"]).read_bytes().startswith(bytes([255, 216, 255]))

    config.update({"claude_backend": "claude_code"})
    monkeypatch.setattr(claude, "make_image", lambda *a, **k: pytest.fail("Claude doesn't make pictures"))
    task_id = generation.create_placeholder("s3")
    generation._gen_speaking(Job(), "s3", task_id)
    payload = db.query_one("SELECT payload FROM tasks WHERE id=?", (task_id,))["payload"]
    assert "image" not in payload and payload["scene_description"].startswith("A busy park")

