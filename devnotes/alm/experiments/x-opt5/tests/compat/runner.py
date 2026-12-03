"""Run compat models with REAL PuLP in this interpreter (used from another venv):
    python runner.py <pulp solver: HiGHS|CBC|default> <model> ...   -> JSON on stdout"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE)]
import pulp                                       # noqa: E402  (the real one)
from compat import models                         # noqa: E402

if __name__ == '__main__':
    which, names = sys.argv[1], sys.argv[2:]
    solver = {'HiGHS': lambda: pulp.HiGHS(msg=False), 'CBC': lambda: pulp.PULP_CBC_CMD(msg=0),
              'default': lambda: None}[which]()
    out = {}
    for n in names:
        try:
            out[n] = models.run(pulp, n, solver)
        except Exception as e:                    # noqa: BLE001
            out[n] = dict(error=f'{type(e).__name__}: {e}')
    out['_version'] = pulp.__version__
    print(json.dumps(out))
