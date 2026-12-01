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
    default_cost_ratio=0.2,   # D&D cost rate = ratio * spread (annual, continuous); survival
                              # factor exp(-rate * years) applies to receipts AND sale values,
                              # from t0 for the book, from purchase for reinvestments; not to
                              # the t0 market value or to purchase prices
    reinv_terms=(36, 120, 240),   # reinvestment tenor buckets (par bonds issued each month)
    reinv_default=1,          # surplus goes to this tenor bucket (index into reinv_terms)
    reinv_spread=0.010,
    # t0 forward curve, continuously compounded: f0(tau) = f_short + (f_long - f_short) * (1 - exp(-tau / f_lambda))
    f_short=0.035, f_long=0.050, f_lambda=8.0,
    grade_years=10.0,         # shifts reach full size here (or half-way and back), flat after
    borrow_spread=0.0,        # negative cash (intra-period with step > 1, or a failed trial)
    liab_to_book=0.80,        # liability scale: PV at 4.5% / book face * 0.9
    liab_beta=3.0,            # path dependence of liability outflows on the short-rate difference
    cost=0.002,               # proportional transaction cost (sales receive (1-c)V, buys pay (1+c)V)
    buffer=0.0,               # certified: cash target (funding-independent)
    band=0.0,                 # certified: invest surplus only above buffer + band
    lot=0.0,                  # lot size in face units (0 = no lots)
    step=1,                   # trade/test frequency in months: 1 monthly, 12 annual
    rebal_band=0.0,           # duration rebalancing: 0 off; else |D_p - dur_target| <= band (years)
    dur_target=9.0,           # target portfolio duration (years) for rebalancing
    rebal_every=12,           # rebalancing check frequency (months)
)

# The nine prescribed paths (R1 S2, S1 para 28(7)-(8), template ReadMe): additive shifts to
# the forward-implied future SPOT curves.  Each entry: (name, time profile, anchor shifts at
# tenors 1y / 10y / 30y).  Time profile 'ramp': linear from 0 at year 0 to full at year G and
# flat after; 'hump': full at G/2, back to 0 at G, 0 after.  Tenor: linear between anchors,
# the 1y shift below 1y, the 30y shift beyond 30y, no floor.  (b)-(f) follow R1; the anchor
# triples of (g)-(i) are PLACEHOLDER parameters [unverified].
ANCHOR_TENORS = (1.0, 10.0, 30.0)
SHIFTS = (
    ('a_base', 'ramp', (0.0, 0.0, 0.0)),
    ('b_down', 'ramp', (-0.015, -0.015, -0.015)),
    ('c_up', 'ramp', (0.015, 0.015, 0.015)),
    ('d_down_back', 'hump', (-0.015, -0.015, -0.015)),
    ('e_up_back', 'hump', (0.015, 0.015, 0.015)),
    ('f_twist', 'ramp', (-0.015, -0.010, -0.005)),
    ('g_twist', 'ramp', (0.015, 0.010, 0.005)),      # placeholder
    ('h_twist', 'ramp', (-0.005, -0.010, -0.015)),   # placeholder
    ('i_twist', 'ramp', (0.005, 0.010, 0.015)),      # placeholder
)


def time_profile(kind, years, G):
    x = np.minimum(np.asarray(years, dtype=float) / G, 1.0)
    if kind == 'ramp':
        return x
    if kind == 'hump':
        return np.where(x <= 0.5, 2.0 * x, 2.0 * (1.0 - x))
    raise ValueError(kind)


def tenor_shift(anchors, tau_years):
    return np.interp(tau_years, ANCHOR_TENORS, anchors)   # flat outside [1y, 30y]


def log_p0(p, horizon):
    """-ln P(0, m) for m = 0..horizon months on the t0 forward curve (exact integral)."""
    m = np.arange(horizon + 1, dtype=float)
    tau = m / 12.0
    a, b, lam = p['f_short'], p['f_long'], p['f_lambda']
    return a * tau + (b - a) * (tau - lam * (1.0 - np.exp(-tau / lam)))


def discount_matrix(p, k, horizon):
    """D[u, m] = discount factor from month u to month m > u on the path-k spot curve observed
    at u (forward-implied from t0, plus the path's additive spot shift); 0 for m <= u.
    Rows u = 0..T, columns m = 0..horizon."""
    T = p['T']
    _, kind, anchors = SHIFTS[k]
    L0 = log_p0(p, horizon)
    u = np.arange(T + 1)[:, None]
    m = np.arange(horizon + 1)[None, :]
    tau_m = m - u
    tau_y = np.maximum(tau_m, 1) / 12.0
    shift = time_profile(kind, u / 12.0, p['grade_years']) * tenor_shift(anchors, tau_y)
    logd = -(L0[m] - L0[u]) - shift * tau_y
    return np.where(tau_m > 0, np.exp(logd), 0.0)


def short_rate(p, k, horizon):
    """r[u]: the one-month spot rate observed at u - 1 (accrues cash over month u); r[0] = r[1]."""
    D = discount_matrix(p, k, horizon + 1)
    u = np.arange(horizon + 1)
    r = np.empty(horizon + 1)
    r[1:] = -12.0 * np.log(D[u[:-1], u[1:]])
    r[0] = r[1]
    return r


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
