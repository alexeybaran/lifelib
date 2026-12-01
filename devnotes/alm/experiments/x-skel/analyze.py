"""Summarise X-SKEL result JSONs into the tables of REPORT.md.

    python analyze.py results/*.json > results/summary.txt
"""
import json
import statistics
import sys
from pathlib import Path

import numpy as np


def load(path):
    r = json.loads(Path(path).read_text())
    r['_name'] = Path(path).stem
    return r


def split_row(r):
    s = r['split']
    t = s['kernel_timers']
    pool = sum(t.get(k, [0, 0])[0] for k in ('candidates', 'pool_values', 'pool_risk'))
    cohort = sum(t.get(k, [0, 0])[0] for k in ('values', 'risk', 'receipts', 'take'))
    ue = s['opening'] + s['rec_ue_kernels']
    strat = s['rec_strategy_kernels']
    parts = s['market'] + s['liab_actual'] + s['liab_val'] + ue + strat + s['rec_cell_layer']
    return {'name': r['_name'], 'policies': r['policies'], 'n_open': r['args']['n_open'],
            'wall': s['wall'], 'market': s['market'], 'liab_actual': s['liab_actual'],
            'liab_val': s['liab_val'], 'asset_ue': ue, 'pool_eval': pool, 'cohort_ue': cohort,
            'strategy_kern': strat, 'cell_layer': s['rec_cell_layer'], 'recursion': s['recursion'],
            'accounted': parts / s['wall'], 'peak_rss_mb': r['peak_rss_run_mb'],
            'load': r['load_before'][0], 'load_after': r['load_after_run'][0],
            'timers': {k: (round(v[0], 4), v[1]) for k, v in t.items()}}


def repeats_row(r):
    reps = r.get('repeats') or []
    if not reps:
        return None
    cl = [x['cell_layer'] for x in reps]
    wall = [x['wall'] for x in reps]
    ker = [x['ue_kernels'] + x['strategy_kernels'] for x in reps]
    return {'n': len(reps), 'cell_min': min(cl), 'cell_med': statistics.median(cl),
            'wall_min': min(wall), 'wall_med': statistics.median(wall),
            'kern_med': statistics.median(ker)}


def per_month(r):
    """Per-month recursion seconds vs live rows (non-decision months), and decision months."""
    ms = r['month_seconds'][1:]           # month -1 first
    out = r['outputs']['months']
    T = len(ms)
    dec = set(int(k) for k in r['outputs']['decisions'])
    rows = np.array([out[str(t - 1)]['live_rows'] if t > 0 else r['args']['n_open']
                     for t in range(T)], float)
    sec = np.array(ms)
    traded = np.array([out[str(t)].get('traded', 0) > 0 for t in range(T)])
    nd = np.array([t not in dec for t in range(T)]) & ~traded
    sale_months = np.array([t not in dec for t in range(T)]) & traded
    # bucket by live rows of the previous month (the rows month t works on)
    buckets = []
    order = np.argsort(rows[nd])
    xs, ys = rows[nd][order], sec[nd][order]
    for chunk in np.array_split(np.arange(len(xs)), 5):
        if len(chunk):
            buckets.append((float(xs[chunk].mean()), float(np.median(ys[chunk])) * 1e6))
    fit = np.polyfit(rows[nd], sec[nd], 1) if nd.sum() > 2 else (0, 0)
    created = [out[str(t)]['created_rows'] for t in range(T)]
    return {'buckets_rows_us': buckets, 'slope_us_per_row': fit[0] * 1e6,
            'intercept_us': fit[1] * 1e6, 'decision_ms_median': float(np.median(sec[[t in dec for t in range(T)]])) * 1e3,
            'quiet_us_median': float(np.median(sec[nd])) * 1e6 if nd.any() else None,
            'quiet_months': int(nd.sum()), 'sale_months': int(sale_months.sum()),
            'sale_us_median': float(np.median(sec[sale_months])) * 1e6 if sale_months.any() else None,
            'live_rows_first_last_max': (rows[1], rows[-1], rows.max()),
            'created_rows_end': created[-1],
            'live_cohorts_max': max(out[str(t)]['live_cohorts'] for t in range(T))}


def main(paths):
    rs = [load(p) for p in paths]
    for r in rs:
        print('====', r['_name'])
        print(' split:', json.dumps({k: (round(v, 3) if isinstance(v, float) else v)
                                     for k, v in split_row(r).items()}))
        print(' repeats:', repeats_row(r))
        try:
            print(' per-month:', per_month(r))
        except Exception as e:  # noqa: BLE001
            print(' per-month: n/a', e)
        o = r['outputs']
        print(' identities:', o['identities_rel'], 'replay:', r.get('replay', {}).get('ok'),
              {k: r.get('replay', {}).get(k) for k in ('cash_rel_err', 'units_rel_err')})
        print(' closing mv/cash:', o['closing_mv'], o['closing_cash'], 'opening target',
              o['opening_target'])
        dec = o['decisions']
        pools = [d['pool'] for d in dec.values()]
        sel = [d['selected'] for d in dec.values()]
        print(' decisions:', len(dec), 'pool mean', np.mean(pools), 'selected mean', np.mean(sel),
              'max', max(sel), 'sum', sum(sel))
        print(' shortfall months:', sum(1 for m in o['months'].values() if m['shortfall'] > 0),
              'trade months', r.get('trade_months'))
        print(' gap pre/post norm (first 3 dec):',
              [(round(d['gap_pre_norm'], 1), round(d['gap_post_norm'], 1),
                round(d['liab_sens_norm'], 1)) for d in list(dec.values())[:3]])
        inv = r['inventory']
        print(' cache by space:', inv['by_space'])
        big = sorted(inv['by_cell'].items(), key=lambda kv: -kv[1]['bytes'])[:8]
        print(' biggest cells:', big)
        print(' candidate cells:', {k: v for k, v in inv['by_cell'].items() if 'candidate' in k})
        dead = r['dead_cohorts']
        print(' dead cohorts:', len(dead), 'rows', sum(v['rows'] for v in dead.values()),
              'bytes', sum(v['book_bytes'] + v['receipts_bytes'] for v in dead.values()))
        print(' release probe:', r.get('release_probe'))
        print(' rss: load', r['rss_after_load_mb'], 'peak', r['peak_rss_run_mb'], 'after run',
              r['rss_after_run_mb'], 'after outputs', r['rss_after_outputs_mb'])


if __name__ == '__main__':
    main(sys.argv[1:])
