"""Export the X-OPT2 portfolio model with modelx and load the export.
usage: python portfolio/export.py DIR N M [method]"""
import importlib
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import model                                            # noqa: E402

PKG = 'xopt2_model'


def export(folder, N, M, method='lp', **kw):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    m, s, inst = model.build(N=N, M=M, n_dec=50, method=method, **kw)
    t0 = time.perf_counter()
    try:
        if (folder / PKG).exists():
            shutil.rmtree(folder / PKG)
        m.export(folder / PKG)
    finally:
        m.close()
    return time.perf_counter() - t0


def load(folder, package=PKG):
    folder = str(Path(folder).resolve())
    for p in (folder, str(HERE.parent), str(HERE)):
        if p not in sys.path:
            sys.path.insert(0, p)
    return importlib.import_module(package).mx_model


if __name__ == '__main__':
    print('export s', export(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]),
                             *(sys.argv[4:5] or [])))
