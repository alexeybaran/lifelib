"""Export the core model (and load an export).  usage: python -m model.export DIR T"""
import importlib
import shutil
import sys
import time
from pathlib import Path

from . import build

LOCKED = ['ESG', 'CalibMarket', 'Data', 'Scenarios', 'CalibActual', 'CalibValuation',
          'Compression', 'Universe', 'Strategy', 'Runs']   # per-path Spaces are below Path
PKG = 'core_model'


def export(folder, T, package=PKG, **kw):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    for table in build.PRODUCT.glob('*.csv'):      # the export reads its inputs beside it
        shutil.copyfile(table, folder / table.name)
    from .compile import check_importable
    check_importable(kw.get('strategies'))
    m = build.build_model(horizon=T, **kw)
    t0 = time.perf_counter()
    try:
        if (folder / package).exists():
            shutil.rmtree(folder / package)
        m.export(folder / package, locked_spaces=[n for n in LOCKED if n in m.spaces])
    finally:
        m.close()
    return time.perf_counter() - t0


def compiled_dir():
    """The folder of the one compiled model (compiled from the small parity model with ranges
    declared to 600 months, ``bench/parity.py build``): ``$ALM_COMPILED``, else
    ``$ALM_BUILD/small`` (``~/alm_build/core1/small``)."""
    import os
    if os.environ.get('ALM_COMPILED'):
        return Path(os.environ['ALM_COMPILED']).expanduser().resolve()
    return Path(os.path.expanduser(os.environ.get('ALM_BUILD', '~/alm_build/core1'))) / 'small'


def load(folder, package=PKG):
    """The model exported (or compiled) in ``folder``.  A compiled package (``*_cy``) the
    folder does not have is the one compiled model (``compiled_dir``) with the folder's
    exported inputs bound to it (``compile.load_bound``): one compiled package per model
    structure, a large model's inputs bound at load (owner, 2026-12-03)."""
    path = Path(folder).resolve()
    if package.endswith('_cy') and not (path / package).is_dir():
        from . import compile as cmp
        return cmp.load_bound(compiled_dir(), path, package, package[:-3])
    folder = str(path)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    mod = importlib.import_module(package)
    return mod.mx_model


if __name__ == '__main__':
    print('export s', export(sys.argv[1], int(sys.argv[2])))
