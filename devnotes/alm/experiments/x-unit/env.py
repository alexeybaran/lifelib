"""Paths and process measurement shared by the X-UNIT scripts."""
import os
import resource
import subprocess
import sys
import sysconfig
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = Path('/home/user/alm_build/x-unit')
FT = bool(sysconfig.get_config_var('Py_GIL_DISABLED'))
TAG = '314t' if FT else '313'


def use_kernel(compiled=True):
    """Put the compiled bondkernel first on sys.path (or make sure the .py is used)."""
    kdir = str(BUILD / f'kern{TAG}')
    if compiled:
        sys.path.insert(0, kdir)
    import bondkernel
    is_ext = bondkernel.__file__.endswith(('.so', '.pyd'))
    if is_ext != compiled:
        raise RuntimeError(f'bondkernel from {bondkernel.__file__}, wanted compiled={compiled}')
    return bondkernel


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def rss_mb():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2**20


def load():
    return os.getloadavg()


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()
