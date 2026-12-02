"""optlib -- mandate -> LP / MILP -> TradePlan (X-OPT prototype; stateless, no caches).

    plan = optlib.solve(mandate, state, candidates, liabilities, market)

* ``mandate``  : optlib.Mandate (plain data; every constraint group named and overridable)
* ``state``    : optlib.Holdings (units held by stable id, free units, cash before trades, and
                 the held units' evaluation at the decision date)
* ``candidates``: optlib.Candidates (a prepared pool and its evaluation; may be large)
* ``liabilities``: optlib.LiabTarget (value, key-rate sensitivities, cumulative outflow ladder)
* ``market``   : optlib.DecisionMarket (FX spots and costs at the decision date)

Returns an immutable optlib.TradePlan (see tradeplan.py for the contract).
"""
from .builder import LPBuilder
from .mandate import Mandate, Limit, default_mandate
from .tradeplan import TradePlan
from .problem import Holdings, Candidates, LiabTarget, DecisionMarket, build
from .solve import solve, check, highs_solve
# select (MILP, round-and-repair) and rules are imported on use
