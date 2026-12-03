"""m1: funding_sale pro rata with relief and relief_free (the kinked closed form), against a
brute-force maximum over the fraction sold."""
import sys
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
import almcore_path; almcore_path.setup()
import numpy as np
from types import SimpleNamespace as NS
import almcore.portfoliolib as pf
b = NS(npkg=2, pk_liq_rank=np.array([1, 2]), pk_origin=np.array([[0, 0], [0, 1]]), pk_ccy=np.array([0, 0]))
vals = {0: NS(pvc=np.array([1.0, 1.0]))}
q = {0: np.array([5.0, 5.0])}                     # A = 10 of proceeds
relief = {0: np.array([0.2, 0.2])}                # Rt = 2 of relief in all
for need, free in ((12.0, 5.0), (9.9, 5.0), (9.5, 1.0), (8.0, 0.0), (9.0, 3.0), (10.0, 2.0), (8.5, 1.9), (11.0, 0.5), (10.5, 2.5), (9.99, 1.99)):
    for mode in ('pro_rata', 'priority'):
        dq, raised, _, _ = pf.funding_sale(q, None, {0: b}, vals, need, 0.0, mode, relief=relief, relief_free=free)
        sold = -dq[0].sum() if 0 in dq else 0.0
        true_raised = sold * 1.0 - max(0.0, sold * 0.2 - free)
        best = 10.0 - max(0.0, 2.0 - free)               # selling everything
        print(f'{mode:9s} need {need:5.1f} free {free:3.1f}: sold {sold:6.3f} reported raised {raised:6.3f} true net {true_raised:6.3f} '
              f'(selling all would raise {best:6.3f}){"  <-- UNDERSELLS" if true_raised < min(need, best) - 1e-9 else ""}')
