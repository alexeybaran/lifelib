"""PC1: what the compiler does with a window declared on a scalar-valued Cell.
  python scalar_case.py export DIR ; mx2cy Scal_nomx --sample scalar_sample.py ; python scalar_case.py run DIR"""
import sys
from pathlib import Path


def x(t):
    return 1.0 if t == 0 else x(t - 1) * 1.001 + 0.5 * y(t - 1)


def y(t):
    return 2.0 if t == 0 else y(t - 1) * 0.999 + 0.25 * x(t - 1)


if sys.argv[1] == 'export':
    import modelx as mx
    m = mx.new_model('Scal')
    s = m.new_space('S')
    s.new_cells('x', formula=x)
    s.new_cells('y', formula=y)
    s.x.set_retention(window=1, every=12)
    mx.export_model(m, Path(sys.argv[2]) / 'Scal_nomx')
else:
    sys.setrecursionlimit(20000)
    sys.path.insert(0, sys.argv[2])
    import importlib
    vals = {}
    for pkg in ('Scal_nomx', 'Scal_nomx_cy'):
        s = importlib.import_module(pkg).mx_model.S
        vals[pkg] = [s.x(t) for t in range(601)] + [s.x(t) for t in (5, 599, 13)]
        print(pkg, 'kept x:', sorted(k for k in s._v_x if k is not None)[:5] if hasattr(s, '_v_x') else 'not visible')
    print('compiled == exported:', vals['Scal_nomx'] == vals['Scal_nomx_cy'])
