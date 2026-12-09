"""Formulas and Cell values per form: live model at 100, one run (Run[0.0], months in order);
the number of Cells with a formula and the values each holds after the run (each value one
formula evaluation, with its precedents recorded by modelx).
-> results/cells_live_100.json"""
import json
import sys
from pathlib import Path

import nenv  # noqa: F401
import check
import w6alm

HERE = Path(__file__).resolve().parent
sys.setrecursionlimit(100000)
out = {}
for form in ('K', 'KP', 'C'):
    m, refs, tb = check.load(form, 'live', 100)
    w6alm.fill(tb, 1)
    s = m.Run[0.0]
    w6alm.run_months(s)
    counts = {nm: len(c) for nm, c in s.cells.items()}
    out[form] = dict(cells=len(counts), values=sum(counts.values()), per_month=sum(counts.values()) / 600,
                     top=dict(sorted(counts.items(), key=lambda x: -x[1])[:12]))
    print(form, out[form]['cells'], out[form]['values'], flush=True)
(HERE / 'results' / 'cells_live_100.json').write_text(json.dumps(out, indent=1))
