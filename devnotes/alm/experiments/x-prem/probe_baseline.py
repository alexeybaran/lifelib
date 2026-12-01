"""Minimal reproducers of baseline behaviours met while building X-PREM.

    python probe_baseline.py OUT_DIR

1. export rewrites a keyword *name* that equals a Reference name (``math.isclose(a, b, abs_tol=abs_tol)``
   becomes ``abs_tol=self.abs_tol`` -> ``self.abs_tol=self.abs_tol``): the exported package does not import (SyntaxError).
2. ``space[(x,)]`` on a one-parameter Space: live modelx unpacks the 1-tuple, the export binds
   the parameter to the tuple.
3. a Cell may not delete an ItemSpace of a child Space (release inside a formula), live.
4. live collect result per argument tuple: retained until clear_items(); no per-key release.
"""
import importlib
import shutil
import sys
from pathlib import Path

import modelx as mx


def report(name, fn):
    try:
        print(f'{name}: OK {fn()}')
    except Exception as e:     # noqa: BLE001
        print(f'{name}: {type(e).__name__}: {str(e).splitlines()[0][:200]}')


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m = mx.new_model('Repro')
    s = m.new_space('S')
    s.abs_tol = 1e-9
    s.math = __import__('math')
    s.new_cells('c', lambda: math.isclose(1.0, 1.0, abs_tol=abs_tol))
    p = m.new_space('P', formula=lambda x: None)
    p.new_cells('v', lambda: x)
    q = m.new_space('Q', formula=lambda i: None)
    t = q.new_space('T', formula=lambda x: None)
    t.new_cells('v', lambda: x * i)
    q.new_cells('solve_and_release', "lambda: [T[k].v() for k in (1.0, 2.0)] and T.clear_items()")
    report('1 live c()', lambda: m.S.c())
    report('2 live P[(3,)].v()', lambda: m.P[(3,)].v())
    report('3 live Q[1].solve_and_release()', lambda: m.Q[1].solve_and_release())
    if (out / 'Repro_nomx').exists():
        shutil.rmtree(out / 'Repro_nomx')
    m.export(out / 'Repro_nomx')
    sys.path.insert(0, str(out))
    report('1 export import', lambda: importlib.import_module('Repro_nomx'))
    src = (out / 'Repro_nomx' / '_mx_classes.py').read_text()
    line = [ln.strip() for ln in src.splitlines() if 'isclose(' in ln]
    print('  exported line:', line)
    # rename the reference so that the package imports, then test 2
    m.S.c.formula = lambda: math.isclose(1.0, 1.0, abs_tol=tol_ref)
    m.S.tol_ref = 1e-9
    del m.S.abs_tol
    shutil.rmtree(out / 'Repro_nomx')
    m.export(out / 'Repro_nomx')
    for k in list(sys.modules):
        if k.startswith('Repro_nomx'):
            del sys.modules[k]
    em = importlib.import_module('Repro_nomx').mx_model
    report('2 export P[(3,)].v()', lambda: em.P[(3,)].v())

    # 4: live collect results per distinct argument
    c = m.new_space('C', formula=lambda i, prem: None)
    c.new_cells('pts', lambda: (0, 1, 2))
    c.new_cells('v', lambda: i * prem)
    c.set_collect(over={'i': c.pts}, outputs=lambda: {'sum': {'v': v()}})
    for k in range(40):
        c.collect(float(k))
    print('4 live collect results held after 40 arguments:', len(c._impl.collect_runner.data))
    c.clear_items()
    print('  after clear_items():', len(c._impl.collect_runner.data))
    m.close()


if __name__ == '__main__':
    main(sys.argv[1])
