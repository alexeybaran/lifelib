"""r_names (buy_names > 1) builds n_cand rows each holding every buy column: nnz ~ n^2."""
import sys, time
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core/tests')
import almcore_path; almcore_path.setup()
import numpy as np
from dataclasses import replace
import test_mandate as TM
from almcore.mandate import xmandate, lp_decide

fx = np.array([1.0, 1.1])
for n_iss in (4, 16, 40):
    inp = TM.inputs(C=2, cash=np.array([3.0e5, 0.0]), cand=TM.pool(fx, 2, 2, n_iss=n_iss))
    for bn in (1, 50):
        md = TM.mandate(kr_tol_rel=1e6, allow_derivatives=False, turnover_max=1.0, buy_names=bn)
        objs = TM.dec.to_mandate_objects(inp)
        D = xmandate.decision_data(md.params, *objs)
        m, V = md.build(D)
        lp = m.compile()
        rows = [(g.name, g.R) for g in lp.groups if g.name.startswith('names')]
        t0 = time.perf_counter(); p = lp_decide(md, inp, pricing=0); dt = time.perf_counter() - t0
        print(f'n_cand={D.cand.n:5d} buy_names={bn:3d} nnz={lp.nnz:8d} names_rows={rows} '
              f'solve={dt:.3f}s n_buy={len(p.buy_rows)}')
