"""Paths, runtimes and process measurement shared by the ABS-2 scripts."""
import os
import resource
import sys
import sysconfig
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = Path(os.environ.get('ABS2_BUILD', str(Path.home() / 'alm_build' / 'abs2')))
FT = bool(sysconfig.get_config_var('Py_GIL_DISABLED'))
TAG = '314t' if FT else '313'


def use_lib(compiled=True):
    """Put the compiled loanlib first on sys.path (else the .py sources in this directory run)."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    if compiled:
        lib = str(BUILD / f'lib{TAG}')
        if lib in sys.path:
            sys.path.remove(lib)
        sys.path.insert(0, lib)
    from loanlib import engine
    if compiled:
        import loanlib
        so = list(Path(loanlib.__file__).parent.glob('*.so'))
        assert so, 'no compiled loanlib in ' + loanlib.__file__
    return engine


def load():
    return os.getloadavg()


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def rss_mb():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2**20
