"""Point the app at a throwaway data folder BEFORE app.main is imported anywhere."""

import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ["CELPIP_DISABLE_FILLER"] = "1"  # no background generation during tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import db  # noqa: E402

_tmp = Path(tempfile.mkdtemp(prefix="celpip-test-"))
atexit.register(shutil.rmtree, _tmp, ignore_errors=True)  # leave nothing behind in the temp folder
db.DATA_DIR = _tmp
db.MODEL_DIR = Path(__file__).resolve().parent.parent / "data" / "models"  # reuse downloaded models for the speech test
db.init_db()
# One profile whose data is the test folder itself, so tests can use the API and the database directly.
(_tmp / "profiles.json").write_text(json.dumps({"profiles": [
    {"id": "00000001", "name": "Test", "dir": ".", "color": "violet", "computer_login": True, "created_at": db.now()},
]}))
