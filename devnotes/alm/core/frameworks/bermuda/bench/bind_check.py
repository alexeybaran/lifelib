"""The large case bound to the small compiled model equals the exported large case: W1 trials
(path, b, configuration) run on the exported W1 package and on the package compiled from the
small model with W1's inputs bound (``compile.bind``), compared field by field (all but the
seconds) -- feasibility, first failing month, peak borrowing, end value, residual and the
digest of every month's cash.
usage: python bench/bind_check.py EXP_DIR EXP_PKG CMP_DIR CMP_PKG OUT.json"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent.parent
sys.path.insert(0, str(CORE))
import almcore_path  # noqa: E402
almcore_path.setup()

from frameworks.bermuda import compile as FC  # noqa: E402
from frameworks.bermuda.bench_util import peak_rss_mb  # noqa: E402

# (path, b / b0, configuration key: 0 exact, 1 rule, 2 fast): feasible and infeasible trials
CASES = [(2000, 1.0, 0), (2000, 0.9, 0), (2004, 1.05, 1), (2004, 1.05, 2), (2002, 0.93, 1)]


def main(ed, ep, cd, cp, out):
    from model import export
    res = {}
    t0 = time.perf_counter()
    src = export.load(ed, ep)
    tgt = export.load(cd, cp)
    n = FC.bind(tgt, src)
    bind_s = time.perf_counter() - t0
    rows = []
    for name, m in (('exported', src), ('compiled_bound', tgt)):
        for s, f, k in CASES:
            P = m.Path[s]
            b = P.sba_b0() * f
            t = time.perf_counter()
            summ = P.sba_trial(b, k)
            rows.append(dict(model=name, path=s, f=f, key=k, b=b, summary=list(summ[:-1]),
                             seconds=time.perf_counter() - t))
            print(json.dumps(rows[-1]), flush=True)
    by = {}
    for r in rows:
        by.setdefault((r['path'], r['f'], r['key']), {})[r['model']] = r
    cmp = [dict(path=k[0], f=k[1], key=k[2],
                equal=v['exported']['summary'] == v['compiled_bound']['summary'],
                digest=v['exported']['summary'][9], s_exported=v['exported']['seconds'],
                s_compiled=v['compiled_bound']['seconds']) for k, v in by.items()]
    res = dict(references_bound=n, load_and_bind_s=bind_s, all_equal=all(c['equal'] for c in cmp),
               cases=cmp, horizon_bound=int(tgt.Path.horizon), configs=len(tgt.Path.sba_configs),
               peak_rss_mb=peak_rss_mb(), rows=rows)
    json.dump(res, open(out, 'w'), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != 'rows'}))


if __name__ == '__main__':
    main(*sys.argv[1:6])
