"""Environment of the Milestone II step harness: makes the Milestone I core (``almcore`` and
``model``) importable with its compiled kernels, without modelx.

The Milestone I build (/root/alm_build/core1) was made from the integ tree; ``almcore_path``'s
guard refuses any other source tree, so the core is imported from there (identical to this
branch's ``devnotes/alm/core``: checked in P0, ``git diff f7f104a5 HEAD -- devnotes/alm/core``
empty).  ``ALMCORE_PURE=1`` imports the pure-Python sources instead.

    import env; env.setup()
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE_SRC = os.environ.get('ALMCORE_SRC', '/home/user/alm_build/integ/devnotes/alm/core')
CAPTURE = os.environ.get('ALM_CAPTURE', '/root/alm_build/m2/capture')
P0_CAPTURE = HERE.parent / 'experiments' / 'm2' / 'p0' / 'capture'
SCRATCH = Path(os.environ.get('ALM_SCRATCH', '/root/alm_build/m2/a2'))

_done = False


def setup():
    global _done
    if _done:
        return CORE_SRC
    os.environ.setdefault('ALM_BUILD', '/root/alm_build/core1')
    os.environ.setdefault('HOME', '/root')
    if CORE_SRC not in sys.path:
        sys.path.insert(0, CORE_SRC)
    for p in (str(HERE), str(P0_CAPTURE)):
        if p not in sys.path:
            sys.path.append(p)
    import almcore_path  # noqa: F401
    almcore_path.setup()
    _done = True
    return CORE_SRC
