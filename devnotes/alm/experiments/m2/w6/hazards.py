"""Behaviour under export, copy and pickle, and the N2 guards, for forms K, C, K+ at 100
instruments.  Each case runs in its own process, so that a crash shows as a signal (the case's
record says ``crash`` with the exit status) rather than ending the test run.

Cases (FORM in K, C, KP; KIND cy or ex where stated):
  not_attached  compiled / exported model imported, References not attached (PathTab None):
                make an item and call every Cell of the item and of the base Space at small
                arguments; record which return and which raise (and what).
  shared_book   K, K+: a second item given the first item's kernel book (``s2.bk = s1.bk``).
  pickle_copy   K, K+: pickle.dumps / copy.copy of the item's kernel book and of the PathTab.
  out_of_order  fresh compiled item: the detail Cells of month 300 first (value_i(i, 300),
                units(i, 300) for every held i), then value(599); compared with the reference.
  write_live    live model with the path attached: modelx.write_model (export to files) and
                zip; then the K+ / C item's Cell values after the write.
usage: python hazards.py           -> results/hazards.json
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable

PRE = r'''
import sys, json, inspect, pickle, copy
sys.path.insert(0, %(here)r)
sys.setrecursionlimit(100000)
import nenv, numpy as np, check, w6alm, importlib
N = 100
FORM = %(form)r
R = pickle.load(open(f'/root/alm_build/m2/w6/refb_{N}.pkl', 'rb'))
RV = np.array([R['months'][t]['value'] for t in range(600)])
ARGS = dict(t=5, k=0, n=0, g=0, j=0, i=0, it=0, q=0)
def cell_args():
    mod = importlib.import_module(w6alm.FORMS[FORM])
    return {nm: [ARGS[p] for p in inspect.signature(f).parameters]
            for nm, f in vars(mod).items() if inspect.isfunction(f) and f.__module__ == mod.__name__}
def err(f):
    try:
        r = f()
        return 'ok'
    except Exception as e:
        return [type(e).__name__, str(e)[:160]]
'''

NOT_ATTACHED = r'''
import os
from pathlib import Path
b = Path('/root/alm_build/m2/w6') / FORM
name = 'W6' + FORM + '_nomx'
if %(kind)r == 'cy':
    sys.path.insert(0, str(b / 'cy')); m = __import__(name + '_cy').mx_model
else:
    sys.path.insert(0, str(b)); m = __import__(name).mx_model
res = {}
res['item'] = err(lambda: m.Run[1.0])
for where in ('base', 'item'):
    sp = m.Run if where == 'base' else (m.Run[1.0] if res['item'] == 'ok' else None)
    if sp is None:
        continue
    cells = {}
    for nm, a in sorted(cell_args().items()):
        if hasattr(sp, nm):
            cells[nm] = err(lambda: getattr(sp, nm)(*a))
    res[where] = cells
print(json.dumps(res))
'''

SHARED = r'''
m, refs, tb = check.load(FORM, %(kind)r, N)
w6alm.fill(tb, 1)
s1 = m.Run[1.0]
v1 = s1.value(599)
s2 = m.Run[2.0]
res = {}
res['set_bk'] = err(lambda: setattr(s2, 'bk', s1.bk))
res['second_run'] = err(lambda: s2.value(599))
s3 = m.Run[1.0]
res['first_item_unharmed'] = bool(s3.value(599) == v1)
print(json.dumps(res))
'''

PICKLE = r'''
m, refs, tb = check.load(FORM, 'cy', N)
w6alm.fill(tb, 1)
s = m.Run[0.0]
s.value(10)
res = {}
if FORM in ('K', 'KP'):
    res['pickle_book'] = err(lambda: pickle.dumps(s.bk))
    res['copy_book'] = err(lambda: copy.copy(s.bk))
res['pickle_table'] = err(lambda: pickle.dumps(tb))
res['copy_table'] = err(lambda: copy.copy(tb))
print(json.dumps(res))
'''

OOO = r'''
m, refs, tb = check.load(FORM, 'cy', N)
w6alm.fill(tb, 1)
s = m.Run[0.0]
held = R['months'][300]['held']
vi = [s.value_i(i, 300) for i in held]
u = [s.units(i, 300) for i in held]
v599 = s.value(599)
seq = m.Run[refs['ratio'] * refs['liab0']]      # same amount, a new item, months in order first
seq.value(599)
res = dict(units_300_equal_reference=bool(np.array_equal(u, R['months'][300]['units'])),
           value_i_300_equal_in_order_item=bool(vi == [seq.value_i(i, 300) for i in held]),
           value_599_equal_reference=bool(v599 == RV[599]),
           all_months_equal=bool(np.array_equal([s.value(t) for t in range(600)], RV)))
print(json.dumps(res))
'''

WRITE = r'''
import modelx as mx, tempfile, os
m, refs, tb = check.load(FORM, 'live', N)
w6alm.fill(tb, 1)
s = m.Run[0.0]
w6alm.run_months(s)
d = tempfile.mkdtemp()
res = {}
res['write_model'] = err(lambda: mx.write_model(m, os.path.join(d, 'w')))
res['zip_model'] = err(lambda: mx.zip_model(m, os.path.join(d, 'w.zip')))
res['values_after'] = bool(np.array_equal([s.value(t) for t in range(600)], RV))
if res['write_model'] == 'ok':
    m2 = None
    try:
        m2 = mx.read_model(os.path.join(d, 'w'), name='W6read')
        res['read_model'] = 'ok'
        res['read_tb_is'] = type(m2.Run.tb).__name__
        res['read_item'] = err(lambda: m2.Run[0.0].value(0))
    except Exception as e:
        res['read_model'] = [type(e).__name__, str(e)[:160]]
print(json.dumps(res))
'''


def run_case(form, body, **kw):
    src = PRE % dict(here=str(HERE), form=form) + body % kw
    p = subprocess.run([PY, '-c', src], capture_output=True, text=True, timeout=1800, cwd=str(HERE))
    if p.returncode != 0:
        return dict(crash=p.returncode, stderr=p.stderr[-1200:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def summarise_cells(d):
    if not isinstance(d, dict):
        return d
    errs = {}
    for k, v in d.items():
        if v != 'ok':
            errs.setdefault(v[0], []).append(k)
    return dict(ok=sorted(k for k, v in d.items() if v == 'ok'), errors=errs,
                messages=sorted({v[1][:100] for v in d.values() if v != 'ok'}))


def main():
    out = {}
    for form in ('K', 'C', 'KP'):
        r = {}
        for kind in ('cy', 'ex'):
            x = run_case(form, NOT_ATTACHED, kind=kind)
            r[f'not_attached_{kind}'] = {k: summarise_cells(v) for k, v in x.items()}
        if form in ('K', 'KP'):
            r['shared_book_cy'] = run_case(form, SHARED, kind='cy')
            r['shared_book_ex'] = run_case(form, SHARED, kind='ex')
        r['pickle_copy'] = run_case(form, PICKLE)
        r['out_of_order'] = run_case(form, OOO)
        r['write_live'] = run_case(form, WRITE)
        out[form] = r
        print(form, json.dumps(r)[:1500], flush=True)
    (HERE / 'results' / 'hazards.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
