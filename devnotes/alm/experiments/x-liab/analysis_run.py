"""Per-policy values for the accuracy analysis (compiled model, Direct route, thread pool).

    python analysis_run.py --build DIR --book BOOKDIR --s 1 --groups 0,1,2,3,4,5 --workers 4 --out FILE.npz

For every policy, close in CLOSES and group, one ValuationK item (restart on) gives
liability_pv(j) for the base and each shock of the group, pv_disc(j) (base cash flows on
curve j) and react_month(j).  Also per policy and close: remaining months, the credited and
competitor rates entering the first month (moneyness), duration.  Arrays are indexed by
the global shock id (-1 -> column 30).
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import load  # noqa: E402
from xliab.model import CLOSES, SHOCKS  # noqa: E402

NS = len(SHOCKS)
BASE = NS          # column of the base curve


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--build', required=True)
    p.add_argument('--book', required=True)
    p.add_argument('--s', type=int, default=1)
    p.add_argument('--groups', default='all')
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--closes', type=int, default=len(CLOSES))
    p.add_argument('--limit', type=int, default=0)
    p.add_argument('--out', required=True)
    a = p.parse_args()
    m = load(a.build, a.book)
    VK, A = m.ValuationK, m.Actual
    VK.restart = True
    GROUPS = tuple(tuple(g) for g in VK.shock_groups)   # the build's own groups
    jf = hasattr(VK, 'market_b')          # layout: cells (j, t) rather than (t, j)
    groups = list(range(len(GROUPS))) if a.groups == 'all' else [int(g) for g in a.groups.split(',')]
    s = a.s
    closes = CLOSES[:a.closes]
    t0 = time.perf_counter()
    A.collect(s)
    ids = list(VK.point_indices())
    if a.limit:
        ids = ids[:a.limit]
    n, c = len(ids), len(closes)
    pv = np.full((n, c, NS + 1), np.nan)
    pvd = np.full((n, c, NS + 1), np.nan)
    react = np.full((n, c, NS), -1, dtype=np.int32)
    info = np.zeros((n, c, 5))   # remaining months, credit rate, market rate, duration_mth, pols_if_init

    def policy(row):
        i = ids[row]
        for ci, v in enumerate(closes):
            for g in groups:
                it = VK[v, i, s, g]
                b = it.liability_pv(-1)
                pv[row, ci, BASE] = b
                pvd[row, ci, BASE] = it.pv_disc(-1)
                for jpos, sid in enumerate(GROUPS[g]):
                    pv[row, ci, sid] = it.liability_pv(jpos)
                    pvd[row, ci, sid] = -it.pv_disc(jpos)
                    react[row, ci, sid] = it.react_month(jpos)
                if g == groups[0]:
                    te = it.t_entry()
                    rem = it.remaining_months()
                    act = it.is_active(te) if rem > 0 else False
                    cr = (it.credit_rate(-1, te) if jf else it.credit_rate(te, -1)) if act else np.nan
                    mr = (it.market_rate(-1, te) if jf else it.market_rate(te, -1)) if act else np.nan
                    info[row, ci] = (rem, cr, mr,
                                     it.duration_mth(te), it.pols_if_init())
                del it, VK[v, i, s, g]

    if a.workers == 1:
        for r in range(n):
            policy(r)
    else:
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            fs = [pool.submit(policy, r) for r in range(n)]
            wait(fs)
            for f in fs:
                f.result()
    pvd[..., BASE] = -pvd[..., BASE]
    secs = time.perf_counter() - t0
    np.savez_compressed(a.out, pv=pv, pvd=pvd, react=react, info=info, closes=np.array(closes),
                        ids=np.array(ids), groups=np.array(groups), s=s, seconds=secs)
    print(f'{n} policies x {c} closes x groups {groups}: {secs:.1f} s -> {a.out}')


if __name__ == '__main__':
    main()
