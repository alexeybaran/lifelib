import sys
_saved = list(sys.path)
sys.path.insert(0, '/home/user/alm_build/m2-a2/devnotes/alm/experiments/m2/p1/x01')
import native_calls as nc
import native_model as nm
import numpy as np
sys.path[:] = _saved   # modelx-cython checks that the sample leaves sys.path as it was
from NatK_nomx import mx_model as m
path, att, pb, items = nc.workload(300)
A = [att[d] for d, t, c in items]
B = [pb[d] for d, t, c in items]
X = [c for d, t, c in items]
nm.bind(m.S, (A, B, X, np.array([b.npkg for b in B])), 300)
m.S.run1(); m.S.run2(); m.S.run3(); m.S.runi()
