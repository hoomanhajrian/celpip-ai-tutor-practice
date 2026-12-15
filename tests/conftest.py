"""Point the app at a throwaway data folder BEFORE app.main is imported anywhere."""

import os
import sys
import tempfile
from pathlib import Path

os.environ["CELPIP_DISABLE_FILLER"] = "1"  # no background generation during tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import db  # noqa: E402

_tmp = Path(tempfile.mkdtemp(prefix="celpip-test-"))
db.DATA_DIR = _tmp
db.DB_PATH = _tmp / "celpip.db"
db.AUDIO_DIR = _tmp / "audio"
db.IMAGE_DIR = _tmp / "images"
_real_models = Path(__file__).resolve().parent.parent / "data" / "models"
db.MODEL_DIR = _real_models  # reuse downloaded models for the optional speech test
db.init_db()
