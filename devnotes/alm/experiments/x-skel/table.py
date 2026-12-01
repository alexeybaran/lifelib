"""Compact table of an X-SKEL result directory (rerun.sh output, or results/)."""
import json
import statistics
import sys
from pathlib import Path

import numpy as np


def j(p):
    return json.loads(Path(p).read_text())


def full_row(name, r):
    s = r['split']
    t = s['kernel_timers']
    pool = sum(t.get(k, [0, 0])[0] for k in ('candidates', 'pool_values', 'pool_risk'))
    coh = sum(t.get(k, [0, 0])[0] for k in ('values', 'risk', 'receipts', 'take'))
    acc = (s['market'] + s['liab_actual'] + s['liab_val'] + s['opening'] + s['rec_ue_kernels']
           + s['rec_strategy_kernels'] + s['rec_cell_layer']) / s['wall']
    o = r['outputs']
    idm = max(o['identities_rel']['cash'], o['identities_rel']['value'], o['identities_rel']['parts'])
    rep = r.get('replay', {})
    return (f"{name:34s} pol={r['policies']:5d} wall={s['wall']:8.2f} mkt={s['market']:6.2f} "
            f"act={s['liab_actual']:6.2f} val={s['liab_val']:8.2f} pool={pool:5.3f} coh={coh:5.3f} "
            f"strat={s['rec_strategy_kernels']:5.3f} cells={s['rec_cell_layer']:5.3f} "
            f"rec={s['recursion']:5.2f} acct={acc:4.2f} peakMB={r['peak_rss_run_mb']:6.0f} "
            f"mktMB={s.get('rss_after_market', 0) - r['rss_after_load_mb']:5.0f} "
            f"id={idm:.1e}/{o['identities_rel']['units']:.0e} replay={rep.get('ok')} "
            f"({rep.get('cash_rel_err', float('nan')):.1e}) load={r['load_before'][0]:.1f} "
            f"closeMV={o['closing_mv']:.10g}")


def bench_stats(r):
    cl = [x['cell_layer'] for x in r['repeats']]
    wall = [x['wall'] for x in r['repeats']]
    ker = [x['ue_kernels'] + x['strategy_kernels'] for x in r['repeats']]
    return {'cell_min': min(cl), 'cell_med': statistics.median(cl), 'wall_min': min(wall),
            'wall_med': statistics.median(wall), 'kern_med': statistics.median(ker),
            'first': r['first']['wall'], 'load': r['lock_load'][0], 'mv': r['closing_mv']}


def main(d):
    d = Path(d)
    print('== full runs (seconds; pool = candidate pool build+value+risk; coh = held-cohort '
          'unit economics; cells = recursion Cell layer)')
    for p in sorted(d.glob('full_*.json')):
        try:
            print(full_row(p.stem[5:], j(p)))
        except Exception as e:  # noqa: BLE001
            print(p.stem, 'unreadable', e)
    print('\n== H4: recursion + strategy, exported vs compiled (7 repeats, locked, core 0)')
    for n in (200, 5000):
        pe, pc = d / f'bench_exported_b{n}.json', d / f'bench_compiled_b{n}.json'
        if not (pe.exists() and pc.exists()):
            continue
        e, c = bench_stats(j(pe)), bench_stats(j(pc))
        print(f"bonds={n:5d} exported: cells med {e['cell_med']:.4f} (min {e['cell_min']:.4f}) "
              f"kernels med {e['kern_med']:.3f} recursion med {e['wall_med']:.3f} | compiled: cells "
              f"med {c['cell_med']:.4f} (min {c['cell_min']:.4f}) kernels med {c['kern_med']:.3f} "
              f"recursion med {c['wall_med']:.3f} | ratio cells {e['cell_med'] / c['cell_med']:.2f}x "
              f"recursion {e['wall_med'] / c['wall_med']:.2f}x | load {e['load']:.1f}/{c['load']:.1f} "
              f"| mv rel diff {abs(e['mv'] - c['mv']) / abs(c['mv']):.1e}")
    pe, pc = d / 'liab_exported.json', d / 'liab_compiled.json'
    if pe.exists() and pc.exists():
        e, c = j(pe), j(pc)
        diff = max(abs(e['values'][k] - c['values'][k]) / max(abs(c['values'][k]), 1.0)
                   for k in c['values'])
        print(f"\n== liabilities, closes -1/11/23 x 13 curves: exported actual {e['liab_actual']:.2f} "
              f"val {e['liab_val_subset']:.2f} | compiled actual {c['liab_actual']:.2f} val "
              f"{c['liab_val_subset']:.2f} | ratio val {e['liab_val_subset'] / c['liab_val_subset']:.1f}x "
              f"| max rel diff {diff:.1e} | load {e['lock_load'][0]:.1f}/{c['lock_load'][0]:.1f}")
    p = d / 'full_compiledB_shipped_b5000.json'
    if p.exists():
        r = j(p)
        ms = np.array(r['month_seconds'][1:])
        mo = r['outputs']['months']
        T = len(ms)
        rows = np.array([r['args']['n_open']] + [mo[str(t)]['live_rows'] for t in range(T - 1)])
        dec = set(int(k) for k in r['outputs']['decisions'])
        traded = np.array([mo[str(t)]['traded'] > 0 for t in range(T)])
        isdec = np.array([t in dec for t in range(T)])
        print('\n== per month, compiled, 5,000 opening bonds: live rows held entering the month vs us')
        for lo, hi in ((0, 200), (200, 1000), (1000, 2500), (2500, 4000), (4000, 5001)):
            m = (rows >= lo) & (rows < hi)
            q, sm, dm = m & ~traded & ~isdec, m & traded & ~isdec, m & isdec
            f = (lambda x: f"{np.median(ms[x]) * 1e6:8.0f}" if x.any() else '       -')
            print(f"rows {lo:5d}-{hi:5d}: months {m.sum():3d}  quiet {f(q)}  sale {f(sm)}  "
                  f"decision {f(dm)}")
        print(f"created rows by the end {mo[str(T - 1)]['created_rows']}, live at the end "
              f"{mo[str(T - 1)]['live_rows']}, max live cohorts "
              f"{max(m['live_cohorts'] for m in mo.values())}; dead cohorts "
              f"{len(r['dead_cohorts'])} holding "
              f"{sum(v['book_bytes'] + v['receipts_bytes'] for v in r['dead_cohorts'].values()) / 1e6:.1f} MB "
              f"(books + receipts blocks)")
        t = r['split']['kernel_timers']
        print('kernel timers (s, calls):', {k: (round(v[0], 4), v[1]) for k, v in t.items()})


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'results/rerun')
