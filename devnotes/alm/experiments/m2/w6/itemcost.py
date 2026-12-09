"""Item creation alone (m.Run[b], no Cell evaluated) on the compiled builds at 100: median of
11 new items per form, after one warm-up item; and the same on the 541 build of C.
-> results/itemcost.json"""
import json
import os
import statistics as stt
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if len(sys.argv) > 1:
    import nenv  # noqa: F401
    import check
    import w6alm
    form = sys.argv[1]
    m, refs, tb = check.load(form, 'cy', 100)
    w6alm.fill(tb, 1)
    m.Run[1.0]
    xs = []
    for i in range(11):
        a = time.perf_counter()
        m.Run[2.0 + i]
        xs.append(time.perf_counter() - a)
    print(json.dumps(dict(median=stt.median(xs), min=min(xs), max=max(xs))))
    sys.exit()
out = {}
for form, build in (('K', None), ('KP', None), ('C', None), ('C', '/root/alm_build/m2/w6/C541')):
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1')
    if build:
        env['W6_BUILD'] = build
    p = subprocess.run(['taskset', '-c', '3', sys.executable, __file__, form], env=env,
                       capture_output=True, text=True, cwd=HERE)
    out[form + ('_numax541' if build else '_numax5441')] = json.loads(p.stdout.strip().splitlines()[-1])
(HERE / 'results' / 'itemcost.json').write_text(json.dumps(out, indent=1))
print(out)
