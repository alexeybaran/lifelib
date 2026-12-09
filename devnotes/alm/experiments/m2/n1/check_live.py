"""Live (unexported) form K or C against the reference pickles.  usage: check_live.py K|C N"""
import pickle, sys, time
import nenv  # noqa: F401
import numpy as np
import ref
import nalm

form, n = sys.argv[1], int(sys.argv[2])
path, spec, S, mis, info = ref.setup(n)
t0 = time.perf_counter()
refs, tb = nalm.path_arrays(path, spec, S)
print('path arrays', round(time.perf_counter() - t0, 2), 's')
R = pickle.load(open(f'/root/alm_build/m2/n1/ref_{n}.pkl', 'rb'))
build = nalm.build_k if form == 'K' else nalm.build_c
m = build(refs, tb, [0.0])
sys.setrecursionlimit(100000)
t0 = time.perf_counter()
s = m.Run[0]
cr, v = nalm.run_months(s)
print('live run', round(time.perf_counter() - t0, 2), 's')
rc = np.array([x['cash_rep'] for x in R['months']]); rv = np.array([x['value'] for x in R['months']])
bad = np.flatnonzero((cr != rc) | (v != rv))
print('months differing', len(bad), 'first', bad[:5])
if len(bad):
    t = bad[0]; x = R['months'][t]
    print('t', t, 'cash', cr[t], rc[t], 'value', v[t], rv[t], x['method'])
    for k in range(2):
        print(' cash_pre', s.cash_pre(k, t), x['cash_pre'][k], 'rec', s.receipts(k, t), x['receipts'][k], 'tc', s.tcash(k, t), x['tc'][k])
    for k in range(3):
        print(' mtm_pre', s.mtm_pre(k, t), x['mtm_pre'][k], 'post', s.mtm_post(k, t), x['mtm_post'][k])
    print(' value_pre', s.value_pre(t), x['value_pre'], 'liq', s.liq_pre(t), x['liq'], 'need', s.need(t), x['need'])
print('max abs diff cash', np.max(np.abs(cr - rc)), 'value', np.max(np.abs(v - rv)))
# full vectors and cohort order
nd = dict(cash=0, coll=0, receipts=0, mtm_pre=0, mtm_post=0, tc=0, order=0, units=0)
for t, x in enumerate(R['months']):
    nd['cash'] += any(s.cash(k, t) != x['cash'][k] for k in range(2))
    nd['coll'] += any(s.coll(j, t) != x['coll'][j].sum() for j in range(3))
    nd['receipts'] += any(s.receipts(k, t) != x['receipts'][k] for k in range(2))
    nd['mtm_pre'] += any(s.mtm_pre(j, t) != x['mtm_pre'][j] for j in range(3))
    nd['mtm_post'] += any(s.mtm_post(j, t) != x['mtm_post'][j] for j in range(3))
    nd['tc'] += any(s.tcash(k, t) != x['tc'][k] for k in range(2))
    if form == 'K':
        nd['order'] += s.bk.order(t) != x['order']
        nd['units'] += not np.array_equal(s.bk.units_row(0, t), x['qty'][0]) if 0 in x['qty'] else 0
print('months with a difference per figure', nd)
