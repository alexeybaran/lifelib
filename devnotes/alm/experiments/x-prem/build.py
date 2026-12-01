"""Export TermPricing (Data locked), and compile it with mx2cy for the running interpreter.

    python build.py OUT_DIR [--export-only]

OUT_DIR gets the CSVs, TermPricing_nomx (the export), sample.py, spec.py, compile.log and,
unless --export-only, TermPricing_nomx_cy (the compiled package).  premsolve must be on
PYTHONPATH when the package is imported (the model holds it as a Module Reference).
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402

NAME = 'TermPricing'
ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""

SAMPLE = '''
import sys
sys.setrecursionlimit(20_000)
from TermPricing_nomx import mx_model as base_model
from model_refs import set_refs

N = len(base_model.Data.model_point_table())
for variant, target in [(1, 0), (0, 0), (1, 1), (1, 2)]:
    m = type(base_model)()
    set_refs(m, variant=variant, target_kind=target)
    pts = (0, 1, 2)
    for sp in (m.PricingS, m.PricingV, m.Calib, m.CalibK, m.CalibC):
        sp.points = pts
    for i in pts:
        c = m.Calib[i]
        c.solve(); c.premium(); c.solve_lambda(); c.solve_object(); c.solve_item(); c.solve_affine()
        m.CalibK[i].solve(); m.CalibK[i].premium(); m.CalibK[i].solve_affine()
        m.CalibC[i].solve(); m.CalibC[i].premium(); m.CalibC[i].solve_affine()
        for sp in (m.PricingS[i, 2.0], m.Calib[i].Trial[3.0]):
            sp.margin(); sp.npv_at(0.1); sp.irr(); sp.irr_result(); sp.sign_changes()
            sp.residual(); sp.pv_net_cf(); sp.pv_premiums()
        m.CalibC[i].margin(2.0); m.CalibC[i].irr(2.0); m.CalibC[i].sign_changes(2.0)
        m.CalibC[i].npv_at(0.1, 2.0)
        m.PricingR.prem_ref = 2.0
        r = m.PricingR[i]
        r.residual(); r.margin(); r.irr(); r.sign_changes()
        del m.PricingR[i]
    m.Calib.collect(); m.CalibK.collect(); m.CalibC.collect()
    m.PricingS.collect(1.0); m.Book.scale(); m.Book.scale_affine()
    m.PricingV.collect(tuple([2.0] * N))
    m.PricingV.rate_key = m.PricingV.BY_CELL
    m.PricingV.collect(tuple([2.0] * 18))
    for i in pts:
        m.PricingV[i, tuple([2.0] * 18)].rate_index()
    del m
'''


def spec():
    sizes = {'t': 1046, ('t', 'timing'): (1046, 2), 'y': 79, 'd': 69}
    return {'cells_param_size': sizes}


def build(out, export_only=False):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for f in M.INPUTS.glob('*.csv'):
        shutil.copyfile(f, out / f.name)
    for name in (f'{NAME}_nomx', f'{NAME}_nomx_cy'):
        if (out / name).exists():
            shutil.rmtree(out / name)
    m = M.build_model(NAME)
    try:
        m.export(out / f'{NAME}_nomx', locked_spaces=['Data'])
    finally:
        m.close()
    (out / 'sample.py').write_text(SAMPLE)
    (out / 'spec.py').write_text(repr(spec()) + '\n')
    shutil.copyfile(HERE / 'model_refs.py', out / 'model_refs.py')
    if export_only:
        return 0.0
    t0 = time.perf_counter()
    env = dict(os.environ, PYTHONPATH=str(HERE))
    with open(out / 'compile.log', 'w') as log:
        done = subprocess.run([sys.executable, '-c', ENTRY, f'{NAME}_nomx', '--sample',
                               'sample.py', '--spec', 'spec.py', '--log-level', 'INFO'],
                              cwd=out, stdout=log, stderr=subprocess.STDOUT, env=env)
    dt = time.perf_counter() - t0
    print('mx2cy exit', done.returncode, 'in', round(dt, 1), 's', flush=True)
    if done.returncode:
        raise SystemExit(f'compile failed, see {out}/compile.log')
    return dt


if __name__ == '__main__':
    build(sys.argv[1], '--export-only' in sys.argv)
