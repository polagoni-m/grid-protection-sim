import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def results():
    def load(name):
        return json.loads((ROOT / "results" / name).read_text())

    return load
