"""Read results after a compiled run, as Cell values (same Cell names in forms K and C).

usage: python transparency.py FORM N     -> results/transparency_{FORM}_{N}.json
Month 137 cash by currency and in the reporting currency, value by class after month 137, the
first funding month's sale, the last decision's purchases by class and trades by instrument,
and one opening instrument's and one new issue's units and value over time.  Reads are timed.
What each read is: form K's detail Cells are one native call reading the kernel's book (their
only precedent is closed(t), the month's kernel entry); form C's are Cells whose precedents are
the per-instrument Cells (units <- trade <- fct / fs <- class sums <- units(t - 1) ...).
"""
import json, pickle, sys, time
import numpy as np
import run_model as rm

form, n = sys.argv[1], int(sys.argv[2])
m, tb, _, _ = rm.load(form, 'cy', n)
s = m.Run[0]
t0 = time.perf_counter()
rm.nalm.run_months(s)
run_s = time.perf_counter() - t0
R = pickle.load(open(f'/root/alm_build/m2/n1/ref_{n}.pkl', 'rb'))
G = 9
nopen = n
dmon = [int(x) for x in s.dmon()] if form == 'C' else None
fund = [t for t, x in enumerate(R['months']) if x['method'] == 'prorata_funding']
decs = [t for t, x in enumerate(R['months']) if x['method'] == 'fixed']
NU = nopen + len(decs) * G
out = dict(form=form, n=n, run_s=run_s)
tr = time.perf_counter()
out['cash_137'] = [s.cash(k, 137) for k in range(2)]
out['cash_rep_137'] = s.cash_rep(137)
out['class_value_137'] = [s.class_value(g, 137) for g in range(G)]
out['funding_month'] = fund[0]
out['sold_funding_month'] = s.sold(fund[0])
last = decs[-1]
out['last_decision'] = last
out['buy_x_last'] = [s.buy_x(g, last) for g in range(G)]
tl = [(i, s.trade_i(i, last)) for i in range(NU)]
out['trades_last'] = {str(i): x for i, x in tl if x != 0.0}
first_new = next(i for i in range(nopen, NU) if s.units(i, decs[(i - nopen) // G]) != 0.0)
out['instrument_open'] = 0
out['units_open'] = [s.units(0, t) for t in range(600)]
out['value_open'] = [s.value_i(0, t) for t in range(600)]
out['instrument_new'] = first_new
out['units_new'] = [s.units(first_new, t) for t in range(600)]
out['value_new'] = [s.value_i(first_new, t) for t in range(600)]
out['reads_s'] = time.perf_counter() - tr
out['reads'] = 2 + 1 + G + 1 + G + NU + 4 * 600
out['ref_cash_137'] = [float(x) for x in R['months'][137]['cash']]
(rm.HERE / 'results' / f'transparency_{form}_{n}.json').write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if not isinstance(v, (list, dict))}))
