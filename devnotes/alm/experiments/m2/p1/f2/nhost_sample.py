"""modelx-cython sample for the NHost model (F2): 36 months of run 0 in replay mode with the
cohort loop in NHost's Cell ``kern``.  Leaves sys.path as it found it (modelx-cython checks)."""
import sys
_saved = list(sys.path)
sys.path.insert(0, '/home/user/alm_build/m2-a3/devnotes/alm/m2')
sys.path.insert(0, '/home/user/alm_build/m2-a3/devnotes/alm/experiments/m2/p1/x01')
import env
env.setup()
import step as st
import nhost
import reinvest, decide, compare  # noqa (imported lazily by the harness)
from identity import setup_run
nk = nhost.load()
sys.path[:] = _saved
from NHost_nomx import mx_model as m
path, spec, S, P, strat = setup_run(env.CAPTURE, 0, 'replay')
H = nhost.CompiledHost(nk, P.C, P.NS, m.S)
nhost.install(P, H)
mis = [path.month_inputs(t, spec) for t in range(36)]
c0, _ = st.opening_carry(path, spec, P)
st.run_loop(c0, mis, P, strat)
