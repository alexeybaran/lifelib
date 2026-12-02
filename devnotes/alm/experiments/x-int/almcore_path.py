"""Put the compiled almcore copy (if built and not disabled) ahead of the source tree."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = Path(os.environ.get('ALMCORE_PATH', os.path.expanduser('~/alm_build/x-int/pkg')))


def setup():
    if os.environ.get('ALMCORE_PURE') != '1' and (BUILD / 'almcore').is_dir():
        p = str(BUILD)
    else:
        p = str(HERE)
    if p not in sys.path:
        sys.path.insert(0, p)
    return p


setup()
