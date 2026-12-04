"""Paths and environment for the run-time attribution scripts (devnotes/alm/perf).

Every script imports this first: it puts the core (``devnotes/alm/core``), its ``bench`` and
this directory on ``sys.path``, sets the build root (``ALM_BUILD``, default
``/root/alm_build/perf``: kernels, the one compiled model, the exports) and checks that the
compiler on the path is modelx-cython (the caller sets ``PYTHONPATH`` to the dbca747 checkout).
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALM = HERE.parent
CORE = ALM / 'core'
ABS3 = ALM / 'abs3'
RESULTS = HERE / 'results'
os.environ.setdefault('ALM_BUILD', '/root/alm_build/perf')
BUILD = Path(os.environ['ALM_BUILD'])
os.environ.setdefault('ALM_COMPILED', str(BUILD / 'small'))

for p in (str(HERE), str(CORE / 'bench'), str(CORE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import almcore_path  # noqa: E402
almcore_path.setup()


def out(name):
    RESULTS.mkdir(parents=True, exist_ok=True)
    return RESULTS / name
