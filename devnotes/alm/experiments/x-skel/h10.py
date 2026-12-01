"""H10: scale the measured compiled split to W1 (PLAN.md section 2).

W1: one scenario, 600 months, annual decisions (50), ~5,000 active instruments throughout,
10,000 instruments created over the run (so ~200 per decision cohort, ~50 cohorts), value/risk at
decision dates only, 10,000 policies.  Budget: assets + portfolio <= 5 s one thread, <= 1 GB;
liabilities reported separately.

Per-component unit costs are fitted on the measured compiled run with 5,000 opening bonds
(rows run off from 5,000 to ~80 over the horizon, so the fit spans the range):
  * market: seconds per curve built (base curve every month + 12 key curves per decision);
  * recursion months by kind (quiet / sale / decision): t = c0 + c_row * live_rows + c_coh * cohorts;
  * liabilities: compiled seconds per policy for the whole run (1,050 policies).

    python h10.py results/rerun
"""
import json
import sys
from pathlib import Path

import numpy as np


def fit(ms, rows, coh, mask):
    X = np.column_stack([np.ones(mask.sum()), rows[mask], coh[mask]])
    beta, *_ = np.linalg.lstsq(X, ms[mask], rcond=None)
    return beta


def main(d):
    d = Path(d)
    r = json.loads((d / 'full_compiledB_shipped_b5000.json').read_text())
    s = r['split']
    T = len(r['month_seconds']) - 1
    J = 12
    n_dec = len(r['outputs']['decisions'])
    curves = (T + 1) + n_dec * J
    c_curve = s['market'] / curves
    mo = r['outputs']['months']
    ms = np.array(r['month_seconds'][1:])
    rows = np.array([r['args']['n_open']] + [mo[str(t)]['live_rows'] for t in range(T - 1)], float)
    coh = np.array([1] + [mo[str(t)]['live_cohorts'] for t in range(T - 1)], float)
    dec = np.array([str(t) in r['outputs']['decisions'] for t in range(T)])
    traded = np.array([mo[str(t)]['traded'] > 0 for t in range(T)])
    q, sl = ~dec & ~traded, ~dec & traded
    bq, bs, bd = fit(ms, rows, coh, q), fit(ms, rows, coh, sl), fit(ms, rows, coh, dec)
    f_sale = sl.sum() / max(1, (~dec).sum())

    # W1
    M, D, rows_w, coh_w, pol_w = 600, 50, 5000.0, 50.0, 10000
    one = lambda b: float(b[0] + b[1] * rows_w + b[2] * coh_w)  # noqa: E731
    market_all = c_curve * ((M + 1) + D * J)
    market_dec = c_curve * (D * (J + 1))
    rec = D * one(bd) + (M - D) * (f_sale * one(bs) + (1 - f_sale) * one(bq))
    rec_no_sales = D * one(bd) + (M - D) * one(bq)

    l = json.loads((d / 'full_compiledB_twins1050_b5000.json').read_text())
    ls = l['split']
    per_pol = (ls['liab_actual'] + ls['liab_val']) / l['policies']
    out = {
        'measured': {'T': T, 'decisions': n_dec, 'curves': curves, 'market_s': s['market'],
                     'sec_per_curve': c_curve, 'f_sale_months': float(f_sale),
                     'quiet_fit_us': (bq * 1e6).round(3).tolist(),
                     'sale_fit_us': (bs * 1e6).round(3).tolist(),
                     'decision_fit_us': (bd * 1e6).round(3).tolist(),
                     'recursion_s': s['recursion'], 'liab_s_per_policy': per_pol,
                     'peak_rss_mb': r['peak_rss_run_mb'],
                     'rss_market_mb': s['rss_after_market'] - r['rss_after_load_mb']},
        'W1': {'market_monthly_curves_s': market_all, 'market_decision_curves_only_s': market_dec,
               'recursion_s': rec, 'recursion_if_no_monthly_sales_s': rec_no_sales,
               'assets_portfolio_s': market_all + rec,
               'liabilities_s_one_thread': per_pol * pol_w,
               'market_rss_mb': (s['rss_after_market'] - r['rss_after_load_mb']) * ((M + 1) + D * J) / curves,
               'receipts_blocks_mb': 10000 * 360 * 8 / 1e6},
    }
    print(json.dumps(out, indent=1, default=float))
    (d / 'h10.json').write_text(json.dumps(out, indent=1, default=float) + '\n')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'results/rerun')
