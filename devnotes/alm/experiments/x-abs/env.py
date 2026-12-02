"""Paths and process measurement shared by the X-ABS scripts."""
import os
import resource
import sys
import sysconfig
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = Path(os.environ.get('XABS_BUILD', str(Path.home() / 'alm_build' / 'x-abs')))
FT = bool(sysconfig.get_config_var('Py_GIL_DISABLED'))
TAG = '314t' if FT else '313'


def use_kernel(compiled=True):
    """Put the compiled loankernel first on sys.path (else the .py next to this file is used)."""
    if compiled:
        sys.path.insert(0, str(BUILD / f'kern{TAG}'))
    sys.path.insert(1 if compiled else 0, str(HERE))
    import loankernel
    return loankernel


def load():
    return os.getloadavg()


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def rss_mb():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2**20
