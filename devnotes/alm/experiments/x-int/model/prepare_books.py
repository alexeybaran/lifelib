"""Prepare and pickle the scaled opening books and the candidate templates (outside the
model; BondPortfolio schedules are cached in ~/alm_build/x-int/sched_cache.pkl).
usage: python -m model.prepare_books N [N ...] [--T 360]"""
import os
import pickle
import sys
import time

from almcore.assetlib import sched

from . import universe as U

OUT = os.path.expanduser('~/alm_build/x-int/books')


def path(name):
    return os.path.join(OUT, name + '.pkl')


def get_book(n):
    """n > 0: run-off book (terms 1-30y); n < 0: sustained book of -n units (terms 30-40y)."""
    p = path(f'open_{n}')
    if not os.path.exists(p):
        b = (U.opening_book() if n == 0 else U.scaled_book(n) if n > 0
             else U.scaled_book(-n, rem=(361, 481)))
        pickle.dump(b, open(p, 'wb'))
        sched.save_cache()
    return pickle.load(open(p, 'rb'))


def get_templates(T):
    p = path(f'templates_{T}')
    if not os.path.exists(p):
        pickle.dump(U.template_books(T), open(p, 'wb'))
        sched.save_cache()
    return pickle.load(open(p, 'rb'))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    args = sys.argv[1:]
    T = int(args[args.index('--T') + 1]) if '--T' in args else 360
    ns = [int(a) for a in args if a.lstrip('-').isdigit() and a != str(T)]
    t0 = time.perf_counter()
    get_templates(T)
    print('templates', time.perf_counter() - t0, flush=True)
    for n in ns:
        t0 = time.perf_counter()
        b = get_book(n)
        print(n, 'packages', b.npkg, 'legs', b.nleg, 'flows', b.nflows, f'{time.perf_counter() - t0:.1f} s',
              sched.STATS, flush=True)
