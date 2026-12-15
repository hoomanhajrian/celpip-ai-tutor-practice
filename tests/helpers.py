"""Shared test helpers."""
from fastapi.testclient import TestClient


def local_client(app, **kw):
    """A test client that looks like this computer's browser (the app refuses anything else)."""
    return TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 50000), **kw)
