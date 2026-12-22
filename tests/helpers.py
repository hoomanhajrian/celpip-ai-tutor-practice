"""Shared test helpers."""
from fastapi.testclient import TestClient

TEST_PROFILE = "00000001"  # set up in conftest.py: its data is the test data folder itself


def local_client(app, profile=TEST_PROFILE, **kw):
    """A test client that looks like this computer's browser (the app refuses anything else), with the
    test profile chosen. Pass profile=None for a browser that hasn't picked a profile yet."""
    client = TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 50000), **kw)
    if profile:
        client.cookies.set("celpip_profile", profile)
    return client
