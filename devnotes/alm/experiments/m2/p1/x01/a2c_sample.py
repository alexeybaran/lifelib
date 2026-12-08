"""modelx-cython sample for A2c / A2w (x01/a2c_run.py): binds run 0 and runs 14 months
(a decision at 11 included).  Run by `python -m modelx_cython <pkg>` in DIR/cy; NAME from the
environment variable A2C_NAME (A2c_nomx or A2w_nomx)."""
import os
import sys
_saved = list(sys.path)
sys.path.insert(0, '/home/user/alm_build/m2-a2/devnotes/alm/experiments/m2/p1/x01')
sys.path.insert(0, '/home/user/alm_build/m2-a2/devnotes/alm/m2')
import env
env.setup()
import step as st
import a2c
import reinvest  # noqa: F401  (imported lazily by setup_run)
import decide  # noqa: F401
from identity import setup_run
import importlib
sys.path[:] = _saved
path, spec, S, P, strat = setup_run(env.CAPTURE, 0, 'replay')
P.emit = st.emit_none
c0, _ = st.opening_carry(path, spec, P)
m = importlib.import_module(os.environ['A2C_NAME']).mx_model
a2c.bind(m.Run, c0, None, path, spec, P, strat)
for t in range(14):
    m.Run.state(t)
