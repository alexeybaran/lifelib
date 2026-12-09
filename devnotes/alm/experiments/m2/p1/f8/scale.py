"""F8: cost of one decision and one funding month against held rows N and candidates K (T-3),
on synthetic books as f4/fp_run.py scale (run 0's opening cash rows repeated to N in cohorts of
5,000; candidates from the month-11 pool repeated to K).  The decision is timed as a repeated
run sees it: new issues looked up in the path's new-issue table (one earlier call fills it).
Plan checks off and on.  Medians of REPEATS.  -> results/scale.jsonl

usage: quiet-run taskset -c 3 python scale.py [REPEATS]
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'f4'))
from fp_run import setup, st, fp, np, assetlib, _Ns, fp_elig  # noqa: E402

_pc = time.perf_counter


def main(a):
    reps = int(a[0]) if a else 15
    path, spec, S, P, _ = setup(0, 'fixed')
    mis = {t: path.month_inputs(t, spec) for t in path.cap.months}
    c0, _ = st.opening_carry(path, spec, P)
    t = 11
    mi = mis[t]
    ctx = path.ctx(t)
    b0 = c0.books[0]
    cls0, hs0, lp0, cash0, _ = fp.attrs(b0)
    good = np.flatnonzero(cash0 & (lp0 > mi.date + 400))
    pool0, _ = path.pool(t)
    pc, _, plp, pcash, _ = fp.attrs(pool0)
    pgood = np.flatnonzero(pcash & (plp > mi.date) & fp_elig(pool0, S.params))
    rng = np.random.default_rng(7)
    out = []
    for N in (1000, 5000, 20000, 50000):
        sizes = [min(5000, N - i) for i in range(0, N, 5000)]
        qty, books, vals = {}, {}, {}
        for j, n in enumerate(sizes):
            rows = np.sort(rng.choice(good, n, replace=n > len(good)))
            b = path.attach(assetlib.take(b0.book, rows), f'scale {N} {j}')
            books[j] = b
            vals[j] = assetlib.values(b, ctx)
            qty[j] = rng.uniform(1.0, 100.0, n)
            fp.attrs(b)
        H = sum(float(q @ vals[d].pvc) for d, q in qty.items())
        c = _Ns(qty=qty, enc={}, books=books)
        for K in (100, 1000, 10000):
            prow = np.sort(rng.choice(pgood, K, replace=K > len(pgood)))
            pool = path.attach(assetlib.take(pool0.book, prow), f'pool {K}')
            object.__setattr__(pool, '_m2_fp_elig', np.ones(K, bool))
            fp.attrs(pool)
            path2 = _Ns(pool=lambda _t, p=pool: (p, None), drop_pool=lambda _t: None,
                        attach=path.attach, ctx=path.ctx)
            mi2 = _Ns(t=t, date=mi.date, fxv=mi.fxv, ctx=ctx, path=path2)
            for checks in (False, True):
                P.checks = checks
                tm = dict(decision=[], dec_apply=[], funding=[], fund_apply=[])
                for r in range(reps + 2):
                    strat = fp.FixedProportions2(S.params, keep_records=False)
                    strat.w = np.array([0.4, 0, 0.1, 0.3, 0.2, 0, 0, 0, 0])
                    M = _Ns(vals=vals, liquidity_pre=0.05 * H, cash_floor=0.02 * H)
                    strat.plan(c, mi2, M, P)          # sets tau
                    strat.tau[[0, 4]] += 600.0        # two classes buy new issues
                    strat.plan(c, mi2, M, P)          # fills the new-issue table
                    t1 = _pc()
                    plan, new = strat.plan(c, mi2, M, P)
                    t2 = _pc()
                    bk, v2 = dict(books), dict(vals)
                    for d, (b, u) in new.items():
                        bk[d] = b
                        v2[d] = vals[0] if False else assetlib.values(b, ctx)
                    t3 = _pc()
                    fp.apply_array_plan(c, mi2, _Ns(), P, plan,
                                        {d: u for d, (b, u) in new.items()}, bk, v2)
                    t4 = _pc()
                    fplan = fp.prorata_funding(c, mi2, M, 0.01 * H, P)
                    t5 = _pc()
                    fp.apply_array_plan(c, mi2, _Ns(), P, fplan, {}, books, vals)
                    t6 = _pc()
                    if r >= 2:
                        tm['decision'].append(t2 - t1)
                        tm['dec_apply'].append(t4 - t3)
                        tm['funding'].append(t5 - t4)
                        tm['fund_apply'].append(t6 - t5)
                med = {k: float(np.median(v)) for k, v in tm.items()}
                dec = med['decision'] + med['dec_apply']
                fund = med['funding'] + med['fund_apply']
                res = dict(N=N, K=K, cohorts=len(sizes), checks=checks, reps=reps,
                           median_s=med, decision_s=dec, funding_s=fund,
                           t3_decision_s=(0.3e-3 + 60e-9 * N + 0.1e-6 * K),
                           t3_funding_s=(0.1e-3 + 60e-9 * N), new_cohorts=len(new))
                out.append(res)
                print(json.dumps({k: (round(v * 1e6) if isinstance(v, float) else v)
                                  for k, v in res.items() if k != 'median_s'}), flush=True)
    with open(HERE / 'results' / 'scale.jsonl', 'a') as f:
        for r in out:
            f.write(json.dumps(r, default=float) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:])
