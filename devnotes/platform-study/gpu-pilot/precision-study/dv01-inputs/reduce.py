"""The pilot's reduced DV01 scope (PILOT-BRIEF.md, task A): the live dv01_sec model with four product
features switched off by rewriting the Cells that read them, in both Actual and Valuation.

Removed: the market value adjustment (MVA), the minimum guaranteed surrender value (MGSV), the free
withdrawal allowance and its MVA/charge exemptions, and the tracking of interest credited and of
premiums accumulated at GMIR that only those features read.  Kept: everything else, in particular the
three item Spaces (Market, Actual, Valuation), the Valuation item's reference to its Actual item
(`act`), the Market items and the shocked-to-unshocked reference, recursion with lags (`av_pp`,
`pols_if_at`), branches, table lookups (mortality, surrender charges, age caps, withdrawals), the
crediting rate re-declared from the market, dynamic lapse on the market rate, and the sums across items.

    from reduce import reduce; m = build_model(); reduce(m)
"""
REWRITES = {
    # surrender value without MVA; benefit without the MGSV floor
    "surr_value_pp": "def surr_value_pp(t):\n    return av_pp(t) - surr_charge_pp(t)\n",
    "surr_benefit_pp": "def surr_benefit_pp(t):\n    return surr_value_pp(t)\n",
    # withdrawals: the scheduled amount, no free-withdrawal utilisation, no MVA on the excess
    "wd_pp": "def wd_pp(t):\n    if not is_active(t):\n        return 0.0\n    return wd_scheduled_pp(t)\n",
    "wd_payment_pp": "def wd_payment_pp(t):\n    return wd_pp(t) - wd_charge_pp(t)\n",
    "wd_excess_pp": "def wd_excess_pp(t):\n    return wd_pp(t)\n",
    "surr_excess_pp": "def surr_excess_pp(t):\n    return av_pp(t)\n",
    # claims: maturity pays the account value (no MGSV); annuitization without the free-withdrawal exemption
    "claim_pp": ("def claim_pp(t, kind):\n    if kind == DEATH:\n        account = av_pp(t)\n        benefit = surr_benefit_pp(t)\n"
                 "        return max(account, benefit)\n    elif kind == LAPSE:\n        return surr_benefit_pp(t)\n"
                 "    elif kind == ANNUITIZATION:\n        return annuitization_pp(t)\n    elif kind == MATURITY:\n        return av_pp(t)\n"
                 "    else:\n        raise ValueError('invalid kind')\n"),
    "annuitization_pp": ("def annuitization_pp(t):\n    account = av_pp_at(t, BEF_INV)\n    if in_gp_window(t):\n        return account\n"
                         "    return account - surr_charge_rate(t) * account\n"),
    # lapse: no MVA lapse factor
    "lapse_rate": ("def lapse_rate(t):\n    if not is_active(t):\n        return 0.0\n"
                   "    rate = lapse_rate_base(t) * gmir_factor() + lapse_dyn_rate(t)\n"
                   "    return min(lapse_rate_max, max(lapse_rate_min, rate))\n"),
}


def reduce(model):
    for sp in (model.Actual, model.Valuation):
        for name, src in REWRITES.items():
            assert name in sp.cells, (sp.name, name)
            sp.cells[name].set_formula(src)
    return model
