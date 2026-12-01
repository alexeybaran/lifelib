"""Inputs of the X-SBA slice: parameters, prescribed path specification, bond book, liability shape.

Everything here is data or a pure function of the parameters (seeded), shared by the modelx
model (``sbamodel``) and the independent oracle (``oracle``).  Rule-specific numbers (number of
paths, shift sizes, grading period, cost, buffer) are parameters, not regulatory claims.
"""
import numpy as np

PARAMS = dict(
    T=600,                    # inner months u = 1..T
    n_bonds=5000,             # book size (instruments)
    seed=20261201,
    total_face=5.0e9,         # face available in the book, all bonds together
    mat_min=6, mat_max=480,   # book maturities, months from t0 (uniform)
    cpn_min=0.02, cpn_max=0.07,
    spr_min=0.004, spr_max=0.025,
    default_cost_ratio=0.2,   # expected-loss haircut rate = ratio * spread, on receipts
    reinv_term=120,           # bucket: a par bond issued in month u, this many months
    reinv_spread=0.010,
    # base forward curve, continuously compounded: f0(tau) = f_short + (f_long - f_short) * (1 - exp(-tau / f_lambda))
    f_short=0.035, f_long=0.050, f_lambda=8.0,
    grade_years=10.0,         # shifts graded over this many years
    rate_floor=-0.005,
    borrow_spread=0.0,        # cash below zero accrues at path rate + this
    liab_to_book=0.80,        # liability scale: PV at 4.5% / book face * 0.9
    liab_beta=3.0,            # path dependence of liability outflows on the rate difference
    cost=0.002,               # proportional transaction cost (sales receive (1-c)V, buys pay (1+c)V)
    buffer=0.0,               # certified: cash target (funding-independent)
    band=0.0,                 # certified: invest surplus only above buffer + band (band > 0 breaks dominance)
    lot=0.0,                  # lot size in face units (0 = no lots)
)

# The nine prescribed paths: (name, amplitude, shape).  Shapes on tau in years, G = grade_years:
#   level : min(tau/G, 1)
#   hump  : rises to 1 at G/2, back to 0 at G, 0 after
#   twist : 2 * min(tau/G, 1) - 1   (short end -amp, long end +amp)
#   swing : rises to 1 at G/2, falls to -1 at G, -1 after
SHIFTS = (
    ('base', 0.0, 'level'),
    ('down', -0.015, 'level'),
    ('up', 0.015, 'level'),
    ('down_up', -0.015, 'hump'),
    ('up_down', 0.015, 'hump'),
    ('steepen', 0.010, 'twist'),
    ('flatten', -0.010, 'twist'),
    ('down_swing', -0.015, 'swing'),
    ('up_swing', 0.015, 'swing'),
)


def shape_value(shape, tau, G):
    x = np.minimum(np.asarray(tau, dtype=float) / G, 1.0)
    if shape == 'level':
        return x
    if shape == 'hump':
        return np.where(x <= 0.5, 2.0 * x, 2.0 * (1.0 - x))
    if shape == 'twist':
        return 2.0 * x - 1.0
    if shape == 'swing':
        return np.where(x <= 0.5, 2.0 * x, 1.0 - 4.0 * (x - 0.5))
    raise ValueError(shape)


def short_rate(p, k, horizon):
    """Monthly short rate r[u], u = 0..horizon (r[0] unused, set to r[1])."""
    name, amp, shape = SHIFTS[k]
    u = np.arange(horizon + 1, dtype=float)
    tau = np.maximum(u - 0.5, 0.5) / 12.0
    f0 = p['f_short'] + (p['f_long'] - p['f_short']) * (1.0 - np.exp(-tau / p['f_lambda']))
    return np.maximum(f0 + amp * shape_value(shape, tau, p['grade_years']), p['rate_floor'])


def book(p):
    """The bond book as plain arrays (one row per bond)."""
    rng = np.random.default_rng(p['seed'])
    n = p['n_bonds']
    maturity = rng.integers(p['mat_min'], p['mat_max'] + 1, size=n)
    coupon = np.round(rng.uniform(p['cpn_min'], p['cpn_max'], size=n), 4)
    spread = rng.uniform(p['spr_min'], p['spr_max'], size=n)
    w = rng.uniform(0.5, 1.5, size=n)
    q_avail = w / w.sum() * p['total_face']
    alloc_order = rng.permutation(n)           # certified opening: assets taken in this order
    return dict(maturity=maturity, coupon=coupon, spread=spread, q_avail=q_avail,
                alloc_order=alloc_order)


def liab_shape(T):
    """Funding-independent base liability outflow shape, u = 0..T (0 at u = 0)."""
    u = np.arange(T + 1, dtype=float)
    s = np.exp(-u / 250.0) + 0.5 * np.exp(-((u - 200.0) / 40.0) ** 2)
    s[0] = 0.0
    return s


def liab_scale(p):
    T = p['T']
    s = liab_shape(T)
    u = np.arange(T + 1, dtype=float)
    pv = float((s * np.exp(-0.045 * u / 12.0)).sum())
    return p['liab_to_book'] * 0.9 * p['total_face'] / pv
