"""Tests run against the uncompiled sources by default, or against a compiled build:

    XMKT_PATH=~/alm_build/x-mkt/ext pytest tests        (compiled marketlib + assetkern)
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATH = Path(os.environ.get('XMKT_PATH', HERE.parent)).expanduser().resolve()
sys.path.insert(0, str(PATH))

import marketlib  # noqa: E402

print(f'\nX-MKT tests on {PATH} (marketlib.context from {marketlib.context.__file__})')
