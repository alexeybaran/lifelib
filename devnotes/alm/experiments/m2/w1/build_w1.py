"""Export the W1 model (nform_w1) and compile it with modelx-cython.

usage: python build_w1.py OUTDIR
OUTDIR/NW1_nomx (exported; WTab Reference None: set by nalm_w1.attach after import),
OUTDIR/cy (sample, spec, the compiled package NW1_nomx_cy).  The sample runs one item on each
of four tapes that together take every branch of the Cells (Scaled and Position openings,
operating base current and at the last decision, buffer use cash and margin, decisions,
funding sales pro rata and by priority, reinvestment, haircuts, encumbrance, merges) on their
paths, and reads every aggregate and detail Cell once.
Compiler: modelx-cython from N1_MXCY (default the alm/m2-n1 worktree), as installed.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import wenv  # noqa: F401
import nalm_w1 as nw

HERE = Path(__file__).resolve().parent
SAMPLE_TAPES = ('0_rule_100', 'runberm_replay_5000', 'rungm_replay_5000', 'runenc_replay_5000',
                'run4_replay_5000')


def sample_text():
    return f'''import sys
_p0 = sys.path[0]
sys.setrecursionlimit(100000)
sys.path[:0] = [{str(HERE)!r}]
import wenv, nalm_w1 as nw
from NW1_nomx import mx_model as m
for i, name in enumerate({SAMPLE_TAPES!r}):
    rec = nw.load_tape(name)
    path = nw.open_path(rec['meta']['run'], rec['meta']['n'])
    refs, tb = nw.path_tab(path, rec)
    nw.attach(m, refs, tb)
    s = m.Run[float(i)]
    for t in range(600):
        s.value(t)
    for t in (11, 137, 599):
        [s.class_value(g, t) for g in range(9)]
        [s.ccy_value(k, t) for k in range(2)]
        s.enc_value(t); s.sold(t); s.rows(t); s.held(t); s.kind(t); s.fund_cost(t)
        s.need_reported(t)
        [s.rec_lost(k, t) for k in range(2)]
        [s.sale_haircut(k, t) for k in range(2)]
        for j in range(s.cohorts(t)):
            s.coh_id(j, t)
            n = s.coh_n(j, t)
            [s.units(j, r, t) for r in (0, n - 1)]
            [s.value_i(j, r, t) for r in (0, n - 1)]
    s.value_open()
sys.path.remove(_p0)
sys.path.insert(0, _p0)
'''


def main(out):
    out = Path(out).resolve()
    name = 'NW1'
    rec = nw.load_tape('0_rule_100')
    path = nw.open_path(rec['meta']['run'], rec['meta']['n'])
    refs, tb = nw.path_tab(path, rec)
    m = nw.build(refs, tb, name=name, export=True)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    m.export(out / f'{name}_nomx')
    cy = out / 'cy'
    cy.mkdir()
    shutil.copytree(out / f'{name}_nomx', cy / f'{name}_nomx')
    (cy / 'sample.py').write_text(sample_text())
    (cy / 'spec.py').write_text(repr(nw.spec(refs)))
    env_ = dict(os.environ)
    env_['PYTHONPATH'] = ':'.join([os.environ.get('N1_MXCY', '/home/user/alm_build/m2-n1-mxcy'),
                                   '/home/user/alm_build/m2-modelx',
                                   os.environ['ALM_NATIVE'], '/root/alm_build/core1/pkg',
                                   str(HERE)])
    with open(out / 'build.log', 'w') as log:
        r = subprocess.run([sys.executable, '-m', 'modelx_cython', f'{name}_nomx', '--jobs', '2'],
                           cwd=cy, env=env_, stdout=log, stderr=subprocess.STDOUT)
    print('modelx_cython exit', r.returncode, 'log', out / 'build.log')


if __name__ == '__main__':
    main(sys.argv[1])
