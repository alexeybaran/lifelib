"""Form C against the reference instrument by instrument (compiled or exported model).

usage: python check_c.py KIND N      (KIND cy | ex | live)  -> results/check_c_units_{KIND}_{N}.json
Checks the structure (funding months, the new issue bought per decision and class, which
instruments are held each month) and the size of the differences in units, cash and value.
"""
import json, pickle, sys
import numpy as np
import run_model as rm

kind, n = sys.argv[1], int(sys.argv[2])
m, tb, _, _ = rm.load('C', kind, n)
R = pickle.load(open(f'/root/alm_build/m2/n1/ref_{n}.pkl', 'rb'))
s = m.Run[0]
rm.nalm.run_months(s)
nopen, G, dmon = s.nopen, s.G, list(s.dmon())
fund_ref = [t for t, x in enumerate(R['months']) if x['method'] == 'prorata_funding']
fund_c = [t for t in range(600) if not s.isdec()[t] and s.fs(t) > 0]
cohort_rows = {}
for j, dm in enumerate(dmon):
    ii = [nopen + j * G + g for g in range(G) if s.grow(nopen + j * G + g) >= 0]
    cohort_rows[dm + 1] = sorted(ii, key=lambda i: s.prow(i))
shape_bad = zero_bad = 0
maxrel = maxabs = 0.0
equal_months = 0
n_held = 0
for t, x in enumerate(R['months']):
    eq = True
    for d, u in x['qty'].items():
        ii = list(range(nopen)) if d not in cohort_rows else cohort_rows[d]
        if len(ii) != len(u):
            shape_bad += 1
            eq = False
            continue
        c = np.array([s.units(i, t) for i in ii])
        zero_bad += int(np.sum((c == 0) != (u == 0)))
        n_held += int(np.sum(u != 0))
        dif = np.abs(c - u)
        if dif.max() > 0:
            eq = False
        maxabs = max(maxabs, float(dif.max()))
        nz = u != 0
        if nz.any():
            maxrel = max(maxrel, float(np.max(dif[nz] / np.abs(u[nz]))))
    # instruments held in C that the reference does not hold
    keys = set(x['qty'])
    for dm, ii in cohort_rows.items():
        if dm not in keys and dm <= t + 1:
            zero_bad += sum(s.units(i, t) != 0.0 for i in ii)
    equal_months += eq
out = dict(kind=kind, n=n, funding_months_ref=len(fund_ref), funding_months_c=len(fund_c),
           funding_same=fund_ref == fund_c, cohort_shape_mismatch=shape_bad,
           held_pattern_mismatch=zero_bad, held_instrument_months=n_held,
           months_units_bit_equal=equal_months, units_maxabs=maxabs, units_maxrel=maxrel,
           new_issues=sum(len(v) for v in cohort_rows.values()))
(rm.HERE / 'results' / f'check_c_units_{kind}_{n}.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out))
