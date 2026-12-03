"""Import paths of ABS-3: the core (``almcore``, its ``model`` package), this directory
(``abslib``, ``absmodel``) and ABS-2's loan library ``loanlib`` (reused unchanged by import).

Builds live outside the repository under ``ABS3_BUILD`` (default ``~/alm_build/abs3``), each
named by a hash of the sources that build it, so a stale build is never read:

* ``core-<tag>-<hash>/pkg``: the core's compiled kernels (``core/build_ext.py``; hash of the
  two kernel sources and their ``.pxd``);
* ``loanlib-<tag>-<hash>``: ABS-2's loan library (``experiments/abs2/build_lib.py``; hash of
  ``loanlib/*`` and the build script).

``ABS3_PURE=1`` runs the loan library from its Python sources; ``ALMCORE_PURE=1`` the core's.
"""
import hashlib
import os
import sys
import sysconfig
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / 'core'
ABS2 = HERE.parent / 'experiments' / 'abs2'
BUILD = Path(os.path.expanduser(os.environ.get('ABS3_BUILD', '~/alm_build/abs3')))
FT = bool(sysconfig.get_config_var('Py_GIL_DISABLED'))
TAG = '314t' if FT else '313'


def src_hash(files):
    h = hashlib.sha256()
    for f in sorted(files):
        h.update(str(Path(f).name).encode())
        h.update(Path(f).read_bytes())
    return h.hexdigest()[:12]


def core_sources():
    k = CORE / 'almcore'
    return [k / 'marketlib' / 'context.py', k / 'marketlib' / 'context.pxd',
            k / 'assetlib' / 'legkern.py', CORE / 'build_ext.py']


def loanlib_sources():
    return sorted((ABS2 / 'loanlib').glob('*.py')) + sorted((ABS2 / 'loanlib').glob('*.pxd')) \
        + [ABS2 / 'build_lib.py']


def core_dir():
    """Named by the kernel sources and by the list of the core's modules: the compiled copy
    links each module of the source tree, so a module added there needs a new copy."""
    mods = sorted(str(p.relative_to(CORE)) for p in (CORE / 'almcore').rglob('*.py'))
    h = hashlib.sha256((src_hash(core_sources()) + '\n'.join(mods)).encode()).hexdigest()[:12]
    return BUILD / f'core-{TAG}-{h}'


def loanlib_dir():
    return BUILD / f'loanlib-{TAG}-{src_hash(loanlib_sources())}'


def setup():
    """sys.path: loanlib (compiled unless ABS3_PURE=1), this directory, the core; then the
    core's own almcore_path chooses the compiled kernel copy (ALMCORE_PATH)."""
    os.environ.setdefault('ALMCORE_PATH', str(core_dir() / 'pkg'))
    for p in (str(CORE), str(HERE)):
        while p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)
    lib = loanlib_dir()
    if os.environ.get('ABS3_PURE') != '1' and (lib / 'loanlib').is_dir():
        p = str(lib)
    else:
        p = str(ABS2)
    while p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
    import almcore_path
    almcore_path.setup()
    return p


def loanlib_compiled():
    import loanlib
    return bool(list(Path(loanlib.__file__).parent.glob('*.so')))


setup()
