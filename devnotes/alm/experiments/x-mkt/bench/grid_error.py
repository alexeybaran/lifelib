"""Interpolation error of candidate tenor grids against the exact G2++ curve (accuracy, not time).

For lifelib's G2++ (EUR_BASE curve, the shipped parameters and seed), 40 paths x 9 dates, the
context's df at every whole-month tenor 1..1,140 and the annual rates dv01_sec reads
(``rate(12 | 60, forward)`` at forward offsets 0..600 months) are compared with the closed form.

    grid_error.py OUT_JSON
"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.path.expanduser(os.environ.get('XMKT_PATH', str(HERE.parent))))
import marketlib  # noqa: E402
from scenariolib import schema as sc, g2pp  # noqa: E402

LIFELIB = HERE.parents[4]
XLSX = LIFELIB / 'lifelib' / 'libraries' / 'economic' / 'g2pp_input.xlsx'
kt, kl = g2pp.read_knots(XLSX, 'EUR_BASE')
f = g2pp.G2ppFactors.simulate('EUR', kt, kl, 0.773, 0.082, 0.022, 0.0104, -0.7, 600, 40, 1234)


def dense_short():
    m = list(range(0, 25)) + list(range(27, 121, 3)) + list(range(132, 601, 12)) + \
        list(range(660, 1201, 60))
    return np.array(m, dtype=float) / 12.0


GRIDS = {}
for gname, g in (('standard_30', sc.standard_grid()), ('dense_short', dense_short()),
                 ('annual_104', np.concatenate([[0.0, 1 / 12, 0.25, 0.5], np.arange(1, 101, 1.0)]))):
    GRIDS[gname + '/linear_zero'] = (g, 'linear_zero')
    GRIDS[gname + '/loglinear_df'] = (g, 'loglinear_df')
GRIDS['monthly_1201/linear_zero'] = (sc.monthly_grid(1200), 'linear_zero')
dates = [0, 1, 12, 60, 120, 240, 360, 480, 540]
tenors = np.arange(1, 1141)
res = {}
import dataclasses  # noqa: E402
for name, (grid, interp) in GRIDS.items():
    sset = dataclasses.replace(g2pp.one_currency(f, grid), interp=interp)
    info = marketlib.SetInfo(sset)
    e_df, e_z, e_r12, e_r60 = 0.0, 0.0, 0.0, 0.0
    sum_r60, n_r60 = 0.0, 0
    for s in range(f.n_scen):
        p = sset.path(s)
        exact = f.log_p(np.array(dates), np.concatenate([[0.0], tenors / 12.0]), s)
        for j, a in enumerate(dates):
            ctx = marketlib.make_context(info, p, a, None, 1201)
            lp = np.log(np.asarray(ctx.df_table(0))[1:1141])
            ex = exact[j, 1:]
            e_df = max(e_df, float(np.max(np.abs(np.expm1(lp - ex)))))
            e_z = max(e_z, float(np.max(np.abs((lp - ex) / (tenors / 12.0)))))
            ex_full = np.concatenate([[0.0], ex])
            for fwd in range(0, 601, 6):
                for ten, key in ((12, 'r12'), (60, 'r60')):
                    if fwd + ten > 1140:
                        continue
                    got = ctx.annual_rate_months(0, ten, a + fwd)
                    want = math.exp((ex_full[fwd] - ex_full[fwd + ten]) * 12.0 / ten) - 1.0
                    d = abs(got - want)
                    if key == 'r12':
                        e_r12 = max(e_r12, d)
                    else:
                        e_r60 = max(e_r60, d)
                        sum_r60 += d
                        n_r60 += 1
    res[name] = dict(nodes=len(grid), bytes_per_path_curve=int(601 * len(grid) * 8),
                     max_rel_df=e_df, max_zero_bp=e_z * 1e4, max_fwd12_bp=e_r12 * 1e4,
                     max_fwd60_bp=e_r60 * 1e4, mean_fwd60_bp=sum_r60 / n_r60 * 1e4)
    print(name, json.dumps(res[name]))
Path(sys.argv[1]).parent.mkdir(parents=True, exist_ok=True)
Path(sys.argv[1]).write_text(json.dumps(res, indent=1))
