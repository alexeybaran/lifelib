"""Debugging aid: compare drv/dump_main.mojo output (one policy, every constant and month cell) with the reference
interpreter, cell by cell.   python3 tools/cmp_cells.py MODEL PREC ROW DUMP.bin [N_PRINT]"""
# compare the Mojo dump of one policy with the reference interpreter, cell by cell (first divergence)
import sys, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(os.path.join(HERE, "..", ".."))
sys.path.insert(0, "reference")
from interp import Interp
m, prec, row, dump = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
S = json.load(open(f'schedule/{m}.json'))
idir = os.path.normpath(os.path.join('schedule', S['inputs']['dir']))
it = Interp(S, idir, prec)
np.seterr(all='ignore')
# replicate Interp.policy with recording
from interp import Policy, ERR, f2i
st = Policy(); st.row, st.k, st.cur, st.lz, st.err, st.err_cell = row, {}, {}, {}, 0, 0
st.ring = {nm: [z] * rs[1] for (nm, _, _, rs, ty, z) in it.c_month if rs}
consts = []
for nm, fn in it.c_const:
    st.k[nm] = fn(st, 0, {}); consts.append((nm, float(st.k[nm])))
hz = st.k[S['horizon']['constant']]
L = 0 if st.err else (f2i(float(hz)) if S['horizon']['type'] == 'f64' else int(hz)); L = min(L, it.T); st.L = L
dmax = S['month']['max_delay']
NK, NC = len(consts), len(it.c_month)
d = np.fromfile(dump, '<f8')
for j, (nm, v) in enumerate(consts):
    if d[j] != v and not (np.isnan(d[j]) and np.isnan(v)):
        print('const differs', nm, d[j], v, 'rel', abs(d[j]-v)/max(abs(v),1e-300))
nd = 0
mx = {}
for t0 in range(L + dmax):
    for ci, (nm, dl, fn, rs, ty, z) in enumerate(it.c_month):
        t = t0 - dl; v = z
        if 0 <= t < L:
            v = fn(st, t, {})
            if rs: st.ring[nm][t & (rs[1] - 1)] = v
        st.cur[nm] = v
        mv = d[NK + t0 * NC + ci]
        rr = abs(mv-float(v))/max(abs(float(v)),1e-30)
        mx[nm] = max(mx.get(nm,0), rr) if mv == mv else 9
        if mv != float(v):
            nd += 1
            if nd <= int(sys.argv[5] if len(sys.argv) > 5 else 8):
                print(f't0 {t0} cell {nm} mojo {mv!r} interp {float(v)!r} rel {abs(mv-float(v))/max(abs(float(v)),1e-300):.2e}')
print('differing cell values', nd, 'of', (L + dmax) * NC)
print(sorted(((v,k) for k,v in mx.items() if v>0), reverse=True)[:14])
