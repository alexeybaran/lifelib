"""Default inputs of the ABS-2 prototype: grid, behavioural coefficients, deal terms.

Nothing here is read by the library (loanlib): the behavioural coefficients reach it as arrays
built by the model's Cells (``Behaviour.prepay_coef()`` etc.) from these defaults, which a user
overrides in the model. Months are absolute: month 0 is the cut-off date, flows fall in months
1..360. Rates are annual decimals; zero rates continuously compounded.
"""
N_MONTHS = 360                 # last projected month
NW = N_MONTHS + 1              # length of a month row, months 0..360
LAG = 6                        # recovery lag in months (an input of the engine)
VDATES = tuple(12 * d for d in range(30))   # 30 annual valuation dates (close of month v)
N_DATES = len(VDATES)
KR_YEARS = (2.0, 5.0, 10.0, 20.0, 30.0)     # five key rates, continuous compounding
N_KR = len(KR_YEARS)
BP = 1.0e-4
N_VIEWS = 1 + N_KR             # base + five key rates: the views a valuation date owns
N_SHOCK = N_KR + 1             # risk columns: five key rates + one discount-spread bump
NAGE = 512                     # columns of a rate table indexed by loan age (ages 0..511)

# Market (one-factor Hull-White on a monthly grid; market.py)
HW_A = 0.05
HW_SIGMA = 0.010
TENORS = 480
MR_TENOR = 120                 # mortgage market rate = 10-year zero rate + spread
MR_SPREAD = 0.015

# Standard prepayment model: turnover with a seasoning ramp + refinancing S-curve with burnout
PREPAY = dict(turnover=0.06, ramp=30.0, refi_max=0.35, refi_mid=0.0075, refi_slope=0.002,
              burn=0.03, cpr_cap=0.95)
PREPAY_ORDER = ('turnover', 'ramp', 'refi_max', 'refi_mid', 'refi_slope', 'burn', 'cpr_cap')

# Standard default model: hazard by score and LTV x age curve x payment shock after an IO period
DEFAULT = dict(cdr_base=0.006, fico_ref=700.0, fico_scale=60.0, ltv_ref=0.8, age_peak=30.0,
               age_decline=0.6, age_span=90.0, age_floor=0.4, io_shock=1.5, io_shock_m=12.0,
               cdr_cap=0.5)
DEFAULT_ORDER = ('cdr_base', 'fico_ref', 'fico_scale', 'ltv_ref', 'age_peak', 'age_decline',
                 'age_span', 'age_floor', 'io_shock', 'io_shock_m', 'cdr_cap')

# Standard severity: linear in LTV, clipped
SEVERITY = dict(sev_a=0.10, sev_b=0.6, sev_pivot=0.5, sev_min=0.10, sev_max=0.60)
SEVERITY_ORDER = ('sev_a', 'sev_b', 'sev_pivot', 'sev_min', 'sev_max')

# Deal: A1, A2 floating; M, B fixed; overcollateralisation; reserve; triggers; clean-up call.
# The residual (equity) tranche is not modelled (owner's decision).
TR_NAMES = ('A1', 'A2', 'M', 'B')
TR_SHARE = (0.40, 0.35, 0.10, 0.07)          # of the cut-off pool balance; OC = 8%
TR_FLOAT = (1, 1, 0, 0)
TR_GROUP = (0, 0, 1, 2)                     # pro-rata groups: A1 and A2 share, sequential within
TR_COUPON = (0.0040, 0.0060, 0.0550, 0.0700)  # margin over the index for floaters, else fixed
TR_DSPREAD = (0.0060, 0.0080, 0.0150, 0.0250) # discount spread for valuation
TRUSTEE_FEE = 0.0005           # p.a. of the pool balance, senior
RESERVE_PCT = 0.005            # reserve funded at closing and its target, of the cut-off pool
OC_TARGET_PCT = 0.08           # of the cut-off pool before step-down or after a trigger
OC_STEP_PCT = 0.16             # of the current pool after step-down
OC_FLOOR_PCT = 0.005           # of the cut-off pool
STEPDOWN = 36
CUMLOSS_LIMIT = (0.010, 0.020, 0.030)  # before month 60, before 120, after (of cut-off pool)
OC_TRIGGER = 1.03              # pool / notes at the previous close below this fails the trigger
CALL_PCT = 0.10                # clean-up call when the pool falls below 10% of the cut-off pool
DEAL = dict(tr_names=TR_NAMES, tr_share=TR_SHARE, tr_float=TR_FLOAT, tr_group=TR_GROUP,
            tr_coupon=TR_COUPON, tr_dspread=TR_DSPREAD,
            trustee_fee=TRUSTEE_FEE, reserve_pct=RESERVE_PCT, oc_target_pct=OC_TARGET_PCT,
            oc_step_pct=OC_STEP_PCT, oc_floor_pct=OC_FLOOR_PCT, stepdown=STEPDOWN,
            cumloss_limit=CUMLOSS_LIMIT, oc_trigger=OC_TRIGGER, call_pct=CALL_PCT)
