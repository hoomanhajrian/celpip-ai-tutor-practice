"""The app is reachable only from this computer's browser, and ships nothing tied to one person's account."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import local_client

from app.main import app

ROOT = Path(__file__).resolve().parent.parent
OWN_ORIGIN = "http://127.0.0.1:8000"


def test_own_pages_and_api_work():
    c = local_client(app)
    assert c.get("/").status_code == 200
    assert c.get("/api/health", headers={"sec-fetch-site": "same-origin"}).status_code == 200
    r = c.post("/api/plan/reset", headers={"origin": OWN_ORIGIN, "sec-fetch-site": "same-origin"})
    assert r.status_code == 200
    # localhost and IPv6 loopback work too
    assert TestClient(app, base_url="http://localhost:8000", client=("127.0.0.1", 1)).get("/api/profiles").status_code == 200
    assert TestClient(app, base_url="http://[::1]:8000", client=("::1", 1)).get("/api/profiles").status_code == 200


@pytest.mark.parametrize("ip", ["192.168.1.20", "10.0.0.5", "203.0.113.9", "testclient"])
def test_other_computers_are_refused(ip):
    # Even if the server were started on a network address, nobody else gets in.
    c = TestClient(app, base_url="http://127.0.0.1:8000", client=(ip, 5000))
    for path in ("/", "/api/health", "/api/progress", "/static/js/app.js"):
        assert c.get(path).status_code == 403, path


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8000", "192.168.1.20:8000", "127.0.0.1.evil.example"])
def test_dns_rebinding_is_refused(host):
    c = local_client(app)
    assert c.get("/api/progress", headers={"host": host}).status_code == 403


def test_other_websites_cannot_act_or_read():
    c = local_client(app)
    evil = {"origin": "https://evil.example", "sec-fetch-site": "cross-site", "sec-fetch-mode": "no-cors"}
    assert c.post("/api/plan/reset", headers=evil).status_code == 403
    assert c.post("/api/tasks/generate", json={"kind": "w1"}, headers=evil).status_code == 403
    assert c.get("/api/progress", headers={**evil, "sec-fetch-mode": "cors"}).status_code == 403
    # Another server on this computer (another port) counts as another website.
    other_port = {"origin": "http://127.0.0.1:3000", "sec-fetch-site": "same-site", "sec-fetch-mode": "cors"}
    assert c.post("/api/plan/reset", headers=other_port).status_code == 403
    # Older browsers without Sec-Fetch-* still send Origin on POST.
    assert c.post("/api/plan/reset", headers={"origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/plan/reset", headers={"origin": "null"}).status_code == 403
    # No CORS: the browser never lets another site read a response.
    assert "access-control-allow-origin" not in c.get("/api/health").headers


def test_a_link_or_bookmark_may_open_the_start_page_only():
    c = local_client(app)
    nav = {"sec-fetch-site": "cross-site", "sec-fetch-mode": "navigate"}
    assert c.get("/", headers=nav).status_code == 200
    assert c.get("/api/progress", headers=nav).status_code == 403
    assert c.get("/", headers={"sec-fetch-site": "none", "sec-fetch-mode": "navigate"}).status_code == 200


def test_server_listens_on_this_computer_only():
    run_sh = (ROOT / "run.sh").read_text()
    assert "--host 127.0.0.1" in run_sh and "CELPIP_HOST" not in run_sh


def test_nothing_personal_is_published():
    # Settings, answers, recordings, usage and any API key stay out of git.
    ignored = (ROOT / ".gitignore").read_text().split()
    assert ".env" in ignored and "data/" in ignored
    # A fresh install starts with the API backend, nothing signed in, and no background usage.
    from app import config
    assert config.DEFAULTS["claude_backend"] == "api"
    assert config.DEFAULTS["bank_autofill"] is False
