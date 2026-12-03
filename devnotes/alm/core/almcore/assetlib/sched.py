"""Schedule layer: BondPortfolio (lifelib-assets) as the date engine for every leg.

Accrual periods, payment dates and accrual fractions of fixed and floating legs come from
BondPortfolio's ``Legs`` arrays: each leg's schedule is written as one ``FixedRate`` row of a
``bonds.csv`` (face 1, the leg's coupon rate, or 0 for a floating leg) and the model generates
the coupons with its QuantLib-faithful calendars, Backward rule, business-day conventions and
day counters.  What a floating leg needs on top (fixing date, index value and end dates, index
year fraction, payment lag) is computed here with BondPortfolio's own ``Dates.advance`` and
``Dates.year_fraction`` Cells, so every date in a leg book comes from one calendar engine.

BondPortfolio is used read-only from a public clone (``BP_MODEL`` env var or
``~/src/lifelib-assets/bond_portfolio/BondPortfolio``).  One model instance per process; each
call to :func:`legs` writes a CSV directory and re-reads ``Legs`` (live modelx invalidates on
``input_path`` assignment).
"""
import os
import pickle
import tempfile

import numpy as np

_MODEL = None
_DIR = None
CACHE_FILE = os.environ.get("ALMCORE_SCHED_CACHE",
                            os.path.join(os.path.expanduser(os.environ.get("ALM_BUILD", "~/alm_build/core1")),
                                         "sched_cache.pkl"))
# the cache is versioned by this module's source: a schedule generator change invalidates it
# and by the external BondPortfolio model's files (eighth check m-8)
_h = __import__("hashlib").sha1()
with open(__file__.replace(".pyc", ".py"), "rb") as _f:
    _h.update(_f.read())
_bp = os.environ.get("BP_MODEL", os.path.expanduser("~/src/lifelib-assets/bond_portfolio/BondPortfolio"))
if os.path.isdir(_bp):
    for _dp, _dn, _fn in sorted(os.walk(_bp)):
        _dn.sort()
        if "__pycache__" in _dp:
            continue
        for _n in sorted(_fn):
            _h.update(_n.encode())
            with open(os.path.join(_dp, _n), "rb") as _f:
                _h.update(_f.read())
VERSION = _h.hexdigest()[:12]
CACHE = {}
if os.path.exists(CACHE_FILE):
    try:
        with open(CACHE_FILE, "rb") as _f:
            _d = pickle.load(_f)
        CACHE = _d["data"] if isinstance(_d, dict) and _d.get("version") == VERSION else {}
    except Exception:          # a stale or partial cache is rebuilt
        CACHE = {}
STATS = {"bp_calls": 0, "bp_schedules": 0}


def save_cache():
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    tmp = CACHE_FILE + ".tmp"
    with open(tmp, "wb") as f:
        pickle.dump({"version": VERSION, "data": CACHE}, f)
    os.replace(tmp, CACHE_FILE)

BONDS_COLS = ("bond_key,bond_type,face_amount,settlement_days,calendar,issue_date,redemption,"
              "spread_id,effective_date,termination_date,tenor,convention,termination_convention,"
              "rule,end_of_month,first_date,next_to_last_date,coupon_rate,accrual_day_counter,"
              "first_period_day_counter,payment_convention,payment_calendar,maturity_date,"
              "yield_day_counter,yield_compounding,yield_frequency")


def model():
    global _MODEL, _DIR
    if _MODEL is None:
        import modelx as mx
        path = os.environ.get("BP_MODEL", os.path.expanduser(
            "~/src/lifelib-assets/bond_portfolio/BondPortfolio"))
        _MODEL = mx.read_model(path)
        _DIR = tempfile.mkdtemp(prefix="xderiv_bp_")
        with open(os.path.join(_DIR, "valuation_dates.csv"), "w") as f:
            f.write("t,val_date\n0,2025-01-02\n")
        with open(os.path.join(_DIR, "curve_params.csv"), "w") as f:
            f.write("scen_id,t,curve_type,day_counter,compounding,frequency,extrapolate,flat_rate,"
                    "spread_compounding,spread_frequency\n"
                    "1,0,FlatForward,Actual365Fixed,Continuous,Annual,0,0.03,,\n")
    return _MODEL


def iso(serial):
    import datetime
    return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(serial))).isoformat()


def serial(y, m, d):
    import datetime
    return (datetime.date(y, m, d) - datetime.date(1899, 12, 30)).days


def code(kind, name):
    m = model()
    return {"cal": m.Data.calendar_code, "dc": m.Data.daycounter_code,
            "bdc": m.Data.bdc_code}[kind](name)


def advance(cal, d, n, unit, conv="Following", eom=False):
    m = model()
    u = {"D": m.TU_DAYS, "W": m.TU_WEEKS, "M": m.TU_MONTHS, "Y": m.TU_YEARS}[unit]
    return int(m.Dates.advance(code("cal", cal), int(d), int(n), u, code("bdc", conv), int(eom)))


def adjust(cal, d, conv):
    m = model()
    return int(m.Dates.adjust(code("cal", cal), int(d), code("bdc", conv)))


def year_fraction(dc, d1, d2):
    return float(model().Dates.year_fraction(code("dc", dc), int(d1), int(d2), 0, 0))


def _spec_key(s):
    return tuple(sorted((k, v) for k, v in s.items()))


def legs(specs):
    """Schedules of ``specs`` from the cache, generating the missing ones in one call."""
    sc = CACHE.setdefault("legs", {})
    keys = [_spec_key(s) for s in specs]
    miss = []
    seen = set()
    for k, s in zip(keys, specs):
        if k not in sc and k not in seen:
            miss.append(s)
            seen.add(k)
    if miss:
        for k, r in zip([_spec_key(s) for s in miss], _legs_bp(miss)):
            sc[k] = r
    return [sc[k] for k in keys]


def _legs_bp(specs):
    """Coupon schedules of many legs in one BondPortfolio call.

    ``specs``: list of dicts with effective, termination (serials), tenor ('3M', '6M', '1Y'),
    calendar, convention, termination_convention, eom, dc (accrual day counter),
    payment_convention, payment_calendar (optional), rate (coupon rate, 0 for floating).
    Returns a list (one per spec) of dicts of arrays: acc_start, acc_end, pay, accrual, amount
    (coupon amount per unit of notional), and 'redemption' (date of the redemption flow)."""
    m = model()
    rows = [BONDS_COLS]
    for k, s in enumerate(specs):
        rows.append(",".join(str(x) for x in (
            f"L{k}", "FixedRate", 1, 0, s["calendar"], iso(s["effective"]), 100, "",
            iso(s["effective"]), iso(s["termination"]), s["tenor"], s["convention"],
            s.get("termination_convention", s["convention"]), "Backward", int(s.get("eom", 0)),
            "", "", repr(float(s.get("rate", 0.0))), s["dc"], "",
            s.get("payment_convention", s["convention"]), s.get("payment_calendar", ""),
            "", "", "", "")))
    with open(os.path.join(_DIR, "bonds.csv"), "w") as f:
        f.write("\n".join(rows) + "\n")
    m.Data.input_path = _DIR
    STATS["bp_calls"] += 1
    STATS["bp_schedules"] += len(specs)
    L = m.Legs.leg_columns()
    lo = np.asarray(L["cf_lo"])
    out = []
    for k in range(len(specs)):
        sl = slice(lo[k], lo[k + 1])
        kind = np.asarray(L["cf_kind"][sl])
        cpn = kind == m.CF_COUPON
        red = np.asarray(L["cf_date"][sl])[kind == m.CF_REDEMPTION]
        out.append({
            "acc_start": np.asarray(L["cf_acc_start"][sl])[cpn].astype(np.int64),
            "acc_end": np.asarray(L["cf_acc_end"][sl])[cpn].astype(np.int64),
            "ref_start": np.asarray(L["cf_ref_start"][sl])[cpn].astype(np.int64),
            "ref_end": np.asarray(L["cf_ref_end"][sl])[cpn].astype(np.int64),
            "pay": np.asarray(L["cf_date"][sl])[cpn].astype(np.int64),
            "accrual": np.asarray(L["cf_accrual_period"][sl])[cpn].astype(float),
            "amount": np.asarray(L["cf_amount"][sl])[cpn].astype(float),
            "redemption": int(red[-1]) if len(red) else None,
        })
    return out


def is_business_day(cal, d):
    bd = CACHE.setdefault("bday", {})
    k = (cal, int(d))
    if k not in bd:
        m = model()
        bd[k] = bool(m.Dates.is_business_day(code("cal", cal), int(d)))
    return bd[k]


def joint_advance(cals, d, n):
    """Advance n business days on the joint calendar (holiday in any calendar is a holiday)."""
    d = int(d)
    step = 1 if n > 0 else -1
    while n != 0:
        d += step
        while not all(is_business_day(c, d) for c in cals):
            d += step
        n -= step
    return d
