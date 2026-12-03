"""Prepare and pickle the W1 opening book and candidate templates (outside the model;
BondPortfolio schedules are cached in ~/alm_build/core1/sched_cache.pkl).  A pickle is named by
the source that builds it (``VERSION``: the universe, the book preparation and the schedule
generator), so a change there builds it afresh (seventh check: a book pickled before the EUR
swaps moved to the EUR CSA, 6af5ca9, was still read here, and W1 differed from a fresh
machine's by 5e-7 of its base before any trade).
usage: python -m model.prepare_books N T N_ISSUERS [EVERY]"""
import os
import pickle
import sys
import time

from almcore.assetlib import sched

from . import universe as U

OUT = os.path.join(os.path.expanduser(os.environ.get('ALM_BUILD', '~/alm_build/core1')), 'books')


def _version():
    """sha1 of what shapes a cached book (eighth check m-8: the universe, books and schedules
    alone missed the schema's month mapping, the leg kernels, the CSA classes, the external
    BondPortfolio model and numpy): the sources of the asset, scenario, market and portfolio
    libraries (Python and kernel sources), the universe and this module, the BondPortfolio
    model's files, and numpy's version."""
    import hashlib
    import numpy as np
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    files = [Path(U.__file__), Path(__file__)]
    for lib in ('assetlib', 'scenariolib', 'marketlib', 'portfoliolib'):
        d = root / 'almcore' / lib
        files += sorted(p for p in d.rglob('*') if p.suffix in ('.py', '.pyx', '.pxd', '.src')
                        and '__pycache__' not in p.parts)
    bp = Path(os.environ.get('BP_MODEL', os.path.expanduser(
        '~/src/lifelib-assets/bond_portfolio/BondPortfolio')))
    if bp.is_dir():
        files += sorted(p for p in bp.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    h = hashlib.sha1(np.__version__.encode())
    for f in files:
        h.update(str(f.relative_to(root) if root in f.parents else f.name).encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:10]


VERSION = _version()


def path(name):
    return os.path.join(OUT, f'{name}_{VERSION}.pkl')


def get_book(n, rem=(12, 361)):
    """n > 0: a book of n units with remaining terms uniform in ``rem`` months (sustained when
    the strategy reinvests what matures); n = 0: the shipped 18-unit book."""
    p = path(f'open_{n}_{rem[0]}_{rem[1]}')
    if not os.path.exists(p):
        os.makedirs(OUT, exist_ok=True)
        b = U.opening_book() if n == 0 else U.scaled_book(n, rem=rem)
        pickle.dump(b, open(p, 'wb'))
        sched.save_cache()
    return pickle.load(open(p, 'rb'))


def get_templates(T, n_issuers, every=12):
    p = path(f'templates_{T}_{n_issuers}_{every}')
    if not os.path.exists(p):
        os.makedirs(OUT, exist_ok=True)
        pickle.dump(U.template_books(T, every=every, n_issuers=n_issuers), open(p, 'wb'))
        sched.save_cache()
    return pickle.load(open(p, 'rb'))


if __name__ == '__main__':
    n, T, ni = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    every = int(sys.argv[4]) if len(sys.argv) > 4 else 12
    t0 = time.perf_counter()
    tp = get_templates(T, ni, every)
    print('templates', len(tp), 'x', next(iter(tp.values())).npkg, f'{time.perf_counter() - t0:.1f} s', flush=True)
    t0 = time.perf_counter()
    b = get_book(n)
    print(n, 'packages', b.npkg, 'legs', b.nleg, 'flows', b.nflows, f'{time.perf_counter() - t0:.1f} s',
          sched.STATS, flush=True)
