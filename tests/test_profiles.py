"""Profiles: separate data per person, choosing and switching, and a separate Claude account per profile."""

import json
import re
import stat
import sys
import textwrap
import time

import pytest
from helpers import TEST_PROFILE, local_client

from app import config, db, profiles
from app.llm import auth, claude_code
from app.main import app
from app.services import generation

FAKE_CLAUDE = textwrap.dedent('''\
    #!{python}
    import json, os, sys
    if sys.argv[1:] == ["--version"]:
        print("2.1.347 (Claude Code)"); sys.exit(0)
    if sys.argv[1:3] == ["auth", "status"]:
        own = os.environ.get("CLAUDE_CONFIG_DIR")
        email = "owner@example.com" if not own or os.environ.get("FAKE_SAME") else "friend@example.com"
        print(json.dumps({{"loggedIn": True, "authMethod": "claude.ai", "email": email, "subscriptionType": "pro"}}))
        sys.exit(0)
    sys.exit(1)
''')


@pytest.fixture
def friend():
    """A second profile, created through the API like the app does, and removed afterwards."""
    c = local_client(app, profile=None)
    r = c.post("/api/profiles", json={"name": "Friend"})
    assert r.status_code == 200, r.text
    profile = r.json()["profile"]
    assert c.cookies.get("celpip_profile") == profile["id"]  # creating a profile also chooses it
    yield c, profiles.get(profile["id"])
    if profiles.get(profile["id"]):
        profiles.delete(profile["id"])


def test_api_needs_a_chosen_profile():
    c = local_client(app, profile=None)
    r = c.get("/api/tasks?section=writing")
    assert r.status_code == 401 and r.json()["code"] == "no_profile"
    assert c.get("/media/images/x.svg").status_code == 401
    body = c.get("/api/profiles").json()
    assert body["current"] is None and any(p["id"] == TEST_PROFILE for p in body["profiles"])
    assert local_client(app, profile="deadbeef").get("/api/health").status_code == 401  # unknown profile


def test_launcher_check_needs_no_profile():
    """The desktop launcher asks the app whether it's running before anyone has chosen a profile."""
    launcher = (db.BASE_DIR / "launch.sh").read_text()
    paths = set(re.findall(r'"\$URL(/[^"]*)"', launcher))
    assert paths == {"/api/ping"}
    r = local_client(app, profile=None).get("/api/ping")
    assert r.status_code == 200 and r.json()["ok"] is True


def test_profiles_keep_data_apart(friend):
    c, prof = friend
    me = local_client(app)
    assert (profiles.folder(prof) / "celpip.db").is_file()
    c.put("/api/settings", json={"target_level": 7})
    assert c.get("/api/settings").json()["settings"]["target_level"] == 7
    assert me.get("/api/settings").json()["settings"]["target_level"] == 9
    # Media files are served from the chosen profile's own folder only.
    (profiles.folder(prof) / "images" / "only-friend.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    assert c.get("/media/images/only-friend.svg").status_code == 200
    assert me.get("/media/images/only-friend.svg").status_code == 404
    assert c.get("/media/images/..%2Fcelpip.db").status_code == 404


def test_background_jobs_run_for_the_profile_that_started_them(friend, monkeypatch):
    c, prof = friend

    def fake_generation(job, kind, task_id):
        db.execute("UPDATE tasks SET status='ready', title='Friend task' WHERE id=?", (task_id,))
        return {}
    monkeypatch.setattr(generation, "run_generation", fake_generation)
    job = c.post("/api/tasks/generate", json={"kind": "w1"}).json()["job_id"]
    for _ in range(100):
        if c.get(f"/api/jobs/{job}").json()["status"] == "done":
            break
        time.sleep(0.05)
    assert [t["title"] for t in c.get("/api/tasks?section=writing").json()] == ["Friend task"]
    assert "Friend task" not in [t["title"] for t in local_client(app).get("/api/tasks?section=writing").json()]


def test_a_tab_of_another_profile_cannot_write(friend):
    c, prof = friend
    r = c.put("/api/settings", json={"target_level": 8}, headers={"x-celpip-profile": TEST_PROFILE})
    assert r.status_code == 409 and r.json()["code"] == "profile_changed"
    assert c.put("/api/settings", json={"target_level": 8}, headers={"x-celpip-profile": prof["id"]}).status_code == 200


def test_new_profiles_get_their_own_claude_account(friend):
    c, prof = friend
    assert prof["computer_login"] is False
    me = profiles.get(TEST_PROFILE)
    with profiles.use(me):
        assert profiles.claude_config_dir() is None and auth.login_command() == "ant auth login"
        assert claude_code.login_command() == "claude"
    with profiles.use(prof):
        own = profiles.claude_config_dir()
        assert own == profiles.folder(prof) / "claude-code"
        assert claude_code.child_env()["CLAUDE_CONFIG_DIR"] == str(own)
        assert f'CLAUDE_CONFIG_DIR="{own}" claude' in claude_code.login_command()
        assert auth.active_profile() == f"celpip-{prof['id']}"
        assert auth.login_command() == f"ant --profile celpip-{prof['id']} auth login"
        # Never someone else's API key by default.
        assert config.get("claude_auth") == "signin"


def test_settings_are_copied_from_the_computer_profile():
    me = profiles.get(TEST_PROFILE)
    with profiles.use(me):
        config.update({"claude_model": "claude-sonnet-5-5"})
    try:
        new = profiles.create("Copy check")
        with profiles.use(new):
            assert config.get("claude_model") == "claude-sonnet-5-5" and config.get("bank_autofill") is False
        profiles.delete(new["id"])
    finally:
        with profiles.use(me):
            config.update({"claude_model": "claude-opus-5-5"})


def test_two_profiles_on_one_claude_account_are_refused(friend, monkeypatch, tmp_path):
    c, prof = friend
    script = tmp_path / "claude"
    script.write_text(FAKE_CLAUDE.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("CELPIP_CLAUDE_CLI", str(script))
    monkeypatch.setattr(claude_code, "_status_cache", {})
    with profiles.use(prof):
        assert claude_code.status()["ready"] is True  # a different account: fine
    monkeypatch.setenv("FAKE_SAME", "1")
    monkeypatch.setattr(claude_code, "_status_cache", {})
    with profiles.use(prof):
        info = claude_code.status()
    assert info["ready"] is False and "same Claude account" in info["problem"] and "Test" in info["problem"]
    assert "example.com" not in json.dumps(info)  # the account itself is never shown
    with profiles.use(profiles.get(TEST_PROFILE)):
        assert claude_code.status()["ready"] is True  # the computer's own profile is fine


def test_names_and_the_computer_login_rules(friend):
    c, prof = friend
    assert c.post("/api/profiles", json={"name": "  friend "}).status_code == 400  # same name
    assert c.post("/api/profiles", json={"name": "  "}).status_code == 400
    r = c.post("/api/profiles", json={"name": "Owner 2", "computer_login": True})
    assert r.status_code == 400 and "already uses" in r.json()["detail"]
    assert c.patch(f"/api/profiles/{prof['id']}", json={"name": "Sam"}).json()["profile"]["name"] == "Sam"
    assert c.patch("/api/profiles/abcdef12", json={"name": "X"}).status_code == 404


def test_editing_colour_and_moving_the_computer_sign_in(friend):
    """The person the computer's Claude sign-in belongs to can move it to the profile they use."""
    c, prof = friend
    pid = prof["id"]
    assert c.patch(f"/api/profiles/{pid}", json={"color": "green"}).json()["profile"]["color"] == "green"
    assert c.patch(f"/api/profiles/{pid}", json={"color": "red; x"}).status_code == 400
    assert c.patch(f"/api/profiles/{pid}", json={"name": "test"}).status_code == 400  # another profile's name
    me = profiles.get(TEST_PROFILE)
    with profiles.use(me):
        config.update({"claude_auth": "auto"})
    try:
        r = c.patch(f"/api/profiles/{pid}", json={"computer_login": True})
        assert r.status_code == 200 and r.json()["profile"]["computer_login"] is True
        assert profiles.get(TEST_PROFILE)["computer_login"] is False
        with profiles.use(profiles.get(pid)):
            assert profiles.claude_config_dir() is None and auth.login_command() == "ant auth login"
        with profiles.use(profiles.get(TEST_PROFILE)):
            assert config.get("claude_auth") == "signin"  # now on its own account: never the .env key
            assert auth.active_profile() == f"celpip-{TEST_PROFILE}"
        assert sum(p["computer_login"] for p in profiles.all_profiles()) == 1
    finally:
        profiles.update(TEST_PROFILE, computer_login=True)
        with profiles.use(profiles.get(TEST_PROFILE)):
            config.update({"claude_auth": "auto"})
    assert profiles.get(pid)["computer_login"] is False and profiles.get(TEST_PROFILE)["computer_login"] is True


def test_switching_and_deleting(friend):
    c, prof = friend
    assert c.post(f"/api/profiles/{TEST_PROFILE}/select").status_code == 200
    assert c.cookies.get("celpip_profile") == TEST_PROFILE
    c.post("/api/profiles/leave")
    assert c.get("/api/profiles").json()["current"] is None
    c.post(f"/api/profiles/{prof['id']}/select")
    home = profiles.folder(prof)
    assert c.get(f"/api/profiles/{prof['id']}/removal").json() == {"ant_profile": None}
    assert c.delete(f"/api/profiles/{prof['id']}").status_code == 200
    assert not home.exists() and profiles.get(prof["id"]) is None
    assert c.get("/api/profiles").json()["current"] is None  # deleting your own profile signs you out of it
    with profiles.use(prof), pytest.raises(db.ProfileGone):
        db.query("SELECT 1")  # late background work can't recreate it


def test_old_install_becomes_the_first_profile_and_deleting_it_keeps_shared_files(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    db.init_db(tmp_path)
    (tmp_path / "models").mkdir(exist_ok=True)
    (tmp_path / "models" / "keep.bin").write_text("x")
    profiles.migrate_legacy()
    [legacy] = profiles.all_profiles()
    assert legacy["dir"] == "." and legacy["computer_login"] is True
    profiles.migrate_legacy()
    assert len(profiles.all_profiles()) == 1  # only once
    other = profiles.create("Second")
    profiles.delete(legacy["id"])
    assert not (tmp_path / "celpip.db").exists() and not (tmp_path / "audio").exists()
    assert (tmp_path / "models" / "keep.bin").exists() and profiles.folder(other).exists()
    assert [p["name"] for p in profiles.all_profiles()] == ["Second"]
