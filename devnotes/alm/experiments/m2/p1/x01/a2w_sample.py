"""modelx-cython sample for A2w with a decision Cell (x01/a2w_run.py): binds run 2 in strategy
mode and runs 14 months (the decision at 11 solved in ``decision``, then state).  Run by
`python -m modelx_cython <pkg>` in DIR/cy; NAME from the environment variable A2W_NAME."""
import os
import sys
_saved = list(sys.path)
sys.path.insert(0, '/home/user/alm_build/m2-a2/devnotes/alm/experiments/m2/p1/x01')
sys.path.insert(0, '/home/user/alm_build/m2-a2/devnotes/alm/m2')
import env
env.setup()
import step as st
import a2w
import reinvest  # noqa: F401
import decide  # noqa: F401
from identity import setup_run
import importlib
sys.path[:] = _saved
path, spec, S, P, strat = setup_run(env.CAPTURE, 2, 'strategy')
P.emit = st.emit_none
c0, _ = st.opening_carry(path, spec, P)
m = importlib.import_module(os.environ['A2W_NAME']).mx_model
a2w.bind(m.Run, c0, None, path, spec, P, strat)
for t in range(14):
    m.Run.state(t)
m.Run.state(5)      # a re-read
