"""Own known-answer case for FW-1 (not used by the author): one UST zero-coupon bond maturing
in month 0 (its proceeds are cash from month 0 on), a flat annuity A for N months, no D&D
(GOV), no reinvestment possible before the first decision (rule, T = N + 1 = 11) or a hold
strategy over 24 months (decisions at 11 and 23 run on an empty book).

Hand computation: after month 0 all assets are cash accruing at acc(t):
  cash_0 = N_b - A,  cash_t = cash_{t-1} acc(t) - A.   The least N_b with cash_t >= 0 for all t
  is N_b* = A * sum_{t=0}^{N-1} prod_{j=1}^{t} 1/acc(j)  (the last month binds), and
  b* = N_b* x (opening value of one unit of the bond).
usage: ALMCORE_PURE=1 python known_cash.py CORE_DIR OUT.json"""
import json, sys, time
sys.path.insert(0, sys.argv[1] + '/frameworks/tests')
import fw1_fixture as F  # noqa
import numpy as np
from almcore.assetlib import books
from almcore.portfoliolib import StrategySpec
from model import universe as U
from frameworks.bermuda import assumptions as A, model as FM, run as RUN

PATHS = tuple(range(FM.FIRST_ID, FM.FIRST_ID + FM.N_PATHS))
out = {}
for case, T, term, strat in (('rule_T11', 11, 10, A.inner_strategy('rule')),
                             ('hold_T24', 24, 23, StrategySpec('none', A.SBA_PARAMS))):
    t0 = time.perf_counter()
    book = books.prepare([F.zcb(2025, 1, label='zcb m0')], U.conventions())
    ann = dict(amount=1000.0, decay=0.0, term=term)
    cfg = (A.TrialConfig(name=case, strategy=strat, haircuts=A.dd_haircuts()),)
    m = FM.build_model(T, configs=cfg, xtol=1e-6, opening_book=book, opening_weights=np.ones(1),
                       templates=U.template_books(T, n_issuers=1), liabilities='annuity',
                       annuity=ann, model_name='KC' + case)
    try:
        res, _ = RUN.solve_paths(m, PATHS, (0,))
        rows = []
        for s in PATHS:
            P = m.Path[s]
            unit = float(P.opening_val(-1).pv[0])            # opening value of one unit
            acc = [float(P.acc(t)[0]) for t in range(T)]
            D = [1.0]
            for t in range(1, term):
                D.append(D[-1] / acc[t])
            expect = unit * ann['amount'] * sum(D)
            r = res[s]['sba'][0]
            rows.append(dict(path=s, x=r['x'], expect=expect, diff=r['x'] - expect,
                             status=r['status'], trials=r['trials'], liab0=res[s]['liab0']))
            print(case, s, f"x={r['x']:.6f} expect={expect:.6f} diff={r['x'] - expect:+.3e} "
                  f"{r['status']} trials={r['trials']} liab0={res[s]['liab0']:.6f}", flush=True)
        tab = RUN.bel_table(res)
        out[case] = dict(rows=rows, bel=tab['bel'], binding=tab['binding'],
                         seconds=time.perf_counter() - t0)
        print(case, 'BEL', tab['bel'], 'binding', tab['binding'], flush=True)
    finally:
        m.close()
json.dump(out, open(sys.argv[2], 'w'), indent=1)
