"""m2opt -- Milestone II prototype of the optimiser's back-end protocol (axis S-opt) and of the
quadratic extension of the PuLP-syntax layer (axis D), on top of the X-OPT5 layer
(``experiments/x-opt5/almopt``, imported unchanged).

    from m2opt.pulp import *          # PuLP's names + lpSumSquares; prob.solve(backend=...)
    from m2opt.protocol import StandardForm, SolverResult, WarmStart, route
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_XOPT5 = os.path.join(os.path.dirname(_HERE), 'experiments', 'x-opt5')
if _XOPT5 not in sys.path:
    sys.path.insert(0, _XOPT5)
