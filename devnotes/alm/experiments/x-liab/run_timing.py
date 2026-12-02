"""One timed liability sweep in a fresh process (compiled model, collect route).

    python run_timing.py --build DIR --book BOOKDIR --mode pershock --shocks S5 [--s 1] [--workers 1] --json OUT
    python run_timing.py --build DIR --book BOOKDIR --mode k --group 0 --restart 1 --json OUT

pershock: per close in CLOSES, Valuation.collect(v, s, -1) and Valuation.collect(v, s, shock) for
  each shock of the set (S12 = 12 keys, S5 = 5 keys, BASE = none, PAR = parallel), as X-SKEL's
  Liabilities[s] does; one collect item per (policy, close, curve).
k: per close, ValuationK.collect(v, s, group): one item per (policy, close), every shock of
  the group inside it; ``restart`` 0/1.
Timed: Actual.collect(s) (openings at every close) and the sweep, separately.  Output: seconds,
peak RSS, load average, item counts and the book sums (base PV, shocked PV, CS PV) by close.
"""
import argparse, json, os, resource, sys, time
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import load  # noqa: E402
from xliab.model import CLOSES, GROUPS, S12, S5, PAR  # noqa: E402

SETS = {'S12': S12, 'S5': S5, 'BASE': (), 'PAR': (PAR,)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--build', required=True); p.add_argument('--book', required=True)
    p.add_argument('--mode', choices=('pershock', 'k', 'pooled'), required=True)
    p.add_argument('--shocks', default='S5'); p.add_argument('--group', type=int, default=0)
    p.add_argument('--restart', type=int, default=1); p.add_argument('--s', type=int, default=1)
    p.add_argument('--workers', type=int, default=1); p.add_argument('--closes', type=int, default=len(CLOSES))
    p.add_argument('--json')
    a = p.parse_args()
    t_load = time.perf_counter()
    m = load(a.build, a.book)
    m._mx_collect_workers = a.workers
    t_load = time.perf_counter() - t_load
    closes = CLOSES[:a.closes]
    n_pol = len(m.Valuation.point_indices())
    t0 = time.perf_counter()
    m.Actual.collect(a.s)
    t_actual = time.perf_counter() - t0
    sums = {}
    t1 = time.perf_counter()
    if a.mode == 'pershock':
        V = m.Valuation
        shocks = SETS[a.shocks]
        for v in closes:
            base = V.collect(v, a.s, -1).sum
            row = [base.pv]
            for sh in shocks:
                row.append(V.collect(v, a.s, sh).sum.pv)
            sums[v] = row
        items = n_pol * len(closes) * (1 + len(shocks))
    elif a.mode == 'pooled':
        # dv01_sec's pooled_report: one task per policy values it at every close on every curve
        # (Direct route, items deleted once read), tasks on a thread pool, summed in policy order
        from concurrent.futures import ThreadPoolExecutor, wait
        V = m.Valuation
        shocks = (-1,) + SETS[a.shocks]
        ids = list(V.point_indices())

        def policy(i):
            out = []
            for v in closes:
                row = []
                for sh in shocks:
                    row.append(V[v, i, a.s, sh].liability_pv())
                    del V[v, i, a.s, sh]
                out.append(row)
            return out
        if a.workers == 1:
            res = [policy(i) for i in ids]
        else:
            with ThreadPoolExecutor(max_workers=a.workers) as pool:
                fs = [pool.submit(policy, i) for i in ids]
                wait(fs)
                res = [f.result() for f in fs]
        for ci, v in enumerate(closes):
            row = [0.0] * len(shocks)
            for r in res:
                for k in range(len(shocks)):
                    row[k] += r[ci][k]
            sums[v] = row
        shocks = shocks[1:]
        items = n_pol * len(closes) * (1 + len(shocks))
    else:
        VK = m.ValuationK
        VK.restart = bool(a.restart)
        shocks = GROUPS[a.group]
        for v in closes:
            r = VK.collect(v, a.s, a.group).sum
            sums[v] = [r.pv[-1]] + [r.pv[j] for j in range(len(shocks))]
        items = n_pol * len(closes)
    t_sweep = time.perf_counter() - t1
    out = {'mode': a.mode, 'shocks': a.shocks if a.mode != 'k' else f'group{a.group}',
           'restart': a.restart, 'shock_ids': list(shocks), 'book': a.book, 'policies': n_pol,
           'closes': len(closes), 'curves': 1 + len(shocks), 's': a.s, 'workers': a.workers,
           'items': items, 'valuations': n_pol * len(closes) * (1 + len(shocks)),
           'load_s': t_load, 'actual_s': t_actual, 'sweep_s': t_sweep,
           'per_valuation_us': 1e6 * t_sweep / (n_pol * len(closes) * (1 + len(shocks))),
           'peak_rss_mb': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
           'loadavg': os.getloadavg(), 'python': sys.version.split()[0],
           'gil': getattr(sys, '_is_gil_enabled', lambda: True)(),
           'sums': {str(k): v for k, v in sums.items()}}
    print(f"{out['shocks']:>8} r{a.restart} w{a.workers} {n_pol} pol x {len(closes)} closes x "
          f"{out['curves']} curves: sweep {t_sweep:.2f} s, actual {t_actual:.2f} s, "
          f"{out['per_valuation_us']:.1f} us/valuation, RSS {out['peak_rss_mb']:.0f} MB")
    if a.json:
        Path(a.json).write_text(json.dumps(out))


if __name__ == '__main__':
    main()
