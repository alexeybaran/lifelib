"""Time of the model's checks on a plan (ninth check M2) inside a W1 run: the checks timed
where they run (``take_plan`` at each decision, ``check_applied`` every month), against the
run's total.  usage: python bench/w1_check_time.py MODEL_DIR PACKAGE RUN [RUN ...]"""
import json
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent)]
import almcore_path  # noqa: E402
almcore_path.setup()
from almcore import portfoliolib as pf  # noqa: E402
from model import export  # noqa: E402

T = {'take_plan': 0.0, 'check_applied': 0.0}
N = {'take_plan': 0, 'check_applied': 0}


def timed(name, f):
    def g(*a, **k):
        t0 = time.perf_counter()
        try:
            return f(*a, **k)
        finally:
            T[name] += time.perf_counter() - t0
            N[name] += 1
    return g


pf.take_plan = timed('take_plan', pf.take_plan)
pf.check_applied = timed('check_applied', pf.check_applied)
m = export.load(sys.argv[1], sys.argv[2])
for r in map(int, sys.argv[3:]):
    for k in T:
        T[k], N[k] = 0.0, 0
    R = m.Path[0].Run[r]
    t0 = time.perf_counter()
    for t in range(R.v0(), R.last() + 1):
        R.cash(t)
    tot = time.perf_counter() - t0
    print(json.dumps(dict(run=r, run_s=tot, checks_s=sum(T.values()), calls=dict(N),
                          by_check={k: round(v, 4) for k, v in T.items()},
                          share=sum(T.values()) / tot)), flush=True)
