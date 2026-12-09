"""Writes models/va/adjustments.json: the VA_US_SEC Cells rewritten or added for the loop schedule, each built from
the model's own formula (docstring kept, with a note), with the reason and the kind of change for the report.

    python3 models/va/make_adjustments.py"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
F = json.load(open(os.path.join(HERE, "..", "..", "..", "round2", "va-inputs", "formulas.json")))["Projection"]


def doc(n, note):
    s = F[n]
    a = s.index('"""')
    b = s.index('"""', a + 3)
    return s[:b].rstrip() + "\n\n    *Adjusted for the loop schedule:* " + note + '\n    """\n'


def body_of(n):
    s = F[n]
    return s[s.index('"""', s.index('"""') + 3) + 3:].lstrip("\n")


def position_loop(b):
    """'for j in range(subaccount_count()):' and its body -> a loop over the fixed number of fund-set positions,
    positions past the count skipped, reading the position's chain."""
    lines, out, k = b.split("\n"), [], 0
    while k < len(lines):
        ln = lines[k]
        if ln.strip() == "for j in range(subaccount_count()):":
            ind = ln[:len(ln) - len(ln.lstrip())]
            out += [f"{ind}for j in range(subaccount_positions):", f"{ind}    if j < subaccount_count():"]
            k += 1
            while k < len(lines) and (lines[k].startswith(ind + " ") or not lines[k].strip()):
                x = lines[k]
                x = x.replace("sa_pp_at(t, subaccount_id(j), timing)", "sa_pos_at(t, j, timing)")
                x = x.replace("sa_pp(t, subaccount_id(j))", "sa_pos(t, j)")
                x = x.replace("sa_pp_at(t, i, BEF_INV)", "sa_pos_at(t, j, BEF_INV)")
                out.append(("    " + x) if x.strip() else x)
                k += 1
            continue
        out.append(ln)
        k += 1
    r = "\n".join(out)
    assert r != b
    return r


C = {}
C["sa_pos"] = '''def sa_pos(t, j):
    """The subaccount value per policy at the end of month t, for the subaccount at POSITION j of the policy's fund
    set (``subaccount_id(j)``); 0.0 at a position past :func:`subaccount_count`.

    *Added for the loop schedule:* :func:`sa_pp` keyed by position instead of id, so that each position's chain is a
    Cell of the month at a position known when the model is generated. The relation is :func:`sa_pp`'s, unchanged.
    """
    if j >= subaccount_count():
        return 0.0
    if not is_active(t) or depleted_open(t):
        return 0.0
    i = subaccount_id(j)
    sa = sa_pos(t - 1, j) if t > t_entry() else sa_pp_init(i)
    sa = sa + alloc(i) * prem_to_av_pp(t)
    base = av_pp_at(t, BEF_WD)
    sa = sa * (1.0 - wd_pp(t) / base) if base > 0.0 else 0.0
    sa = sa * unit_growth(t, i)
    base = av_pp_at(t, BEF_FEE)
    return sa * (1.0 - charge_pp(t) / base) if base > 0.0 else 0.0
'''
C["sa_pos_at"] = '''def sa_pos_at(t, j, timing):
    """The subaccount value per policy within month t at the stage ``timing``, for the subaccount at POSITION j of the
    fund set; 0.0 at a position past :func:`subaccount_count`.

    *Added for the loop schedule:* :func:`sa_pp_at` keyed by position instead of id; the relation is unchanged.
    """
    if j >= subaccount_count():
        return 0.0
    if not is_active(t) or depleted_open(t):
        return 0.0
    i = subaccount_id(j)
    sa = sa_pos(t - 1, j) if t > t_entry() else sa_pp_init(i)
    if timing == BEF_PREM:
        return sa
    sa = sa + alloc(i) * prem_to_av_pp(t)
    if timing == BEF_WD:
        return sa
    base = av_pp_at(t, BEF_WD)
    sa = sa * (1.0 - wd_pp(t) / base) if base > 0.0 else 0.0
    if timing == BEF_INV:
        return sa
    sa = sa * unit_growth(t, i)
    if timing == BEF_FEE:
        return sa
    if timing == EOM:
        return sa_pos(t, j)
    raise ValueError("invalid timing")
'''
C["sa_pp"] = doc("sa_pp", "read from the chain of the position that holds id i, :func:`sa_pos` (0.0 where the fund set "
                 "holds no i).") + '''    v = 0.0
    for j in range(subaccount_positions):
        if j < subaccount_count() and subaccount_id(j) == i:
            v = sa_pos(t, j)
    return v
'''
C["sa_pp_at"] = doc("sa_pp_at", "read from the chain of the position that holds id i, :func:`sa_pos_at` (0.0 where "
                    "the fund set holds no i).") + '''    v = 0.0
    for j in range(subaccount_positions):
        if j < subaccount_count() and subaccount_id(j) == i:
            v = sa_pos_at(t, j, timing)
    return v
'''
POS = ("the sum runs over the fund-set positions up to the fixed :data:`subaccount_positions`, positions past "
       ":func:`subaccount_count` skipped, reading each position's chain (the same terms in the same order).")
for n in ("av_pp", "av_pp_at", "av_pp_init", "fund_expense_pp", "asset_charge_pp"):
    C[n] = doc(n, POS) + position_loop(body_of(n))
C["wd_in_year"] = '''def wd_in_year(t):
    """True when a withdrawal has been taken in the contract year of month t, up to and including month t; where the
    year opened before the policy's first month on the books, :func:`wd_this_year_init` answers for those months.

    *Added for the loop schedule:* the year's scan of :func:`is_wd_year` carried month by month, so that a reader
    needs only this month (:func:`bonus_pp`, at the year's last month) or the year's closing month
    (:func:`lapse_wd_factor`, which the schedule therefore computes up to 11 months late).
    """
    if not is_active(t):
        return False
    if is_wd_taken(t):
        return True
    if t == t_entry() or is_year_start(t):
        return t_of_month(12 * (policy_year(t) - 1)) < t_entry() and wd_this_year_init()
    return wd_in_year(t - 1)
'''
b = body_of("bonus_pp")
C["bonus_pp"] = doc("bonus_pp", "the year's withdrawal test reads :func:`wd_in_year` at this month, the anniversary "
                    "month, where it equals :func:`is_wd_year`.") + b.replace("or is_wd_year(t):", "or wd_in_year(t):")
assert "wd_in_year(t)" in C["bonus_pp"]
C["lapse_wd_factor"] = doc("lapse_wd_factor", "reads :func:`wd_in_year` at the year's closing month inside the frame, "
                           "which equals :func:`is_wd_year` of the year.") + '''    if not is_active(t):
        return 1.0
    return lapse_wd_year_factor if wd_in_year(min(anniv_mth(t), proj_len() - 1)) else 1.0
'''
C["rb_entry_bef_wd"] = '''def rb_entry_bef_wd(t):
    """``rb_pp_at(t_entry(), BEF_WD)``: the roll-up base before withdrawals in the policy's first month on the books,
    carried from that month on.

    *Added for the loop schedule:* :func:`rb_prior_anniv_pp` read that month, a month fixed per policy, from every
    later month; carried here, a reader needs only the month before.
    """
    if t <= t_entry():
        return rb_pp_at(t, BEF_WD)
    return rb_entry_bef_wd(t - 1)
'''
b = body_of("rb_prior_anniv_pp")
C["rb_prior_anniv_pp"] = doc("rb_prior_anniv_pp", "the first month's base is read from :func:`rb_entry_bef_wd` at "
                             "this month.") + b.replace("return rb_pp_at(t_entry(), BEF_WD)", "return rb_entry_bef_wd(t)")
assert "rb_entry_bef_wd(t)" in C["rb_prior_anniv_pp"]
C["phi_glwb_vix_at"] = '''def phi_glwb_vix_at(t):
    """``phi_glwb_vix(contract_quarter(t))``, the VIX-formula GLWB charge rate of month t's contract quarter, carried
    from month to month: within a quarter, the previous month's rate; in a quarter's first month, the formula of
    :func:`phi_glwb_vix` with the previous month's rate (the previous quarter's) as its prior, or
    :func:`phi_glwb_init` in the quarter under way at the valuation date. 0.0 off cover or off the VIX fee rule.

    *Added for the loop schedule:* :func:`phi_glwb_vix` recurses on the contract quarter ``k - 1``, a key other than
    the month; carried by month, each month needs only the month before.
    """
    if not is_active(t) or not is_fee_reset_vix():
        return 0.0
    k = contract_quarter(t)
    if k <= 1:
        return phi_glwb_curr
    if t > t_entry() and contract_quarter(t - 1) == k:
        return phi_glwb_vix_at(t - 1)
    if k == max(duration_mth_init(), 0) // 3 + 1:
        prior = phi_glwb_init()
    else:
        prior = phi_glwb_vix_at(t - 1)
    avg = vix_sq(k)
    if vix_divisor == 0.0:
        raise ZeroDivisionError("float division by zero")
    raw = phi_glwb_curr + vix_fee_coef * (avg / vix_divisor - vix_offset)
    lo = max(vix_corridor_lo, prior - vix_band)
    hi = min(vix_corridor_hi, prior + vix_band)
    return min(hi, max(lo, raw))
'''
b = body_of("phi_glwb")
C["phi_glwb"] = doc("phi_glwb", "the VIX rate is read from :func:`phi_glwb_vix_at` at this month.") + \
    b.replace("return phi_glwb_vix(contract_quarter(t))", "return phi_glwb_vix_at(t)")
assert "phi_glwb_vix_at(t)" in C["phi_glwb"]

NOTES = {
    "sa_pos": ("added", "the subaccount state chain sa_pp(t, i) is read by its callers at a subaccount id known only "
               "at run time (subaccount_id(j))", "the chain keyed by position j instead of id: j is a constant in every "
               "call once the loops over positions are unrolled, so each position's chain is a Cell of the month"),
    "sa_pos_at": ("added", "as sa_pos, for sa_pp_at(t, i, timing)", "keyed by position"),
    "sa_pp": ("adjusted", "a state chain called with a run-time id", "a selector by id over the positions' chains (kept "
              "for the result quantity sa_pp_1 and the debugging values)"),
    "sa_pp_at": ("adjusted", "as sa_pp", "a selector by id over sa_pos_at"),
    "av_pp": ("adjusted", "a for loop over range(subaccount_count()), a count known only at run time, summing a chain "
              "at run-time ids", "a loop over a fixed number of positions (a Reference added: subaccount_positions = 9, "
              "the fund table's width), positions past the count skipped; the tool unrolls it"),
    "av_pp_at": ("adjusted", "as av_pp", "as av_pp"),
    "av_pp_init": ("adjusted", "as av_pp (a constant per policy)", "as av_pp"),
    "fund_expense_pp": ("adjusted", "as av_pp", "as av_pp"),
    "asset_charge_pp": ("adjusted", "as av_pp", "as av_pp"),
    "wd_in_year": ("added", "is_wd_year scans the whole contract year, months after its own included, in a loop with a "
                   "run-time range", "the scan carried month by month (an accumulator, look-back 1)"),
    "bonus_pp": ("adjusted", "read is_wd_year(t), which reads up to 11 months ahead, and the account chain it feeds "
                 "(depletion) is what those months read: a cycle across months", "reads wd_in_year(t): equal at the "
                 "anniversary month, the only month where bonus_pp is not 0"),
    "lapse_wd_factor": ("adjusted", "read is_wd_year(anniv_mth(t)): the whole contract year, up to 11 months AFTER t (a "
                        "genuine look-ahead: a month's lapse rate depends on withdrawals later in the year)",
                        "reads wd_in_year at the year's closing month inside the frame; the tool computes "
                        "lapse_wd_factor and what depends on it 11 months behind the account chain (retiming)"),
    "rb_entry_bef_wd": ("added", "rb_prior_anniv_pp read rb_pp_at(t_entry(), BEF_WD): a month fixed per policy, a "
                        "look-back that grows with t", "the first month's value carried forward (look-back 1)"),
    "rb_prior_anniv_pp": ("adjusted", "as rb_entry_bef_wd", "reads rb_entry_bef_wd(t)"),
    "phi_glwb_vix_at": ("added", "phi_glwb_vix(k) recurses on the contract quarter k - 1, a key other than the month, "
                        "and is read every month (its depth grows with the quarter)", "the quarter's rate carried by "
                        "month (look-back 1); the same formula in a quarter's first month"),
    "phi_glwb": ("adjusted", "as phi_glwb_vix_at", "reads phi_glwb_vix_at(t)"),
}
adj = {"_comment": "VA_US_SEC: Cells rewritten or added so that every reference is to this month or a bounded earlier "
       "or later month, at a position known when the model is generated. One Reference added. Relationship style "
       "kept: one definition per Cell, no month loop, no ordering by hand. Generated by make_adjustments.py.",
       "refs": {"subaccount_positions": {"kind": "int", "value": 9}},
       "cells": C,
       "notes": {k: {"kind": v[0], "construct": v[1], "change": v[2]} for k, v in NOTES.items()}}
json.dump(adj, open(os.path.join(HERE, "adjustments.json"), "w"), indent=1)
print(f"{len(C)} Cells written")
