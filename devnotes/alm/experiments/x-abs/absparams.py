"""Constants of the X-ABS loan, market and deal model (one place; every representation reads them).

Months are absolute: month 0 is the cut-off date (the pool's state is given there); flows fall
in months 1..360. Rates are annual decimals; continuously compounded zero rates for curves.
"""
N_MONTHS = 360                 # last projected month
NW = N_MONTHS + 1              # length of a month row, months 0..360
LAG = 6                        # recovery lag in months (pool constant)
VDATES = tuple(12 * d for d in range(30))   # 30 annual valuation dates (close of month v)
N_DATES = len(VDATES)
KR_YEARS = (2.0, 5.0, 10.0, 20.0, 30.0)     # owner's five key rates, continuous compounding
N_KR = len(KR_YEARS)
BP = 1.0e-4
N_SHOCK = N_KR + 1             # risk columns: 5 key rates + 1 discount-spread bump
VIEWS_PER_DATE = 1 + N_KR      # base and the five key rates need their own loan runs
VIEWS_PER_PATH = 1 + N_DATES * VIEWS_PER_DATE   # local view 0 = the path itself (actual)
NSTATE = 3 + LAG               # per-loan state at a date: balance, rate, cumulative incentive, pending defaults

# Market (one-factor Hull-White on a monthly grid)
HW_A = 0.05
HW_SIGMA = 0.010
TENORS = 480                   # tenor grid 0..480 months (a 10-year rate 360 months out)
MR_TENOR = 120                 # mortgage market rate = 10-year zero rate + spread
MR_SPREAD = 0.015

# Prepayment: turnover with seasoning ramp + refinancing S-curve with burnout
TURNOVER = 0.06
RAMP = 30.0
REFI_MAX = 0.35
REFI_MID = 0.0075
REFI_SLOPE = 0.002
BURN = 0.03
CPR_CAP = 0.95

# Default: annual hazard by attributes and age; severity by LTV
CDR_BASE = 0.006
FICO_REF = 700.0
FICO_SCALE = 60.0
LTV_REF = 0.8
IO_SHOCK = 1.5                 # hazard multiplier in the 12 months after an IO period ends
IO_SHOCK_MONTHS = 12
SEV_A = 0.10
SEV_B = 0.6
SEV_MIN = 0.10
SEV_MAX = 0.60

# Deal: A1, A2 floating; M, B fixed; overcollateralisation; reserve; triggers; clean-up call
N_TR = 4
TR_NAMES = ('A1', 'A2', 'M', 'B')
TR_SHARE = (0.40, 0.35, 0.10, 0.07)          # of the cut-off pool balance; OC = 8%
TR_FLOAT = (1, 1, 0, 0)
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
