import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import abs3_path  # noqa: E402,F401

import pytest  # noqa: E402


@pytest.fixture(scope='session')
def m():
    import fixture
    return fixture.build()
