"""Export the W0 base model (``m2/w0alm``) and compile it with modelx-cython.

usage: python build_w0.py OUTDIR [--cc clangO0|O3]
OUTDIR/W0_nomx (exported; the path registry ``Path.inputs`` None: set by ``w0alm.attach`` after
import), OUTDIR/cy (sample, spec, the compiled package W0_nomx_cy), OUTDIR/build.json (seconds,
return code, the liability package's files unchanged).

The sample makes seven path items and a run on each that together take every branch of the
Cells: the simple policy deciding natively (decisions, pro-rata funding; the linked SEC
liabilities and the captured ones), W1's tapes (Scaled and Position openings, operating base
current and at the last decision, buffer use cash and margin, Milestone I's funding sale pro
rata and by priority, reinvestment, haircuts, encumbrance, merges), an amount b > 0; it reads
every aggregate and detail Cell once.
Compiler: modelx-cython from W0_MXCY (default the alm/m2-n1 worktree, read-only).
--cc clangO0: the fast prototyping build (clang -O0); O3 (default): the optimised build.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import w0env
import w0alm
import w0path

HERE = w0env.HERE
SAMPLE_INPUTS = (
    "dict(mode='simple', n=100, liab='sec14')",
    "dict(mode='tape', tape='0_rule_100', liab='cap')",
    "dict(mode='tape', tape='runberm_replay_5000', liab='cap')",
    "dict(mode='tape', tape='rungm_replay_5000', liab='cap')",
    "dict(mode='tape', tape='runenc_replay_5000', liab='cap')",
    "dict(mode='tape', tape='run4_replay_5000', liab='cap')",
    "dict(mode='simple', n=100, liab='cap')",
)


def sample_text():
    inputs = '{' + ', '.join(f'{i}: {e}' for i, e in enumerate(SAMPLE_INPUTS)) + '}'
    return f'''import sys
_p0 = sys.path[0]
sys.setrecursionlimit(100000)
sys.path[:0] = [{str(HERE)!r}]
import w0env, w0alm
from W0_nomx import mx_model as m
inputs = {inputs}
w0alm.attach(m, inputs)
for p in range({len(SAMPLE_INPUTS)}):
    P = m.Path[p]
    P.liab_pv()
    P.target0()
    [P.liab_cf(t) for t in range(600)]
    bs = (0.0, float(P.target0()) * 1.01) if p in (0, 6) else (0.0,)
    for b in bs:
        s = m.Run[p, b]
        for t in range(600):
            s.value(t)
        s.target(); s.liab_pv(); s.value_open()
        for t in (11, 12, 137, 599):
            [s.class_value(g, t) for g in range(9)]
            [s.ccy_value(k, t) for k in range(2)]
            [s.buy_x(g, t) for g in range(9)]
            s.enc_value(t); s.sold(t); s.rows(t); s.held(t); s.kind(t); s.fund_cost(t)
            s.fund_s(t); s.need_reported(t); s.liab(t)
            [s.rec_lost(k, t) for k in range(2)]
            [s.sale_haircut(k, t) for k in range(2)]
            [s.conv(k, t) for k in range(2)]
            for j in range(s.cohorts(t)):
                s.coh_id(j, t)
                n = s.coh_n(j, t)
                [s.units(j, r, t) for r in (0, n - 1)]
                [s.value_i(j, r, t) for r in (0, n - 1)]
sys.path.remove(_p0)
sys.path.insert(0, _p0)
'''


def digest(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}


def main(out, cc):
    out = Path(out).resolve()
    name = 'W0'
    liab = w0path.LIAB_BUILD
    before = digest(liab)
    t0 = time.perf_counter()
    m = w0alm.build(None, name=name, export=True)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    m.export(out / f'{name}_nomx')
    m.close()
    cy = out / 'cy'
    cy.mkdir()
    shutil.copytree(out / f'{name}_nomx', cy / f'{name}_nomx')
    (cy / 'sample.py').write_text(sample_text())
    (cy / 'spec.py').write_text(repr(w0alm.spec()))
    t1 = time.perf_counter()
    env_ = dict(os.environ)
    env_['PYTHONPATH'] = ':'.join([w0env.MXCY, w0env.MODELX, os.environ['ALM_NATIVE'],
                                   '/root/alm_build/core1/pkg', str(HERE)])
    env_['OPENBLAS_NUM_THREADS'] = '1'
    env_.pop('CFLAGS', None)
    env_.pop('CC', None)
    if cc == 'clangO0':
        import sysconfig
        env_['CFLAGS'] = sysconfig.get_config_var('CFLAGS') + ' -O0'
        env_['CC'] = 'clang -pthread'
    with open(out / 'build.log', 'w') as log:
        r = subprocess.run([sys.executable, '-m', 'modelx_cython', f'{name}_nomx', '--jobs', '2'],
                           cwd=cy, env=env_, stdout=log, stderr=subprocess.STDOUT)
    t2 = time.perf_counter()
    rec = dict(returncode=r.returncode, cc=cc, native=os.environ['ALM_NATIVE'],
               compiler=w0env.MXCY, seconds=dict(export=t1 - t0, compile=t2 - t1),
               liability=str(liab), liability_unchanged=before == digest(liab),
               c_lines={p.name: sum(1 for _ in open(p, 'rb'))
                        for p in (cy / f'{name}_nomx_cy').glob('*.c')})
    (out / 'build.json').write_text(json.dumps(rec, indent=1))
    print(json.dumps(rec))


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], a[a.index('--cc') + 1] if '--cc' in a else 'O3')
