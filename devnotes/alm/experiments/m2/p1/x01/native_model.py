"""X1 addition: the native-call granularities inside a modelx model -- live, exported, compiled
by modelx-cython without and with ``native_kernels`` (its item 7, aa2867b).

Model NatK, Space S; References bound at load (books, contexts and output arrays are not
exported): A (attached books, per cohort-month k), B (nlegkern.PBook per k), X (contexts per
k), NP (packages per k), O0/O1/O2 (output arrays per k), al (assetlib), nk (nkern.nlegkern).
Cells:
  cv1(k)     al.values(A[k], X[k])                       per cohort-month, Python-level entry
  cv2(k)     nk.cohort_values(B[k], X[k], O0[k], O1[k], O2[k])   per cohort-month, kernel call
  cv3(k)     loop p: nk.pkg_value(B[k], X[k], p)         per package-month, inside one Cell
  ci(k, p)   nk.pkg_value(B[k], X[k], p)                 one Cell per package-month
  run1..run3, runi: drivers summing the above over k (and p).

usage:
  python native_model.py build DIR            live model -> DIR/NatK_nomx (export)
  python native_model.py run DIR MODE [--stride S]   MODE: live | exported | compiled | native
     (compiled: DIR/plain/NatK_nomx_cy; native: DIR/native/NatK_nomx_cy)
Appends one JSON line to results/native_model.jsonl.
Environment: PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy:
/root/alm_build/m2/a2/native (forks read-only; modelx-cython at 2bcf366, which has aa2867b).
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

CELLS = {
    'cv1': '''def cv1(k):
    return al.values(A[k], X[k]).pv[0]
''',
    'cv2': '''def cv2(k):
    return nk.cohort_values(B[k], X[k], O0[k], O1[k], O2[k])
''',
    'cv3': '''def cv3(k):
    b = B[k]
    x = X[k]
    s = 0.0
    for p in range(NP[k]):
        s += nk.pkg_value(b, x, p)
    return s
''',
    'ci': '''def ci(k, p):
    return nk.pkg_value(B[k], X[k], p)
''',
    'run1': '''def run1():
    s = 0.0
    for k in range(K):
        s += cv1(k)
    return s
''',
    'run2': '''def run2():
    s = 0.0
    for k in range(K):
        s += cv2(k)
    return s
''',
    'run3': '''def run3():
    s = 0.0
    for k in range(K):
        s += cv3(k)
    return s
''',
    'runi': '''def runi():
    s = 0.0
    for k in range(K):
        for p in range(NP[k]):
            s += ci(k, p)
    return s
''',
}


def build(d):
    import modelx as mx
    sys.path.insert(0, '/root/alm_build/m2/a2/native')
    from nkern import nlegkern
    from almcore import assetlib
    m = mx.new_model('NatK')
    s = m.new_space('S')
    s.al = assetlib
    s.nk = nlegkern
    s.K = 1
    for r in ('A', 'B', 'X', 'NP', 'O0', 'O1', 'O2'):
        setattr(s, r, [0])
    for name, src in CELLS.items():
        s.new_cells(name, src)
    return m


def bind(s, items, stride):
    import numpy as np
    A, B, X, n = items
    s.A, s.B, s.X = A, B, X
    s.NP = [int(v) for v in n]
    s.K = len(A)
    s.O0 = [np.empty(v) for v in n]
    s.O1 = [np.empty(v) for v in n]
    s.O2 = [np.empty(v) for v in n]


def main():
    a = sys.argv[1:]
    d = Path(a[1])
    if a[0] == 'build':
        sys.path.insert(0, str(HERE.parents[3] / 'm2'))
        import env
        env.setup()
        m = build(d)
        d.mkdir(parents=True, exist_ok=True)
        m.export(str(d / 'NatK_nomx'))
        print('exported', d / 'NatK_nomx')
        return
    mode = a[2]
    stride = int(a[a.index('--stride') + 1]) if '--stride' in a else 50
    load = os.getloadavg()
    sys.path.insert(0, str(HERE))
    import native_calls as nc          # sets up the environment and the nkern path
    from almcore import assetlib
    path, att, pb, items = nc.workload(stride)
    A = [att[dd] for dd, t, c in items]
    B = [pb[dd] for dd, t, c in items]
    X = [c for dd, t, c in items]
    import numpy as np
    n = np.array([b.npkg for b in B], np.int64)
    ref = [assetlib.values(x_a, x) for x_a, x in zip(A, X)]      # warm the contexts
    # references summed in the drivers' order (Python's sum() of floats is compensated)
    ref1 = ref3 = refi = 0.0
    for r in ref:
        ref1 += float(r.pv[0])
        c = 0.0
        for v in r.pv:
            c += float(v)
            refi += float(v)
        ref3 += c
    t0 = time.perf_counter()
    if mode == 'live':
        m = build(d)
        s = m.S
    else:
        sub = {'exported': '.', 'compiled': 'plain', 'native': 'native'}[mode]
        name = 'NatK_nomx' if mode == 'exported' else 'NatK_nomx_cy'
        sys.path.insert(0, str((d / sub).resolve()))
        import importlib
        mod = importlib.import_module(name)
        m = mod.mx_model
        s = m.S
    t_load = time.perf_counter() - t0
    bind(s, (A, B, X, n), stride)
    res = dict(mode=mode, stride=stride, loadavg_start=load, cohort_months=len(A),
               package_months=int(n.sum()), load_s=t_load)
    for drv, refv in (('run1', ref1), ('run2', None), ('run3', ref3), ('runi', refi)):
        f = getattr(s, drv)
        t0 = time.perf_counter()
        v = f()
        dt = time.perf_counter() - t0
        res[drv] = dict(s=dt, ns_per_pkg_month=1e9 * dt / int(n.sum()),
                        equal=None if refv is None else bool(v == refv))
    res['run2_arrays_equal'] = bool(all(np.array_equal(o, r.pv) for o, r in zip(s.O0, ref)))
    with open(HERE / 'results' / 'native_model.jsonl', 'a') as fh:
        fh.write(json.dumps(res) + '\n')
    print(json.dumps(res))


if __name__ == '__main__':
    main()
