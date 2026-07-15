import shutil
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # headless: several scripts under test import pyplot at module load

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PIPELINE_FILES = ["automated_search.py", "search.yml", "max_bin_dev.py", "my_DDplan.py"]


@pytest.fixture
def repo_root():
    return REPO_ROOT


@pytest.fixture
def pipeline_scratch(tmp_path):
    """A scratch dir with automated_search.py and its sibling files, plus empty
    placeholder raw-data/birds files, ready to invoke as a subprocess."""
    for name in PIPELINE_FILES:
        shutil.copy(REPO_ROOT / name, tmp_path / name)
    (tmp_path / "fake.fits").touch()
    (tmp_path / "fake.birds").touch()
    return tmp_path
