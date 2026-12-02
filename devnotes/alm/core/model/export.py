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
    m = build.build_model(horizon=T, **kw)
    t0 = time.perf_counter()
    try:
        if (folder / package).exists():
            shutil.rmtree(folder / package)
        m.export(folder / package, locked_spaces=[n for n in LOCKED if n in m.spaces])
    finally:
        m.close()
    return time.perf_counter() - t0


def load(folder, package=PKG):
    folder = str(Path(folder).resolve())
    if folder not in sys.path:
        sys.path.insert(0, folder)
    mod = importlib.import_module(package)
    return mod.mx_model


if __name__ == '__main__':
    print('export s', export(sys.argv[1], int(sys.argv[2])))
