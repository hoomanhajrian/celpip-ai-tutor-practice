"""Signing a profile in from the app: the official CLI's own browser sign-in, tested with fake `claude`
and `agy` programs (no account, no network)."""

import json
import os
import stat
import sys
import textwrap
import time

import pytest
from helpers import local_client

from app import profiles
from app.llm import antigravity, claude_code
from app.main import app
from app.services import signin

FAKE_CLAUDE = textwrap.dedent('''\
    #!{python}
    import json, os, subprocess, sys, time
    args = sys.argv[1:]
    cfg = os.environ.get("CLAUDE_CONFIG_DIR") or os.environ["FAKE_COMPUTER_CFG"]
    marker = os.path.join(cfg, ".fake-login")
    if args == ["--version"]:
        print("2.1.347 (Claude Code)"); sys.exit(0)
    if args[:2] == ["auth", "status"]:
        if os.path.exists(marker):
            same = not os.environ.get("CLAUDE_CONFIG_DIR") or os.environ.get("FAKE_SAME")
            print(json.dumps({{"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "pro",
                              "email": "owner@example.com" if same else "friend@example.com"}}))
        else:
            print(json.dumps({{"loggedIn": False}}))
        sys.exit(0)
    if args[:2] == ["auth", "logout"]:
        if os.path.exists(marker):
            os.remove(marker)
        sys.exit(0)
    if args[:3] == ["auth", "login", "--claudeai"]:
        with open(os.environ["FAKE_LOG"], "w") as log:
            json.dump({{"cfg": os.environ.get("CLAUDE_CONFIG_DIR"), "env_keys": sorted(os.environ)}}, log)
        subprocess.run([os.environ["BROWSER"], os.environ.get("FAKE_URL",
                        "https://claude.com/cai/oauth/authorize?redirect_uri=http%3A%2F%2Flocalhost%3A1234%2Fcallback")])
        print("If the browser didn't open, visit:"); print("https://claude.ai/oauth/authorize?manual-code-page"); sys.stdout.flush()
        for _ in range(400):
            if os.path.exists(os.environ["FAKE_APPROVE"]):
                os.makedirs(cfg, exist_ok=True); open(marker, "w").close(); sys.exit(0)
            time.sleep(0.05)
        sys.exit(1)
    sys.exit(2)
''')

FAKE_AGY = textwrap.dedent('''\
    #!{python}
    import os, subprocess, sys, time
    args = sys.argv[1:]
    home = os.environ["HOME"]
    marker = os.path.join(home, ".fake-login")
    if args == ["--version"]:
        print("agy 1.6.1"); sys.exit(0)
    if args == ["login", "--status"]:
        if not os.path.exists(marker):
            print("Error: not signed in"); sys.exit(1)
        print("Signed in as friend@example.com (Google OAuth)."); sys.exit(0)
    if args == ["logout"]:
        if os.path.exists(marker):
            os.remove(marker)
        sys.exit(0)
    if args == ["login"]:
        url = "https://accounts.google.com/o/oauth2/auth?redirect_uri=http%3A%2F%2Flocalhost%3A4321%2Fauth%2Fcallback"
        subprocess.run(["xdg-open", url])  # agy opens the browser with xdg-open
        print("If the browser doesn't open automatically, visit:"); print(url); sys.stdout.flush()
        for _ in range(400):
            if os.path.exists(os.environ["FAKE_APPROVE"]):
                open(marker, "w").close(); sys.exit(0)
            time.sleep(0.05)
        sys.exit(1)
    sys.exit(2)
''')


def _script(path, body):
    path.write_text(body.format(python=sys.executable))
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


@pytest.fixture
def fakes(monkeypatch, tmp_path):
    monkeypatch.setenv("CELPIP_CLAUDE_CLI", str(_script(tmp_path / "claude", FAKE_CLAUDE)))
    monkeypatch.setenv("CELPIP_AGY_CLI", str(_script(tmp_path / "agy", FAKE_AGY)))
    monkeypatch.setenv("FAKE_COMPUTER_CFG", str(tmp_path / "computer-cfg"))
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "login.json"))
    monkeypatch.setenv("FAKE_APPROVE", str(tmp_path / "approve"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-must-not-reach-the-sign-in")
    monkeypatch.setattr(claude_code, "_status_cache", {})
    monkeypatch.setattr(antigravity, "_status_cache", {})
    monkeypatch.setattr(signin, "_sessions", {})
    friend = profiles.create("Sign-in friend")
    yield tmp_path, friend
    for s in list(signin._sessions.values()):
        signin._stop(s.proc)
    if profiles.get(friend["id"]):
        profiles.delete(friend["id"])


def _wait(kind, until):
    for _ in range(200):
        s = signin.state(kind)
        if until(s):
            return s
        time.sleep(0.05)
    raise AssertionError(f"sign-in state never matched: {signin.state(kind)}")


def test_claude_code_sign_in_runs_in_the_profiles_own_login(fakes):
    tmp, friend = fakes
    with profiles.use(friend):
        assert claude_code.status()["logged_in"] is False
        s = signin.start("claude_code")
        assert s["state"] == "waiting"
        s = _wait("claude_code", lambda s: s["url"])
        # The callback page the CLI asked a browser to open, not the paste-a-code page it prints.
        assert s["url"].startswith("https://claude.com/cai/oauth/authorize") and "localhost" in s["url"]
        (tmp / "approve").write_text("")  # the person signed in in the browser
        s = _wait("claude_code", lambda s: s["state"] != "waiting")
        assert s["state"] == "done" and claude_code.status()["ready"] is True
    log = json.loads((tmp / "login.json").read_text())
    assert log["cfg"] == str(profiles.claude_config_dir(friend))  # its own login folder
    assert not any(k.startswith("ANTHROPIC_") for k in log["env_keys"])


def test_antigravity_sign_in_uses_the_profiles_own_home(fakes):
    tmp, friend = fakes
    with profiles.use(friend):
        signin.start("antigravity")
        s = _wait("antigravity", lambda s: s["url"])
        assert s["url"].startswith("https://accounts.google.com/") and "localhost" in s["url"]
        (tmp / "approve").write_text("")
        s = _wait("antigravity", lambda s: s["state"] != "waiting")
        assert s["state"] == "done" and antigravity.status()["ready"] is True
    assert (profiles.folder(friend) / "antigravity" / ".fake-login").exists()  # the login is in its own folder


def test_an_account_another_profile_uses_is_refused_and_can_be_signed_out(fakes, monkeypatch):
    tmp, friend = fakes
    (tmp / "computer-cfg").mkdir()
    (tmp / "computer-cfg" / ".fake-login").write_text("")  # this computer's own Claude login
    monkeypatch.setenv("FAKE_SAME", "1")
    c = local_client(app, profile=friend["id"])
    assert c.post("/api/signin/claude_code").json()["state"] == "waiting"
    (tmp / "approve").write_text("")
    with profiles.use(friend):
        s = _wait("claude_code", lambda s: s["state"] != "waiting")
    assert s["state"] == "failed" and s["shared_account"] and "same Claude account" in s["message"]
    assert "example.com" not in json.dumps(s)
    health = c.get("/api/health").json()
    assert health["computer_profile"] == "Test" and health["profile"]["id"] == friend["id"]
    out = c.post("/api/signin/claude_code/signout").json()
    assert out["logged_in"] is False
    # The computer's own sign-in is never signed out by the app.
    assert local_client(app).post("/api/signin/claude_code/signout").status_code == 400


def test_cancel_and_untrusted_pages(fakes, monkeypatch):
    _tmp, friend = fakes
    monkeypatch.setenv("FAKE_URL", "https://evil.example/claude.ai/oauth")
    with profiles.use(friend):
        signin.start("claude_code")
        time.sleep(0.6)
        assert signin.state("claude_code")["url"] is None  # only Anthropic's own sign-in pages are opened
        s = signin.cancel("claude_code")
        assert s["state"] == "cancelled"
    assert local_client(app, profile=friend["id"]).post("/api/signin/nope").status_code == 404


def test_antigravity_sign_in_needs_a_desktop_session(fakes, monkeypatch):
    _tmp, friend = fakes
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    r = local_client(app, profile=friend["id"]).post("/api/signin/antigravity")
    assert r.status_code == 400 and "agy login --no-browser" in r.json()["detail"]
