"""m2opt.decision -- one investment decision through the problem layer and the protocol, from
plain arrays.  For the later worker who puts the 49 real decisions of the captured optimiser
run (Milestone I, W1 run 2) through m2opt.

Two entries:

1. ``standard_form(lp)`` / ``solve_lp(lp, backend=...)``: the exact mandate the captured run
   solved.  Build it with the core as the run did, compile it, and hand the compiled LP to the
   protocol -- nothing is restated, so plans can be compared with the recorded ones::

       from almcore.mandate import xmandate
       D = xmandate.decision_data(p, state, cands, liab, mkt)      # the capture's inputs
       m, V = mandate.build(D)                                      # as Decider._build does
       res, plan = solve_lp(m.compile(), backend='highs')          # plan: {block: array}

   (The core's own solve adds a lexicographic pass on the optimal face (``solve.lex_pass``)
   and relaxation phases; ``solve_lp`` does not, so equal plans are expected only where the
   optimum is unique; compare objectives first.)

2. ``decide(...)``: a key-rate mandate stated in the PuLP syntax from arrays -- held lots,
   candidates, cash, FX, liabilities, limits -- solved through the protocol; returns a
   ``Plan``.  It is the X4 problem P2 with its data as arguments; edit the statement
   (``_statement``) to state another mandate.  Example (runs on the synthetic data)::

       python -m m2opt.decision

Arrays (n_h held lots, n_c candidates, C currencies, K key rates; values per unit, in the
instrument's currency unless said):

    held: dict(q=[n_h] units, price, cost (per unit, bid-offer), carry (per unit and year),
               ccy (int code < C), kr [n_h, K] (DV01 per unit), dv01, and any limit attribute
               named in ``limits`` (int codes: rating, issuer, sector, cls ...))
    cand: dict(price, cost, carry, ccy, kr [n_c, K], dv01, the same limit attributes)
    cash: [C] cash per currency;  fx: [C] base currency per unit of currency
    liab: dict(kr=[K] target key-rate DV01s in base currency, dv01=total)
    limits: [(attr, caps)] with caps an array of the maximum share of the portfolio per code
    params: band (key-rate band, relative), turnover (share), cash_floor (share),
            kr_penalty (per unit of DV01 outside the target, inside the band)
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from .protocol import StandardForm, route, WarmStart
import scipy.sparse as sp


# ------------------------------------------------------------------------------- entry 1

def standard_form(lp, sense=None):
    """StandardForm of a compiled almopt / almcore LP (``Model.compile()``): the cost includes
    the tie-break perturbation, as the engines solve it."""
    A = sp.csc_matrix((lp.A_data, lp.A_indices, lp.A_indptr), shape=(lp.nrow, lp.ncol))
    m = getattr(lp, 'm', None)
    return StandardForm(
        c=np.asarray(lp.cost, float) + np.asarray(getattr(lp, 'tb', 0.0), float), A=A,
        row_lo=np.asarray(lp.row_lo, float), row_hi=np.asarray(lp.row_hi, float),
        col_lo=np.asarray(lp.col_lb, float), col_hi=np.asarray(lp.col_ub, float),
        integrality=getattr(lp, 'integrality', None), row_name=lp.row_name,
        col_name=lp.col_name,
        row_groups={g.name: (g.start, g.start + g.R) for g in lp.groups},
        col_blocks={b.name: (b.start, b.start + b.n) for b in lp.blocks},
        sense=float(sense if sense is not None else getattr(m, 'sense', 1.0)))


def solve_lp(lp, backend='auto', warm=None, time_limit=60.0, **options):
    """(SolverResult, {block name: values}) for a compiled LP through the protocol."""
    sf = standard_form(lp)
    r = route(sf, backend, **options).solve(sf, warm, time_limit=time_limit)
    plan = {} if r.x is None else {k: r.x[a:b] for k, (a, b) in sf.col_blocks.items()}
    return r, plan


# ------------------------------------------------------------------------------- entry 2

@dataclass
class Plan:
    status: str                       # the protocol's status ('optimal', 'infeasible', ...)
    buy: np.ndarray = None            # [n_c] units bought
    sell: np.ndarray = None           # [n_h] units sold
    cash: np.ndarray = None           # [C] cash after trades
    objective: float = None           # in the mandate's sense
    binding: list = field(default_factory=list)    # [(row, dual, activity, lo, hi)]
    conflict: list = field(default_factory=list)   # infeasible: [(row, how)]
    warm: WarmStart = None            # pass to the next decision; .to_npz for a checkpoint
    timings: dict = field(default_factory=dict)    # build, solve_call, solver (s)
    result: object = None             # the SolverResult


def _statement(held, cand, cash, fx, liab, limits, band, turnover, cash_floor, kr_penalty):
    from .pulp import LpProblem, LpMaximize, lpDot, lpSum, Table
    K = len(liab['kr'])
    C = len(fx)
    keys = Table('keys', columns=dict(key=np.arange(K), target=np.asarray(liab['kr'], float)),
                 key='key')
    ccys = Table('ccys', columns=dict(ccy=np.arange(C), cash0=np.asarray(cash, float),
                                      fx=np.asarray(fx, float)), key='ccy')
    attrs = sorted({a for a, _ in limits})

    def table(name, d, extra):
        fxr = np.asarray(fx, float)[np.asarray(d['ccy'])]
        cols = dict(price=d['price'], cost=d['cost'], carry=d['carry'], ccy=d['ccy'],
                    dv01=d['dv01'], fx=fxr, kr=np.asarray(d['kr'], float) * fxr[:, None],
                    **{a: d[a] for a in attrs}, **extra)
        return Table(name, columns=cols, cols=dict(kr=keys))
    H = table('held', held, dict(q=np.asarray(held['q'], float)))
    B = table('cand', cand, {})
    total = float(np.sum(H.q * H.price * H.fx) + np.asarray(cash, float) @ np.asarray(fx, float))
    # --- the mandate, in PuLP syntax
    prob = LpProblem('decision', LpMaximize)
    buy = prob.add_variable_dicts('buy', B, lowBound=0)
    sell = prob.add_variable_dicts('sell', H, lowBound=0, upBound=H.q)
    cash_after = prob.add_variable_dicts('cash', ccys, lowBound=0)
    pairs = [(a, b) for a in range(C) for b in range(C) if a != b]
    conv = prob.add_variable_dicts('fx', pairs, lowBound=0) if pairs else {}
    for k in range(C):
        inflow = lpSum(conv[a, b] for a, b in pairs if b == k) / fx[k] if pairs else 0
        outflow = lpSum(conv[a, b] for a, b in pairs if a == k) / fx[k] if pairs else 0
        prob += (cash_after[k] == ccys.cash0[k] - lpDot(B.price + B.cost, buy[B.ccy == k])
                 + lpDot(H.price - H.cost, sell[H.ccy == k]) + inflow - outflow), f'cash_{k}'
    prob += lpDot(ccys.fx, cash_after) >= cash_floor * total, 'cash floor'
    kr_post = lpDot(H.kr, H.q - sell) + lpDot(B.kr, buy)
    prob.addConstraint(kr_post == keys.target, 'key rates', penalty=kr_penalty,
                       band=band * np.abs(keys.target))
    for attr, caps in limits:
        T = Table(f'lim_{attr}', columns={attr: np.arange(len(caps)),
                                          'hi': np.asarray(caps, float) * total}, key=attr)
        prob += (lpDot(H.price * H.fx, H.q - sell, by=H[attr])
                 + lpDot(B.price * B.fx, buy, by=B[attr]) <= T.hi), f'limit {attr}'
    prob += (lpDot(B.price * B.fx, buy) + lpDot(H.price * H.fx, sell)
             <= turnover * total), 'turnover'
    prob += (lpDot(H.carry * H.fx, H.q - sell) + lpDot(B.carry * B.fx, buy)
             - lpDot(B.cost * B.fx, buy) - lpDot(H.cost * H.fx, sell)
             - (1e-4 * lpSum(conv) if pairs else 0)), 'carry net of costs'
    return prob, buy, sell, cash_after


def decide(held, cand, cash, fx, liab, limits=(), *, band=0.05, turnover=0.10, cash_floor=0.01,
           kr_penalty=1e3, backend='auto', warm=None, time_limit=60.0):
    """One decision from arrays (module docstring); returns a ``Plan``."""
    t0 = time.perf_counter()
    prob, buy, sell, cash_after = _statement(held, cand, cash, fx, liab, limits, band, turnover,
                                             cash_floor, kr_penalty)
    T = {}
    prob.solve(backend=backend, warm=warm, time_limit=time_limit, timings=T)
    T['total'] = time.perf_counter() - t0
    r = prob.result
    from .pulp import value
    sol = prob.solution
    plan = Plan(status=r.status, result=r, warm=r.warm, timings=T)
    if r.x is not None:
        plan.buy, plan.sell, plan.cash = value(buy), value(sell), value(cash_after)
        plan.objective = prob.objective.value()
        plan.binding = sol.binding(top=15)
    if r.status not in ('optimal', 'inaccurate'):
        plan.conflict = sol.diagnostics.get('conflict', [])
    return plan


def _example():
    """The synthetic W1-size decision of X4 (P2) through ``decide``; three decisions with the
    warm state carried, the last one checkpointed and restored."""
    from . import data
    U = data.universe()
    limits = [('cls', [1.0, 0.55, 0.25, 0.12]), ('rating', [1, 1, 1, 0.30, 0.05, 0.025]),
              ('issuer', np.where(np.arange(400) < 9, 0.30, 0.02))]
    warm = None
    for t in range(3):
        Ut = data.decision(U, t)
        plan = decide(Ut.held, Ut.cand, Ut.cash0, data.FX,
                      dict(kr=Ut.lkr / data.FX[0], dv01=Ut.ldv01), limits, warm=warm)
        print(f'decision {t}: {plan.status}, objective {plan.objective:,.2f}, '
              f'bought {np.count_nonzero(plan.buy > 1e-9)} names, '
              f'sold {np.count_nonzero(plan.sell > 1e-9)} lots, '
              f'{plan.timings["total"] * 1e3:.1f} ms, warm start: {plan.result.diagnosis.get("warm")}')
        warm = plan.warm
    print('binding rows:', [b[0] for b in plan.binding[:6]])
    import os
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), 'basis.npz')
    plan.warm.to_npz(path)
    print('checkpoint of the warm state:', os.path.getsize(path), 'bytes')


if __name__ == '__main__':
    _example()
