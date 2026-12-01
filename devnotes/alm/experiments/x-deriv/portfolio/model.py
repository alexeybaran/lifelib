"""Build the reduced portfolio model (live modelx) on one path, run it, and log the trades
for the independent replay."""
import inspect
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import modelx as mx
import numpy as np

import cells
import pf
from path import Path as PathT
from xd import legbook

DEFAULTS = dict(opening_ratio=1.03, cash0=0.0, bond_cost=0.001, fx_cost=0.0003,
                swap_cost_bp_yr=0.2, hedge_ratio=1.0, reinvest=0.99, stress_bp=150.0,
                buffer_mult=0.0)
# reinvest 0.99: the hedge's trade cost is paid after the reinvestment is sized


def build(path, **params):
    P = dict(DEFAULTS, **params)
    m = mx.new_model("XDerivPortfolio")
    s = m.new_space("Portfolio")
    for name, fn in inspect.getmembers(cells, inspect.isfunction):
        if fn.__module__ == cells.__name__:
            s.new_cells(name, formula=fn)
    s.path = path
    s.pf = pf
    s.np = np
    s.P = P
    s.legbook = legbook
    return m, s


def run(path, **params):
    m, s = build(path, **params)
    t0 = time.perf_counter()
    T = path.T
    rows = []
    for t in range(T):
        c = s.cash(t)
        pl = s.trades(t)
        rows.append(dict(
            t=t, as_of=path.as_of(t), cash_usd=float(c[0]), cash_eur=float(c[1]),
            receipts_usd=float(s.receipts(t)[0]), receipts_eur=float(s.receipts(t)[1]),
            liab=float(s.liab_payment(t)[0]), vm=float(s.vm(t).sum()),
            vm_ns=[float(x) for x in s.vm(t)], coll=[float(x) for x in s.coll(t)],
            mv=[float(x) for x in s.mv(t)], value=s.value(t), liab_value=float(s.liab_value(t)),
            usd_liq_pre=float(s.usd_liquidity_pre(t)),
            sold=float(sum(-x[x < 0].sum() for d, x in pl["dq"].items() if d in s.qty(t - 1))),
            sales={f"{d}:{p}": float(-x[p]) for d, x in pl["dq"].items() if d in s.qty(t - 1)
                   for p in range(len(x)) if x[p] < 0},
            cost=float(pl["cost"]), conv_eur=float(pl["conv"][1]),
            fx_delta=s.fx_delta(t),
            id_cash=[float(x) for x in s.id_cash(t)], id_value=float(s.id_value(t)),
            id_parts=float(s.id_parts(t)), id_coll=float(s.id_collateral(t)),
            decision=bool(s.is_decision(t)),
            live_pkgs=int(sum(int((u != 0).sum()) for u in s.qty(t).values())),
            cohorts=sorted(int(d) for d in s.qty(t))))
    wall = time.perf_counter() - t0
    return m, s, rows, wall


def trade_log(s, path):
    """Everything the replay needs, as plain arrays and dicts (no modelx, no kernel)."""
    T = path.T
    books = s.books(T - 1)
    log = dict(T=T, acc=[path.acc(t).tolist() for t in range(T)],
               liab=[float(s.liab_payment(t)[0]) for t in range(T)],
               fix_base=path.fixings.base, fixings=path.fixings.table,
               books={d: {k: b.a[k] for k in b.a} | {"pk_lo": b.pk_lo, "pk_ratio": b.pk_ratio,
                                                      "pk_last_pay": b.pk_last_pay}
                      for d, b in books.items()},
               opening_qty={d: u.copy() for d, u in s.qty(-1).items()},
               cash0=s.cash(-1).copy(), coll0=s.coll(-1).copy(), as_of=[path.as_of(t) for t in range(T)],
               trades={}, mtm=[s.mtm_post(t).copy() for t in range(T)],
               fxv=[float(path.fxv(t)[1]) for t in range(T)], fx_cost=s.P["fx_cost"])
    for t in range(T):
        pl = s.trades(t)
        if pl["dq"] or pl["cost"] or pl["conv"].any():
            log["trades"][t] = dict(
                dq={d: u.copy() for d, u in pl["dq"].items()},
                lv={d: s.val(d, t)["lv"].copy() for d in pl["dq"]},
                cost_nonfx=float(pl["cost"] - abs(pl["conv"][1]) * path.fxv(t)[1] * s.P["fx_cost"]))
    log["closing"] = dict(cash=s.cash(T - 1).copy(), qty={d: u.copy() for d, u in s.qty(T - 1).items()},
                          coll=s.coll(T - 1).copy())
    return log
