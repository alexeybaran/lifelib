"""Bermuda EBS scenario-based approach: the nine prescribed interest-rate paths, as framework
data plugged into the core's generic ``scenariolib.shifted`` (moved out of the core in X-INT).

BMA rules para 28(7)(a)-(i), checked against the BMA template (S5, 6 May 2026) ReadMe and
sheets Scen_1..Scen_8 (X-MKT): (name, time profile, shifts at anchor tenors 1y / 10y / 30y).
'ramp': linear from 0 at year 0 to full at year 10, constant after; 'hump': linear to full at
year 5, back to 0 at year 10.  Shifts are added to the annually compounded spot rate, linear
in calendar time and in tenor between anchors; the 30y shift beyond 30y; the 1y shift below
1y [unverified: the template has no tenor below 1y].  Every currency is shifted at once
(owner's decision for EBS); spreads are not shifted.
"""
import numpy as np

from almcore.portfoliolib.strategy import RuleStrategy
from almcore.scenariolib import shifted

SBA_ANCHORS = (1.0, 10.0, 30.0)
SBA_SCENARIOS = (
    ('a_base', 'ramp', (0.0, 0.0, 0.0)),
    ('b_down', 'ramp', (-0.015, -0.015, -0.015)),
    ('c_up', 'ramp', (0.015, 0.015, 0.015)),
    ('d_down_up', 'hump', (-0.015, -0.015, -0.015)),
    ('e_up_down', 'hump', (0.015, 0.015, 0.015)),
    ('f_down_pos_twist', 'ramp', (-0.015, -0.010, -0.005)),
    ('g_down_neg_twist', 'ramp', (-0.005, -0.010, -0.015)),
    ('h_up_pos_twist', 'ramp', (0.005, 0.010, 0.015)),
    ('i_up_neg_twist', 'ramp', (0.015, 0.010, 0.005)),
)
SBA_GRADE_YEARS = 10.0


def time_profile(kind, years, grade=SBA_GRADE_YEARS):
    x = np.minimum(np.asarray(years, dtype=float) / grade, 1.0)
    if kind == 'ramp':
        return x
    if kind == 'hump':
        return np.where(x <= 0.5, 2.0 * x, 2.0 * (1.0 - x))
    raise ValueError(kind)


def shift(k, years, tau_years):
    """Additive shift to the annually compounded spot rate of path k, [months, tenors]."""
    _, kind, anchors = SBA_SCENARIOS[k]
    return time_profile(kind, years)[:, None] * np.interp(tau_years, SBA_ANCHORS, anchors)[None, :]


def paths(base, s, v, horizon, **kw):
    """The nine SBA paths from the market observed at node v of path s (kw: roles, fx,
    spread_view of ``shifted``)."""
    return shifted(base, s, v, horizon, shift, len(SBA_SCENARIOS), compounding='annual',
                   names=[n for n, _, _ in SBA_SCENARIOS], **kw)


def register(views, first_id, base_id, v, horizon):
    """Register the nine SBA paths from (path ``base_id``, node ``v``) as path ids
    first_id .. first_id + 8 of a core model (``build_model(views_=views)``): the framework
    supplies data; the core's generic shifted-set mechanism generates the paths."""
    from model import views as V
    return V.shifted_views(views, first_id, base_id, v, horizon, shift, len(SBA_SCENARIOS),
                           compounding='annual')


# ------------------------------------------------------------------ the inner strategy

# BMA rules para 28(34): the predetermined strategy of an SBA projection sells (a) to meet a
# cash shortfall and (b) where required to keep the allocation within its limits -- the core's
# rule (``almcore.mandate.rules``: shortfall sales, rebalancing sales).  The LLSBA template's
# sale-order codes name the core's sale modes: "1" a fixed priority, "P" pro rata.
LLSBA_SALE_CODES = {'1': 'priority', 'P': 'pro_rata'}


class LLSBAStrategy(RuleStrategy):
    """Kind 'llsba': the core's rule, its sale mode given by the LLSBA code (parameter
    ``llsba_code``, '1' or 'P')."""
    kind = 'llsba'

    def __init__(self, params=None):
        params = dict(params or {})
        code = params.pop('llsba_code', '1')
        if code not in LLSBA_SALE_CODES:
            raise ValueError(f'LLSBA sale code must be one of {tuple(LLSBA_SALE_CODES)}')
        params['sale_mode'] = LLSBA_SALE_CODES[code]
        super().__init__(params)


STRATEGIES = {'llsba': LLSBAStrategy}     # build_model(strategies=STRATEGIES)
