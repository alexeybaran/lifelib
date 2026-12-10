"""Writes models/dv01/adjustments_actual.json and adjustments_valuation.json: the DV01 Cells rewritten or added so
that each of the two item levels the loop tool schedules (Actual: the policy; Valuation: one valuation item of a
policy) reads nothing outside itself but data, its own Cells, its item parameters and its imports. Each entry
gives the construct, the change, why it is exactly equivalent, and a judgement of readability.

    python3 models/dv01/make_adjustments.py

The three item Spaces of the model and how the loop form holds them:
  Market[as_of_month, scen_id, shock]: pure functions of (as_of_month, shock) and integer arguments, read from the
      ESG prices and the key-rate weights. Written here as keyed functions with as_of and shock as explicit
      arguments (mkt_*), present in both levels; scen_id is 1 throughout the pilot (the ESG table is path 1).
  Actual[idx, scen_id]: the policy level, projected over months 0 .. max(close) + 1.
  Valuation[valuation_month, idx, scen_id, shock]: an item level of the policy; valuation_month and shock become
      the item's parameters (data.valuation_month(), data.shock()), its three reads of the policy's Actual item
      become imports (data.imp_*()[idx]), and its month loop starts at valuation_month + 1.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
F = json.load(open(os.path.join(HERE, "inputs", "formulas.json")))

# ---- the Market Space as keyed functions of (as_of, sh, ...); shared by both levels -------------------------------
MARKET = {
    "mkt_esg": ('''def mkt_esg(i, j):
    """ESG.P_t_T_path(i, j, 1): the price at close i of 1 paid at month j, ESG path 1 (NaN where j < i)."""
    return data.esg_P()[i, j]
''', {"construct": "ESG.P_t_T_path(i, j, scen_id), a method of the ESG Space",
      "change": "a read of the ESG price table (esg_P.bin of the pilot inputs, path 1) as a keyed function",
      "equivalent": "exactly: the table is ESG.P_t_T_path(i, j, 1) for i = 0..40, j = 0..600, and scen_id is 1 for every item of the pilot",
      "readability": "equal"}),
    "mkt_shock_weight": ('''def mkt_shock_weight(sh, tenor_month):
    """Market.shock_weight with the item's shock as an argument."""
    if sh == -1:
        return 0.0
    node = data.shock_key_months()[sh]
    if tenor_month <= node:
        if sh == 0:
            return 1.0
        left = data.shock_key_months()[sh - 1]
        return max(0.0, (tenor_month - left) / (node - left))
    if sh == 11:
        return 1.0
    right = data.shock_key_months()[sh + 1]
    return max(0.0, (right - tenor_month) / (right - node))
''', {"construct": "Market.shock_weight: reads the item parameter shock; keeps the key months in a local tuple and tests len(key_months) - 1",
      "change": "shock is an argument; the tuple's elements are read where used (data.shock_key_months()[i]); len(key_months) - 1 is written 11",
      "equivalent": "exactly: the same arithmetic in the same order; shock_key_months has 12 elements (data.json shape [12]), so len - 1 = 11",
      "readability": "equal, except the 11, which ties the formula to the 12 key rates of the data"}),
    "mkt_base_price": ('''def mkt_base_price(as_of, maturity_month):
    """Market.base_price for any shock: the unshocked curve's price, the ESG price."""
    if maturity_month < as_of:
        raise ValueError('maturity_month must be a whole month on or after as_of_month')
    return mkt_esg(as_of, maturity_month)
''', {"construct": "Market.base_price: for shock >= 0 calls unshocked().base_price, another Market item (shock -1); checks the argument's Python type",
      "change": "unshocked().base_price(m) reduced to what it returns, ESG.P_t_T_path(as_of, m, scen_id); the isinstance checks dropped, the range check kept",
      "equivalent": "exactly: Market(as_of, scen, -1).base_price(m) is ESG.P_t_T_path(as_of, m, scen) (shock -1 takes the ESG branch), so every shock's base price is that value; every call passes a Python int (types.json), so the type checks never fire",
      "readability": "better: the base price is visibly the ESG price; the indirection through the unshocked item is gone"}),
    "mkt_affected": ('''def mkt_affected(as_of, sh, maturity_month):
    """Market.affected with the item's as_of_month and shock as arguments."""
    return (sh >= 0 and shock_bp != 0.0 and maturity_month > as_of
            and mkt_shock_weight(sh, maturity_month - as_of) != 0.0)
''', {"construct": "Market.affected: reads the item parameters", "change": "as_of and shock as arguments",
      "equivalent": "exactly: the same expression", "readability": "equal"}),
    "mkt_price": ('''def mkt_price(as_of, sh, maturity_month):
    """Market.price with the item's as_of_month and shock as arguments."""
    base = mkt_base_price(as_of, maturity_month)
    tenor = maturity_month - as_of
    if tenor == 0 or sh == -1:
        return base
    bump = shock_bp * mkt_shock_weight(sh, tenor)
    if bump == 0.0:
        return base
    annual_factor = base ** (-12.0 / tenor)
    return (annual_factor + bump) ** (-tenor / 12.0)
''', {"construct": "Market.price: reads the item parameters", "change": "as_of and shock as arguments",
      "equivalent": "exactly: the same statements", "readability": "equal"}),
    "mkt_rate": ('''def mkt_rate(as_of, sh, tenor_month, forward_month):
    """Market.rate with the item's as_of_month and shock as arguments."""
    if forward_month < 0:
        raise ValueError('forward_month must be a nonnegative whole month')
    if tenor_month < 0:
        raise ValueError('tenor_month must be a nonnegative whole month')
    if tenor_month == 0:
        return 0.0
    if forward_month < as_of:
        maturity = forward_month + tenor_month
        start = mkt_esg(forward_month, forward_month)
        end = mkt_esg(forward_month, maturity)
        return (start / end) ** (12.0 / tenor_month) - 1.0
    maturity = forward_month + tenor_month
    if sh >= 0 and not mkt_affected(as_of, sh, forward_month) and not mkt_affected(as_of, sh, maturity):
        return (mkt_base_price(as_of, forward_month) / mkt_base_price(as_of, maturity)) ** (12.0 / tenor_month) - 1.0
    return (mkt_price(as_of, sh, forward_month) / mkt_price(as_of, sh, maturity)) ** (12.0 / tenor_month) - 1.0
''', {"construct": "Market.rate: reads the item parameters; for an unaffected shocked curve calls unshocked().rate, another Market item; checks its arguments' Python types",
      "change": "as_of and shock as arguments; unshocked().rate(tenor, forward) written out as what it returns there; the isinstance checks dropped, the range checks kept",
      "equivalent": "exactly: unshocked().rate has the same as_of, so it passes the same checks and the same forward < as_of test (already false here), and with shock -1 it returns (price(f) / price(f + tenor)) ** (12 / tenor) - 1 with price = base_price; written with mkt_base_price, the same operations in the same order",
      "readability": "equal; the unshocked case is now explicit"}),
}

ACTUAL = {
    "market_rate": ('''def market_rate(t):
    return mkt_rate(t, -1, competitor_tenor(t), t)
''', {"construct": "market(t).rate(...): a call on the Market item Market(t, scen_id, -1)",
      "change": "the Market item's rate as the keyed function mkt_rate(as_of = t, shock = -1, ...)",
      "equivalent": "exactly: mkt_rate is Market.rate with the item's parameters as arguments", "readability": "equal"}),
    "renewal_quote": ('''def renewal_quote(t):
    tenor = 12 if is_annual_redeclare() else 60
    return mkt_rate(t, -1, tenor, t)
''', {"construct": "market(t).rate(tenor, t)", "change": "mkt_rate(t, -1, tenor, t)",
      "equivalent": "exactly, as market_rate", "readability": "equal"}),
    "capture_len": ('''def capture_len():
    """The Actual months the valuation items read: 0 .. max(close) + 1 = 24."""
    return 25
''', {"construct": "(none: the Actual Space has no projection length; Valuation items read it at valuation_month + 1)",
      "change": "an added Cell giving the policy level's horizon, max(valuation months) + 2 = 25 months",
      "equivalent": "adds nothing: the report reads Actual only at months 0, 12 and 24",
      "readability": "an extra Cell, tied to the closes -1, 11, 23 of the report"}),
}

VALUATION = {
    "av_pp_init": ('''def av_pp_init():
    return data.imp_av_pp_open()[idx]
''', {"construct": "act.av_pp_open(valuation_month + 1): a call on the policy's Actual item",
      "change": "an import: the policy level's av_pp_open at month valuation_month + 1, captured when that month is computed",
      "equivalent": "exactly: the same value, read once", "readability": "worse: the link to the Actual item becomes a declared import"}),
    "credit_rate_init": ('''def credit_rate_init():
    return data.imp_credit_rate_open()[idx]
''', {"construct": "act.credit_rate_open(valuation_month + 1)", "change": "an import, as av_pp_init",
      "equivalent": "exactly", "readability": "as av_pp_init"}),
    "pols_if_init": ('''def pols_if_init():
    return data.imp_pols_if_open()[idx]
''', {"construct": "act.pols_if_open(valuation_month + 1)", "change": "an import, as av_pp_init",
      "equivalent": "exactly", "readability": "as av_pp_init"}),
    "t_entry": ('''def t_entry():
    return max(data.valuation_month() + 1, -duration_mth_init())
''', {"construct": "reads the item parameter valuation_month", "change": "the item parameter as data.valuation_month()",
      "equivalent": "exactly", "readability": "equal"}),
    "market_rate": ('''def market_rate(t):
    return mkt_rate(data.valuation_month() + 1, data.shock(), competitor_tenor(t), t)
''', {"construct": "market().rate(...): a call on the Market item Market(valuation_month + 1, scen_id, shock)",
      "change": "mkt_rate with the item's as_of and shock as arguments", "equivalent": "exactly", "readability": "equal"}),
    "renewal_quote": ('''def renewal_quote(t):
    tenor = 12 if is_annual_redeclare() else 60
    return mkt_rate(data.valuation_month() + 1, data.shock(), tenor, t)
''', {"construct": "market().rate(tenor, t)", "change": "mkt_rate(valuation_month + 1, shock, tenor, t)",
      "equivalent": "exactly", "readability": "equal"}),
    "loop_start": ('''def loop_start():
    """The valuation item's first month: the month after the close."""
    return data.valuation_month() + 1
''', {"construct": "(none: the Valuation item's Cells are evaluated from valuation_month + 1 on, as the recursion from pv reaches them)",
      "change": "an added Cell: the first month of the item's month loop (the loop tool's start_cell)",
      "equivalent": "adds nothing: no Cell reads a month before t_entry() >= valuation_month + 1",
      "readability": "an extra Cell"}),
    "pv_acc": ('''def pv_acc(t):
    """pv() accumulated month by month: the running total after the cash flow of month t."""
    prev = 0.0 if t <= data.valuation_month() + 1 else pv_acc(t - 1)
    return prev + net_cf(t) * mkt_price(data.valuation_month() + 1, data.shock(), t + 1)
''', {"construct": "pv(): `for k in range(remaining_months()): total += cashflow_at_offset(k) * discount_factor(k)`, a loop whose length is a run-time value, in a Cell without a month",
      "change": "the sum as a month Cell carried from the item's first month: pv_acc(t) = pv_acc(t - 1) + net_cf(t) * price(t + 1); the item's result liability_pv = -pv_acc(proj_len() - 1), or -0.0 when the item has no month",
      "equivalent": "exactly: with t = valuation_month + 1 + k, cashflow_at_offset(k) = net_cf(t) for 0 <= k < remaining_months() (the item's months), discount_factor(k) = Market(valuation_month + 1, ...).price(valuation_month + k + 2) = mkt_price(..., t + 1); the products are added to a total starting at 0.0, one per month in increasing k, the same additions in the same order",
      "readability": "worse: a present value written as a running total; the original states the sum"}),
}


def write(level, cells):
    out = {"_comment": f"DV01 ({level} level): Cells rewritten or added for the loop schedule (models/dv01/make_adjustments.py).",
           "cells": {}, "notes": {}}
    for n, (src, note) in cells.items():
        out["cells"][n] = src
        out["notes"][n] = note
    json.dump(out, open(os.path.join(HERE, f"adjustments_{level}.json"), "w"), indent=1)
    print(f"adjustments_{level}.json: {len(cells)} Cells")


write("actual", {**ACTUAL, **MARKET})
write("valuation", {**VALUATION, **MARKET})
