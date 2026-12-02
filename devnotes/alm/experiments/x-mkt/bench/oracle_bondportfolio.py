"""Oracle run: a G2++ ScenarioSet -> BondPortfolio curve inputs -> BondPortfolio (live modelx)
-> compare its npv with assetkern.npv_dates on the same contexts and BondPortfolio's own flows.

usage: oracle_bondportfolio.py LIFELIB_ASSETS_DIR WORK_DIR OUT_JSON
"""
import csv
import json
import shutil
import subprocess
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.path.expanduser(os.environ.get('XMKT_PATH', str(HERE.parent))))
import assetkern  # noqa: E402
import marketlib  # noqa: E402
from scenariolib import schema as sc, g2pp, bondportfolio as bpa  # noqa: E402

LIFELIB = HERE.parents[4]
assets_dir, work, out_json = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sample = assets_dir / 'bond_portfolio'
inputs = work / 'inputs'
shutil.rmtree(work, ignore_errors=True)
inputs.mkdir(parents=True)
for f in ('bonds.csv', 'coupon_rates.csv'):
    shutil.copy(sample / f, inputs / f)

# G2++ USD curve, two scenarios, a day grid (exact for the ZeroCurve mapping) to 50 years
xlsx = LIFELIB / 'lifelib' / 'libraries' / 'economic' / 'g2pp_input.xlsx'
kt, kl = g2pp.read_knots(xlsx, 'USD_BASE')
f = g2pp.G2ppFactors.simulate('USD', kt, kl, 0.773, 0.082, 0.022, 0.0104, -0.7, 60, 4, 11)
days = [0, 7, 30, 91, 182, 365, 730, 1095, 1826, 2557, 3652, 5479, 7305, 10957, 14610, 18262]
base = bpa.date_to_serial(__import__('datetime').date(2015, 9, 16))
s1 = g2pp.one_currency(f, bpa.day_grid(days), base_date=base)
# add flat spread roles IG and HY (BondPortfolio's spread ids), Compounded Annual
roles = s1.roles + (sc.CurveRole('IG.USD', 'spread', 'USD', bucket='IG', base='USD.OIS',
                                 spread_comp=1, spread_freq=1),
                    sc.CurveRole('HY.USD', 'spread', 'USD', bucket='HY', base='USD.OIS',
                                 spread_comp=1, spread_freq=1))
zero = np.empty((2, len(s1.months), 3, len(days)))
for j, s in enumerate((0, 3)):
    p = s1.path(s)
    zero[j, :, 0] = p.zero[:, 0]
    zero[j, :, 1] = 0.0080 + 0.0005 * j
    zero[j, :, 2] = 0.0310 + 0.0010 * j
sset = sc.from_arrays(base_date=base, months=s1.months, grid=s1.grid, roles=roles,
                      currencies=('USD',), reporting_ccy='USD', zero=zero)
months = [0, 6, 12, 24, 36]
res = bpa.write_curve_inputs(sset, inputs, disc_role='USD.OIS', scenarios=[0, 1], months=months)
run = subprocess.run([sys.executable, str(sample / 'run.py'), '--inputs', str(inputs),
                      '--out', str(work / 'out'), '--mode', 'modelx'],
                     capture_output=True, text=True, cwd=assets_dir)
if run.returncode:
    print(run.stdout[-3000:], run.stderr[-3000:])
    raise SystemExit('BondPortfolio failed')

# our side: flows from BondPortfolio's cashflows.csv, contexts from the same set
bonds = list(csv.DictReader(open(inputs / 'bonds.csv')))
keys = [b['bond_key'] for b in bonds]
flows = {k: [] for k in keys}
for r in csv.DictReader(open(work / 'out' / 'cashflows.csv')):
    flows[r['bond_key']].append((bpa.date_to_serial(__import__('datetime').date.fromisoformat(r['date'])),
                                 float(r['amount'])))
row_ptr, day, amt = [0], [], []
for k in keys:
    for d, a in flows[k]:
        day.append(d)
        amt.append(a)
    row_ptr.append(len(day))
row_ptr, day, amt = np.array(row_ptr, np.int64), np.array(day, np.int64), np.array(amt)
sid = [b['spread_id'] for b in bonds]
info = marketlib.SetInfo(sset)
curve = np.array([info.role_index[f'{x}.USD'] if x else 0 for x in sid], dtype=np.int32)
n = len(keys)
worst, count, rows = 0.0, 0, []
for j in range(2):
    model = {(int(r['t']), r['bond_key']): r for r in
             csv.DictReader(open(work / 'out' / f'valuation_scen{j + 1}.csv'))}
    for t, m in enumerate(months):
        ctx = marketlib.make_context(info, sset.path(j), m)
        out = np.empty(n)
        # spread bonds: the spread role's own (flat) spread through df(c) == df_spread(c, ..., 0)
        assetkern.npv_dates(ctx, row_ptr, day, amt, curve, np.zeros(n), np.zeros(n, np.int8),
                            2, -1, res['val_dates'][t], out)
        for b, k in enumerate(keys):
            r = model[(t, k)]
            if r['expired'] in ('1', 'True', 'true'):
                continue
            ref = float(r['npv'])
            if ref == 0.0:
                continue
            e = abs(out[b] / ref - 1)
            worst = max(worst, e)
            count += 1
            rows.append([j + 1, t, k, ref, out[b], e])
result = dict(context_module=marketlib.context.__file__, exact_curve=res['exact_curve'], flat_spreads=res['flat_spreads'],
              compared=count, max_rel_diff=worst, bit_equal=sum(1 for r in rows if r[3] == r[4]))
print(json.dumps(result))
out_json.parent.mkdir(parents=True, exist_ok=True)
out_json.write_text(json.dumps({**result, 'rows': rows}, indent=1))
