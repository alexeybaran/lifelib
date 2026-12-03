"""Inputs of the ABS model on the core: behaviour (ABS-2's standard model, unchanged), deal
terms (ABS-2's deal), how the ABS reads the core's market, and the tranches as instruments
(ratings, discount roles, prices, bid-offer).

Calendar: a deal's month w (w = 0 its cut-off, flows in months 1..360, ABS-2's grid) is the
period ending at core node ``N0 + w`` (``N0`` the cut-off node), i.e. core model month
``N0 + w - 1``, whose close is node ``N0 + w``.
"""
import numpy as np

N_MONTHS = 360
NW = N_MONTHS + 1
LAG = 6

# ABS-2's standard behavioural model (coefficients unchanged; params.PREPAY / DEFAULT / SEVERITY)
PREPAY = dict(turnover=0.06, ramp=30.0, refi_max=0.35, refi_mid=0.0075, refi_slope=0.002,
              burn=0.03, cpr_cap=0.95)
PREPAY_ORDER = ('turnover', 'ramp', 'refi_max', 'refi_mid', 'refi_slope', 'burn', 'cpr_cap')
DEFAULT = dict(cdr_base=0.006, fico_ref=700.0, fico_scale=60.0, ltv_ref=0.8, age_peak=30.0,
               age_decline=0.6, age_span=90.0, age_floor=0.4, io_shock=1.5, io_shock_m=12.0,
               cdr_cap=0.5)
DEFAULT_ORDER = ('cdr_base', 'fico_ref', 'fico_scale', 'ltv_ref', 'age_peak', 'age_decline',
                 'age_span', 'age_floor', 'io_shock', 'io_shock_m', 'cdr_cap')
SEVERITY = dict(sev_a=0.10, sev_b=0.6, sev_pivot=0.5, sev_min=0.10, sev_max=0.60)
SEVERITY_ORDER = ('sev_a', 'sev_b', 'sev_pivot', 'sev_min', 'sev_max')


def coefs(prepay=None, default=None, severity=None):
    p = dict(PREPAY, **(prepay or {}))
    d = dict(DEFAULT, **(default or {}))
    s = dict(SEVERITY, **(severity or {}))
    return (np.array([p[k] for k in PREPAY_ORDER]), np.array([d[k] for k in DEFAULT_ORDER]),
            np.array([s[k] for k in SEVERITY_ORDER]))


# ABS-2's deal: A1, A2 floating (margin over the index); M, B fixed; OC 8%; reserve; triggers;
# clean-up call at 10%.  The residual tranche is not modelled (owner's decision, ABS-2).
DEAL = dict(tr_names=('A1', 'A2', 'M', 'B'), tr_share=(0.40, 0.35, 0.10, 0.07),
            tr_float=(1, 1, 0, 0), tr_group=(0, 0, 1, 2),
            tr_coupon=(0.0040, 0.0060, 0.0550, 0.0700),
            trustee_fee=0.0005, reserve_pct=0.005, oc_target_pct=0.08, oc_step_pct=0.16,
            oc_floor_pct=0.005, stepdown=36, cumloss_limit=(0.010, 0.020, 0.030),
            oc_trigger=1.03, call_pct=0.10)

# The market the ABS reads: every rate comes from the core's Market[s, v, shock] (no rate
# model of its own).  The one-month index is the forward one-month rate on the index role
# (continuous); the mortgage market rate (the refinancing incentive) is the 10-year zero rate
# on the mortgage role plus a constant spread (ABS-2's definition, on the core's curve).
MARKET = dict(index_role='USD.IDX3M', mortgage_role='USD.OIS', mr_tenor=120, mr_spread=0.015,
              ccy='USD')

# Tranches as instruments.  Ratings and discount roles (spread convention 'bucket': the
# rating's credit role of the core, so the value follows the scenario's spread bucket, plus a
# residual z-spread calibrated to the price at the first node and then held; 'held': the
# currency's OIS role plus a total z-spread calibrated and held).
TRANCHE = dict(rating=('AA', 'AA', 'A', 'BBB'),
               role={'AA': 'AA.CORP.USD', 'A': 'A.CORP.USD', 'BBB': 'BBB.CORP.USD'},
               ois_role='USD.OIS',
               # half-spread on price (proposed; ABS-3): 1.5x the core's corporate levels of the
               # same rating (AA / A / BBB 10 / 15 / 25 bp -> 15 / 25 / 40 bp), rounded up --
               # ABS trade less often and in smaller size than corporates of the same rating
               half_spread={'AA': 0.0015, 'A': 0.0025, 'BBB': 0.0040},
               liq_rank={'AA': 30, 'A': 35, 'BBB': 40},
               sector='SPV', family='ABS')

# New-issue fixed tranches pay the 5-year zero rate at issue plus these margins (rounded to
# 1/8 %); floating tranches the deal's margins; all are priced at par at issue.
NEW_ISSUE_FIXED_MARGIN = {2: 0.0175, 3: 0.0300}
