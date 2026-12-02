"""Put the compiled almcore copy (if built and not disabled) ahead of the source tree."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = Path(os.environ.get('ALMCORE_PATH', os.path.expanduser('~/alm_build/core1/pkg')))


def setup():
    """Put the copy to import (compiled unless ALMCORE_PURE=1) at the front of sys.path,
    moving it there if a script inserted the source tree before it.  Call again after any
    sys.path manipulation that precedes the first ``import almcore``."""
    if os.environ.get('ALMCORE_PURE') != '1' and (BUILD / 'almcore').is_dir():
        p = str(BUILD)
    else:
        p = str(HERE)
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
    mod = sys.modules.get('almcore')
    if mod is not None and not str(getattr(mod, '__file__', '')).startswith(p):
        raise ImportError(f'almcore was imported from {mod.__file__} before almcore_path chose {p}')
    return p


setup()
