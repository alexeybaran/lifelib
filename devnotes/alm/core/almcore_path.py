"""Put the compiled almcore copy (if built and not disabled) ahead of the source tree."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.path.expanduser(os.environ.get('ALM_BUILD', '~/alm_build/core1')))   # build outputs
BUILD = Path(os.path.expanduser(os.environ.get('ALMCORE_PATH', str(ROOT / 'pkg'))))


def _check_source(p):
    """The compiled copy links to the source tree it was built from: refuse a copy built from
    another checkout or worktree (its pure-Python modules would be that tree's)."""
    f = Path(p) / 'SOURCE.txt'
    if f.exists() and Path(f.read_text().strip()) != HERE:
        raise ImportError(f'{p} was built from {f.read_text().strip()}, not {HERE}: rebuild with '
                          f'python build_ext.py, or set ALMCORE_PATH / ALM_BUILD')
    # the copy's modules are links made at build time: a module added to the source since (ABS-3:
    # plancheck.py missing from the copy) or a kernel edited since is refused by name
    src = {q.relative_to(HERE) for q in (HERE / 'almcore').rglob('*.py')}
    dst = {q.relative_to(p) for q in (Path(p) / 'almcore').rglob('*.py')}
    dst |= {q.with_suffix('').relative_to(p) for q in (Path(p) / 'almcore').rglob('*.py.src')}
    stale = sorted(str(q) for q in src - dst)
    stale += sorted(str(q.with_suffix('').relative_to(p)) for q in (Path(p) / 'almcore').rglob(
        '*.py.src') if (HERE / q.with_suffix('').relative_to(p)).read_bytes() != q.read_bytes())
    if stale:
        raise ImportError(f'{p} is older than the source (missing or changed since the build: '
                          f'{stale}): rebuild with python build_ext.py, or set ALMCORE_PURE=1')


def setup():
    """Put the copy to import (compiled unless ALMCORE_PURE=1) at the front of sys.path,
    moving it there if a script inserted the source tree before it.  Call again after any
    sys.path manipulation that precedes the first ``import almcore``."""
    if os.environ.get('ALMCORE_PURE') != '1' and (BUILD / 'almcore').is_dir():
        p = str(BUILD)
        _check_source(p)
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
