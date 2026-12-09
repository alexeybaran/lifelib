"""Where path set-up goes (N1's ref.setup + nalm.path_arrays), part by part, one process.

usage: python prof_setup.py N   -> prints a dict of seconds
"""
import sys, time, json
import nenv  # noqa: F401
import ref
import nalm
import numpy as np

_pc = time.perf_counter
n = int(sys.argv[1])
T0 = _pc()
import pathdata, universe, booksample
from simple_run import st
t = {}
a = _pc(); path = pathdata.PathData(nenv.env.CAPTURE, 0); t['PathData'] = _pc() - a
a = _pc(); info = booksample.apply(path, n) if n < 5000 else None; t['booksample'] = _pc() - a
spec = path.cap.run_spec['spec']
a = _pc(); S = st.strategy_object(path, spec); t['strategy_object'] = _pc() - a
a = _pc(); ctxs = [path.ctx(m) for m in range(-1, 600)]; t['contexts'] = _pc() - a
a = _pc(); mis = [path.month_inputs(m, spec) for m in path.cap.months]; t['month_inputs'] = _pc() - a
a = _pc()
for dm in path.cap.manifest['decisions']:
    path.pool(dm)
t['pools'] = _pc() - a
a = _pc(); universe.share_decisions(path); t['share_decisions'] = _pc() - a
a = _pc(); path.opening_book(); t['opening_attach'] = _pc() - a
a = _pc(); path.opening_R(); t['opening_R'] = _pc() - a
import cProfile, pstats
pr = cProfile.Profile()
a = _pc(); pr.enable(); refs, tb = nalm.path_arrays(path, spec, S); pr.disable(); t['path_arrays'] = _pc() - a
t['total'] = _pc() - T0
print(json.dumps({k: round(v, 4) for k, v in t.items()}))
pstats.Stats(pr).sort_stats('cumulative').print_stats(25)
