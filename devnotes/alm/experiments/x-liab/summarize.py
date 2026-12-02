"""Tables of REPORT.md from results/*.json; projected cost for W1-size liabilities.

    python summarize.py [--npz ANALYSIS/hetero2000_s1_all.npz]   -> results/summary.json + stdout
"""
import argparse, json
from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parent / 'results'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--npz', default='/home/user/alm_build/x-liab/analysis/hetero2000_s1_all.npz')
    a = p.parse_args()
    t = json.loads((R / 'timing.json').read_text())
    out = {'timing': {}}
    print(f"{'run':60s} {'min s':>8s} {'med s':>8s} {'us/val':>7s} {'RSS MB':>7s}")
    for k, v in t.items():
        out['timing'][k] = {x: v[x] for x in ('sweep_min_s', 'sweep_median_s', 'per_valuation_us_min',
                                               'peak_rss_mb_max', 'valuations', 'curves', 'policies',
                                               'closes', 'repeats', 'loadavg_1min')}
        print(f"{k:60s} {v['sweep_min_s']:8.2f} {v['sweep_median_s']:8.2f} "
              f"{v['per_valuation_us_min']:7.1f} {v['peak_rss_mb_max']:7.0f}")
    # remaining-month scaling from 42 closes to 50 (W1: 50 annual decisions)
    info = np.load(a.npz)['info']
    rem = info[..., 0]                           # (policies, 42 closes)
    last = rem[:, -1]
    extra = sum(np.maximum(0, last - 12 * k).sum() for k in range(1, 9))
    scale50 = (rem.sum() + extra) / rem.sum()
    out['closes_42_to_50_scale'] = float(scale50)
    key = 'hostB-lib313-hetero2000 | --mode pershock --shocks {} | w1'
    proj = {}
    for name, cfg in (('13 curves (12 keys)', 'S12'), ('6 curves (5 keys)', 'S5'),
                      ('1 curve (base only: discount-only sensitivities)', 'BASE')):
        k = key.format(cfg)
        if k in t:
            proj[name] = t[k]['sweep_min_s'] * (10_000 / t[k]['policies']) * scale50
    k4 = 'lib314t-hetero2000 | --mode pershock --shocks S5 | w4'
    k1 = 'lib314t-hetero2000 | --mode pershock --shocks S5 | w1'
    if k4 in t and k1 in t:
        out['scaling_4w'] = t[k1]['sweep_min_s'] / t[k4]['sweep_min_s']
        out['scaling_2w'] = t[k1]['sweep_min_s'] / t['lib314t-hetero2000 | --mode pershock --shocks S5 | w2']['sweep_min_s']
    out['projection_10000_policies_50_dates_one_thread_s'] = proj
    rows = [  # (label, timing key, policies the timed book stands for); all on host B
        ('A baseline: 12 keys, seriatim, 3.13, 1 thread', 'hostB-lib313-hetero2000 | --mode pershock --shocks S12 | w1', 2000),
        ('B 5 keys', 'hostB-lib313-hetero2000 | --mode pershock --shocks S5 | w1', 2000),
        ('B2 5 keys, caches sized to the book', 'tight313-hetero2000 | --mode pershock --shocks S5 | w1', 2000),
        ('C 5 keys, dense Market.rate, 3.14t, 1 thread', 'denserate314t-hetero2000 | --mode pershock --shocks S5 | w1', 2000),
        ('D 5 keys, dense Market.rate, 3.14t, 4 workers', 'denserate314t-hetero2000 | --mode pershock --shocks S5 | w4', 2000),
        ('E = B + 10x compression (1,000 points), 3.13, 1 thread', 'tight313-compressed10000k1000 | --mode pershock --shocks S5 | w1', 10000),
        ('F = D + 10x compression, 4 workers', 'denserate314t-compressed10000k1000 | --mode pershock --shocks S5 | w4', 10000),
    ]
    comb = {}
    for label, k, n in rows:
        if k in t:
            sec = t[k]['sweep_min_s'] * (10_000 / n) * scale50
            comb[label] = {'seconds_10000_policies_50_dates': sec}
    base = comb.get(rows[0][0], {}).get('seconds_10000_policies_50_dates')
    for v in comb.values():
        v['speedup_vs_baseline'] = base / v['seconds_10000_policies_50_dates'] if base else None
    out['combinations'] = comb
    print(json.dumps({k: v for k, v in out.items() if k != 'timing'}, indent=1))
    (R / 'summary.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
