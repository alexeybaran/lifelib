"""W2: risk snapshot of the integrated books at one date (compiled kernels, one thread).

Books: the scaled opening book (10,000 mixed tradable units: bonds on three credit roles,
FRNs, asset swaps, hedged EUR bonds, USD and EUR swaps) at the close of month 11 on the
deterministic path; columns: the model's 16 shocks (5 USD + 5 EUR key rates, 2 parallels,
2 spread buckets, basis, FX), all analytic; and the W2 subset (base + 5 USD key rates +
spread + FX).  A fresh context (cold per-day memo) for every repeat.
usage: python bench/w2.py MODEL_DIR [--repeats 9]"""
import json
import pickle
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import almcore_path  # noqa: E402,F401

from almcore import assetlib, marketlib as mkl  # noqa: E402
from model import export, prepare_books, build  # noqa: E402


def main():
    folder = sys.argv[1]
    reps = int(sys.argv[sys.argv.index('--repeats') + 1]) if '--repeats' in sys.argv else 9
    m = export.load(folder, 'xint_model_cy')
    book = prepare_books.get_book(10000)
    S = m.Scenarios
    info, path, fix = S.set_info(), S.path(0), S.fixings(0)
    node = 12
    shocks = list(build.SHOCKS)
    w2 = [shocks[j] for j in (0, 1, 2, 3, 4, 12, 15)]
    out = {}
    for name, sh in (('value only', None), ('16 columns', shocks), ('W2: 5 KR + spread + FX', w2)):
        plan = assetlib.RiskPlan(sh, info) if sh else None
        ts = []
        for r in range(reps + 1):
            ctx = mkl.make_context(info, path, node, None, 0, fix)
            t0 = time.perf_counter()
            if plan is None:
                assetlib.values(book, ctx)
            else:
                assetlib.value_risk(book, ctx, plan)
            ts.append(time.perf_counter() - t0)
        ts = ts[1:]
        out[name] = dict(min_ms=1e3 * min(ts), median_ms=1e3 * statistics.median(ts),
                         columns=0 if sh is None else len(sh),
                         routes=None if plan is None else sorted(set(plan.route)))
    ctx = mkl.make_context(info, path, node, None, 0, fix)
    out['book'] = dict(packages=book.npkg, legs=book.nleg, flows=book.nflows,
                       live_flows=book.live_flows(ctx.date), date=int(ctx.date))
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    main()
