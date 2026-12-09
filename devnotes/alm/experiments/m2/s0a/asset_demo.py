"""S0a step 5: an asset package compiled on its own, reading a liability package compiled once.

usage: asset_demo.py build LIAB_BUILD INPUT_DIR ASSET_BUILD [--edit]
       asset_demo.py run LIAB_BUILD INPUT_DIR ASSET_BUILD

``build`` makes a trivial asset model with ordinary modelx (one Space ``Assets``), whose
Reference ``liab`` is the compiled liability package (the module ``model_cy`` of LIAB_BUILD, a
modelx Reference to a module, exported by name), exports it as the package ``asset`` in
ASSET_BUILD and compiles it with modelx-cython (``asset_cy``) on the route of
``dv01_sec/compiled.py`` (an exported package, a spec, a sample, the compiler entry), timed.
LIAB_BUILD is not written to: its files' sha256 are recorded before and after.
``--edit`` builds the edited asset model: one formula changed (``asset_value``'s growth).

``run`` imports both compiled packages in one process, points the liability at INPUT_DIR, and
prints the asset results and the liability values they read, with the time of one run.

Assets (t in months from the valuation date):
  liab_base()      Valuation.collect(-1, 1, -1).sum of the liability package (base curve)
  liab_shocked()   Valuation.collect(-1, 1, 0).sum (the first shock of the book's file)
  liab_pv()        liab_base().pv;   liab_dv01() = liab_pv() - liab_shocked().pv
  liab_cf(t)       liab_base().cf[t] (0 past the book's end)
  asset_value(t)   1.1 * liab_pv() at t = 0, then grown monthly at `growth` and net of the
                   month's liability cash flow
"""
import hashlib
import importlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
HERE = Path(__file__).resolve().parent
TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table')
MONTHS = 480

FORMULAS = {
    'liab_base': 'def liab_base():\n    return liab.mx_model.Valuation.collect(-1, 1, -1).sum\n',
    'liab_shocked': 'def liab_shocked():\n    return liab.mx_model.Valuation.collect(-1, 1, 0).sum\n',
    'liab_pv': 'def liab_pv():\n    return liab_base().pv\n',
    'liab_dv01': 'def liab_dv01():\n    return liab_pv() - liab_shocked().pv\n',
    'liab_cf': ('def liab_cf(t):\n    cf = liab_base().cf\n'
                '    return cf[t] if t < len(cf) else 0.0\n'),
    'asset_value': ('def asset_value(t):\n    if t == 0:\n        return 1.1 * liab_pv()\n'
                    '    return asset_value(t - 1) * (1.0 + growth) + liab_cf(t - 1)\n'),
}
EDITED = {'asset_value': FORMULAS['asset_value'].replace('(1.0 + growth)',
                                                         '(1.0 + growth + 0.0001)')}

SAMPLE = f'''import sys
sys.setrecursionlimit(20_000)
import model_cy     # the liability package, found through PYTHONPATH ({{liab}})
liab = model_cy.mx_model
liab.path = __import__('pathlib').Path({{inputs!r}}) / 'model'
for t in {TABLES!r} + ('shock_key_months',):
    getattr(liab.Data, t)()
liab.ESG.param_table(); liab.ESG.curve_knots()
from asset import mx_model
a = mx_model.Assets
a.liab_dv01()
for t in range({MONTHS}):
    a.asset_value(t)
    a.liab_cf(t)
'''

ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""


def tree_digest(folder):
    out = {}
    for p in sorted(Path(folder).rglob('*')):
        if p.is_file() and p.suffix in ('.so', '.py', '.pxd', '.c', '.json'):
            out[str(p.relative_to(folder))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def load_liab(liab, inputs):
    sys.path.insert(0, str(liab))
    module = importlib.import_module('model_cy')
    model = module.mx_model
    model.path = Path(inputs) / 'model'
    for t in (*TABLES, 'shock_key_months'):
        getattr(model.Data, t)()
    model.ESG.param_table()
    model.ESG.curve_knots()
    return module


def build(liab, inputs, folder, edit):
    import modelx as mx
    folder = Path(folder).resolve()
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    before = tree_digest(liab)
    t0 = time.perf_counter()
    module = load_liab(liab, inputs)
    model = mx.new_model('Asset')
    space = model.new_space('Assets')
    space.liab = module
    space.growth = 0.003
    for name, source in {**FORMULAS, **(EDITED if edit else {})}.items():
        space.new_cells(name, formula=source)
    model.export(folder / 'asset')
    model.close()
    (folder / 'spec.py').write_text(repr({'spaces': {'Assets': {'cells_param_size': {
        't': MONTHS + 1}}}}) + '\n')
    (folder / 'sample.py').write_text(SAMPLE.format(liab=str(liab), inputs=str(inputs)))
    t1 = time.perf_counter()
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([sys.executable, '-c', ENTRY, 'asset', '--sample', 'sample.py',
                               '--spec', 'spec.py', '--log-level', 'INFO'], cwd=folder,
                              stdout=stream, stderr=subprocess.STDOUT,
                              env=dict(os.environ, PYTHONPATH=os.pathsep.join(
                                  (str(liab), os.environ.get('PYTHONPATH', '')))))
    t2 = time.perf_counter()
    after = tree_digest(liab)
    rec = {'returncode': done.returncode, 'export_seconds': t1 - t0, 'compile_seconds': t2 - t1,
           'total_seconds': t2 - t0, 'edit': edit,
           'liability_files': len(before), 'liability_unchanged': before == after,
           'c_lines': {p.name: sum(1 for _ in open(p, 'rb'))
                       for p in (folder / 'asset_cy').glob('*.c')}}
    (folder / 's0a_asset_build.json').write_text(json.dumps(rec, indent=1))
    print(json.dumps(rec))


def run(liab, inputs, folder, out):
    t0 = time.perf_counter()
    load_liab(liab, inputs)
    sys.path.insert(0, str(Path(folder).resolve()))
    asset = importlib.import_module('asset_cy')
    classes = importlib.import_module('asset_cy._mx_classes')
    assert Path(classes.__file__).suffix == '.so', classes.__file__
    a = asset.mx_model.Assets
    t1 = time.perf_counter()
    dv01 = a.liab_dv01()
    values = [a.asset_value(t) for t in range(MONTHS)]
    t2 = time.perf_counter()
    out.update({'load': t1 - t0, 'run': t2 - t1, 'liab_pv': a.liab_pv().hex(),
                'liab_dv01': dv01.hex(), 'asset_value_479': values[-1].hex(),
                'liab_cf_0': a.liab_cf(0).hex(),
                'digest': hashlib.sha256(''.join(v.hex() for v in values).encode()).hexdigest()})


if __name__ == '__main__':
    cmd, liab, inputs, folder = sys.argv[1:5]
    liab, inputs = Path(liab).resolve(), Path(inputs).resolve()
    if cmd == 'build':
        build(liab, inputs, folder, '--edit' in sys.argv)
    else:
        out = {}
        th = threading.Thread(target=run, args=(liab, inputs, folder, out))
        th.start()
        th.join()
        print(json.dumps(out))
