"""What import_module and copy do, on the modelx given by PYTHONPATH.
Run from this directory: PYTHONPATH=<modelx>:probe python probe_import_copy.py <out.json>"""
import json
import os
import sys
import tempfile

import modelx as mx
import numpy as np

import pm

out = {'modelx': os.path.dirname(mx.__file__)}


def tryit(k, f):
    try:
        v = f()
        out[k] = v if isinstance(v, (int, float, str, list, bool, type(None))) else repr(v)
    except Exception as e:
        lines = [x for x in str(e).splitlines() if x.strip()]
        msg = next((x for x in lines if 'Error:' in x and 'FormulaError' not in x), lines[-1] if lines else '')
        out[k] = f'ERROR {type(e).__name__}: {msg}'


m = mx.new_model('P')
s = m.import_module(pm)
out['cells_from_module'] = sorted(s.cells)
out['refs_from_module'] = sorted(k for k in s.refs if not k.startswith('_'))
out['source_recorded'] = str(s._impl.source)
for c in ('f(4)', 'g()', 'h(1)', 'helper(1)', 'lam'):
    tryit(f'call {c} before setting refs', lambda c=c: float(eval('s.' + c)) if c != 'lam' else str(getattr(s, 'lam', None)))
s.np, s.X, s.sqrt = np, 3, __import__('math').sqrt
tryit('f(4) after setting np, X as refs', lambda: float(s.f(4)))
tryit('g() after setting sqrt', lambda: float(s.g()))
tryit('second import of the same module, default name', lambda: m.import_module(pm).name)
tryit('second import with name=', lambda: m.import_module(pm, name='pm2').name)
tryit('import with bases= and formula=', lambda: m.import_module(pm, name='pm3', bases=[s]).name)

# copy
s.new_cells('k', formula=lambda: X * 10)
D = m.new_space('D', bases=[s], formula=lambda path: None)
c = s.copy(m, 'pmcopy')
out['copy_cells'] = sorted(c.cells)
out['copy_refs'] = sorted(k for k in c.refs if not k.startswith('_'))
c.X = 100
tryit('copy independent of source (copy.f(4), src.f(4))', lambda: [float(c.f(4)), float(s.f(4))])
s.k.formula = lambda: X * 1000
tryit('formula changed in source after copy (copy.k(), src.k())', lambda: [c.k(), s.k()])
x = D[2].f(4)
cd = D.copy(m, 'Dcopy')
out['copy_of_derived_bases'] = [b.name for b in cd.bases]
out['copy_of_derived_formula'] = str(cd.formula)
out['copy_of_derived_cells'] = sorted(cd.cells)
out['copy_of_derived_itemspaces'] = [len(cd.itemspaces), len(D.itemspaces)]
tryit('copy of derived: item f(4)', lambda: float(cd[1].f(4)))
s.X = 7
tryit('base ref changed: derived D[1].f(4), copy-of-derived Dcopy[1].f(4)',
      lambda: [float(D[1].f(4)), float(cd[1].f(4))])
tryit('copy to another model', lambda: s.copy(mx.new_model('Q'), 'pm').name)
tryit('copy of derived to another model', lambda: D.copy(mx.new_model('Q2'), 'D').name)

# write_model / read_model / export of a model with module References
d = tempfile.mkdtemp()
tryit('write_model', lambda: (mx.write_model(m, os.path.join(d, 'P')), 'ok')[1])
tryit('read_model then f(4)', lambda: float(mx.read_model(os.path.join(d, 'P'), name='P2').pm.f(4)))
tryit('written np Reference', lambda: open(os.path.join(d, 'P', 'pm', '__init__.py')).read().split('_allow_none')[0][-400:])
tryit('export_model', lambda: (mx.export_model(m, os.path.join(d, 'P_nomx')), 'ok')[1])
sys.path.insert(0, d)
tryit('exported f(4)', lambda: float(__import__('P_nomx').mx_model.pm.f(4)))
tryit('exported np reference line', lambda: [x.strip() for x in open(os.path.join(d, 'P_nomx', '_mx_classes.py'))
                                              if 'self.np' in x][:2])
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print(json.dumps(out, indent=1))
