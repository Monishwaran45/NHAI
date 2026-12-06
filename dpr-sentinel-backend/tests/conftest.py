import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dpr_sentinel.config import Settings  # noqa: E402
from dpr_sentinel.models import Record  # noqa: E402
from dpr_sentinel.service import DPRService  # noqa: E402
from dpr_sentinel.store import Store  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "nh753b_reconstructed.json"


@pytest.fixture
def raw_records():
    return json.loads(FIXTURE.read_text())["records"]


@pytest.fixture
def records(raw_records):
    return [Record(id=f"r{i}", **r) for i, r in enumerate(raw_records)]


@pytest.fixture
def svc(tmp_path):
    cfg = Settings()
    cfg.data_dir = tmp_path / "data"
    cfg.db_path = str(tmp_path / "data" / "test.sqlite3")
    return DPRService(Store(cfg.db_path), cfg)
