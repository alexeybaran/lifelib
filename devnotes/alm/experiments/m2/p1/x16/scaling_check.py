"""X16: HiGHS's QP solver on P5 as stated, without the protocol's objective scaling and
verification, at objective factors 1, 100, 1e4, 1e6; Clarabel (scaled) as the reference.
Writes results/x16_scaling_check.json."""
import dataclasses as dc
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..')))
from m2opt import data, problems                      # noqa: E402
from m2opt.protocol import BACKENDS                   # noqa: E402
from m2opt import backends                            # noqa: E402,F401

U = data.universe()
sf = problems.p5_tracking(U)[0].to_standard_form()
ref = BACKENDS['clarabel']().solve(sf)
out = dict(reference=dict(backend='clarabel (scaled, verified)', status=ref.status, obj=ref.obj))
for s in (1.0, 1e2, 1e4, 1e6):
    be = BACKENDS['highs']()
    be.scale_qp_objective = False
    sf2 = dc.replace(sf, c=sf.c * s, Q=sf.Q * s)
    r = be.solve(sf2, verify=False)
    obj = r.obj / s if r.obj is not None else None
    out[f'factor_{s:g}'] = dict(status_reported=r.status, model_status=r.diagnosis.get('model_status'),
                                obj=obj, rel_err=(abs(obj - ref.obj) / abs(ref.obj) if obj is not None else None),
                                seconds=r.seconds)
    print(s, out[f'factor_{s:g}'], flush=True)
with open(os.path.join(os.path.dirname(__file__), 'results', 'x16_scaling_check.json'), 'w') as fh:
    json.dump(out, fh, indent=1)
