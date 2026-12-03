"""Prepared leg books: contracts -> legs (CSR flows per unit of notional) -> packages.

Every instrument is a *package* of signed legs; a leg is a list of dated flows in one currency
discounted on one curve role.  A contract is a dict; ``prepare(contracts, conv)`` turns a list
of them into one immutable book (one BondPortfolio call for all schedules).

Families (``type``):

* ``BOND``  fixed-rate bond: one FIXED leg (BondPortfolio coupon amounts + redemption).
* ``FRN``   floating-rate note: one leg of FLOAT coupons + the redemption (FIXED).
* ``IRS``   fixed vs floating swap, ``payer`` = pays fixed: two legs.
* ``FXFWD`` FX forward: two legs of one FIXED flow each (receive ``rec_ccy``, pay ``pay_ccy``).
* ``FXSWAP`` near + far exchange: two legs of two FIXED flows each.
* ``XCCY``  constant-notional cross-currency basis swap: two FLOAT legs, each with its two
  notional exchanges (FIXED flows) on QuantLib's dates (earliest accrual start and latest
  accrual end of the two legs, adjusted on the leg's calendar and convention).
* ``PKG``   an asset-level hedge: ``parts`` = [(contract, ratio), ...] traded as one unit.

Package attributes: ``netting_set`` (-1: none), ``csa`` (currency of the CSA), and per leg
``deriv`` (True: the leg is a derivative leg and its value is collateralised in the netting
set; False: a cash instrument such as the hedged bond).
"""
import numpy as np

from . import legkern, sched
from ..scenariolib.schema import month_of_date

FIXED, FLOAT = 0, 1


class Conventions:
    """What a book needs to be *prepared* (contract terms -> dated flows), independent of any
    scenario set: the index definitions (fixing and coupon conventions) and the base date that
    defines model months.  Curve roles, currencies, indices and netting sets are stored on the
    book as **names** (owner's decision, 2026-12-02) and resolved to the integers a kernel uses
    only when the book is attached to a scenario set (``attach``)."""

    def __init__(self, indices, base_date):
        self.indices = tuple(indices)
        self.index_names = tuple(ix.name for ix in indices)
        self.base_date = int(base_date)
        self._months = {}

    def index(self, name):
        try:
            return self.indices[self.index_names.index(name)]
        except ValueError:
            raise KeyError(f'index {name!r} is not defined (defined: {self.index_names})') from None

    def month(self, serial):
        m = self._months.get(int(serial))
        if m is None:
            m = self._months[int(serial)] = month_of_date(self.base_date, int(serial))
        return m


class _Names:
    """Local name tables of a book being prepared: name -> local code, in first-seen order."""

    def __init__(self):
        self.t = {k: {} for k in NAME_KINDS}

    def code(self, kind, name):
        if name is None:
            return -1
        d = self.t[kind]
        if name not in d:
            d[name] = len(d)
        return d[name]

    def tables(self):
        return {k: tuple(d) for k, d in self.t.items()}


NAME_KINDS = ('ccy', 'curve', 'index', 'netting')


class _Memo:
    """Date arithmetic memo, shared with the schedule cache (sched.CACHE) so that repeated
    preparation (cohort templates, reruns) does not call BondPortfolio again."""

    def __init__(self):
        self.adv = sched.CACHE.setdefault("adv", {})
        self.yf = sched.CACHE.setdefault("yf", {})

    def advance(self, cal, d, n, unit, conv="Following", eom=False):
        k = (cal, int(d), int(n), unit, conv, bool(eom))
        if k not in self.adv:
            self.adv[k] = sched.advance(cal, d, n, unit, conv, eom)
        return self.adv[k]

    def year_fraction(self, dc, d1, d2):
        k = (dc, int(d1), int(d2))
        if k not in self.yf:
            self.yf[k] = sched.year_fraction(dc, d1, d2)
        return self.yf[k]


def _spec(c, tenor, dc, rate=0.0, cal=None):
    return dict(effective=c["effective"], termination=c["termination"], tenor=tenor,
                calendar=cal or c["cal"], convention=c.get("bdc", "ModifiedFollowing"),
                termination_convention=c.get("bdc", "ModifiedFollowing"), eom=c.get("eom", 0),
                dc=dc, payment_convention=c.get("bdc", "ModifiedFollowing"), rate=rate)


_LB = None      # the Conventions of the book being prepared (set by prepare, under _PREP)
_NM = None      # its local name tables
import threading as _threading  # noqa: E402
_PREP = _threading.RLock()      # prepare() is serialised: _LB / _NM and the schedule cache


def _leg(ccy, disc, flows, index=None, zs=0.0, deriv=True):
    ix = -1 if index is None else _NM.code('index', _LB.index(index).name)
    proj = -1 if index is None else _NM.code('curve', _LB.index(index).role)
    return dict(ccy=_NM.code('ccy', ccy), disc=_NM.code('curve', disc), proj=proj, index=ix,
                zs=zs, deriv=deriv, flows=flows)


def _fixed_flow(pay, amt, nom=0.0, acc=0.0):  # (kind, date, amount, nominal, accrual, ...)
    """A FIXED flow; a fixed *coupon* also keeps its signed nominal and accrual fraction so
    that ``reprice`` can set its rate without regenerating the schedule."""
    return (FIXED, int(pay), float(amt), float(nom), float(acc), 0.0, 0.0, 0, 0, 0, 0.0)


def _float_flows(sc, idx_name, nom, spread, gear, memo, lag=0, pay_cal=None, pay_bdc=None,
                 par_coupons=True):
    """FLOAT flows of one schedule: QuantLib IborCoupon dates (fixing = accrual start minus
    fixing days on the index calendar; index value date; end date = index maturity for
    indexed coupons, or the par-coupon end for at-par coupons)."""
    ix = _LB.index(idx_name)
    cal, fd = ix.cal, ix.fixing_days
    out = []
    for k in range(len(sc["pay"])):
        a0, a1 = int(sc["acc_start"][k]), int(sc["acc_end"][k])
        fix = memo.advance(cal, a0, -fd, "D")
        fs = memo.advance(cal, fix, fd, "D")
        if par_coupons:
            nf = memo.advance(cal, a1, -fd, "D")
            fe = max(memo.advance(cal, nf, fd, "D"), fs + 1)
        else:
            fe = memo.advance(cal, fs, ix.months, "M", ix.bdc, ix.eom)
        pay = int(sc["pay"][k]) if lag == 0 else memo.advance(pay_cal, a1, lag, "D", pay_bdc)
        out.append((FLOAT, pay, 0.0, float(nom), float(sc["accrual"][k]), float(gear),
                    float(spread), fix, fs, fe, memo.year_fraction(ix.dc, fs, fe)))
    return out


def _specs(c):
    t = c["type"]
    if t == "BOND":
        return [_spec(c, c["tenor"], c["dc"], c["coupon"])]
    if t == "FRN":
        return [_spec(c, c["tenor"], c["dc"])]
    if t == "IRS":
        return [_spec(c, c["fixed_tenor"], c["fixed_dc"], c["fixed_rate"]),
                _spec(c, c["float_tenor"], c["float_dc"])]
    if t == "XCCY":
        return [_spec(c["rec"], c["rec"]["tenor"], _LB.index(c["rec"]["index"]).dc),
                _spec(c["pay"], c["pay"]["tenor"], _LB.index(c["pay"]["index"]).dc)]
    if t == "PKG":
        return [s for part, _ in c["parts"] for s in _specs(part)]
    return []


def _legs(c, scs, memo):
    """Legs of contract c from its schedules (consumed in _specs order)."""
    t = c["type"]
    if t == "BOND":
        sc = scs.pop(0)
        fl = [_fixed_flow(p, a, 1.0, f) for p, a, f in zip(sc["pay"], sc["amount"], sc["accrual"])]
        fl.append(_fixed_flow(sc["redemption"], 1.0))
        return [_leg(c["ccy"], c["disc"], fl, zs=c.get("zs", 0.0), deriv=False)]
    if t == "FRN":
        sc = scs.pop(0)
        ix = c["index"]
        fl = _float_flows(sc, ix, 1.0, c["spread"], c.get("gear", 1.0), memo,
                          par_coupons=c.get("par_coupons", True))
        fl.append(_fixed_flow(sc["redemption"], 1.0))
        return [_leg(c["ccy"], c["disc"], fl, index=ix, zs=c.get("zs", 0.0), deriv=False)]
    if t == "IRS":
        sf, sv = scs.pop(0), scs.pop(0)
        s = -1.0 if c["payer"] else 1.0
        lag = c.get("payment_lag", 0)
        if lag == 0:
            ff = [_fixed_flow(p, s * a, s, f) for p, a, f in zip(sf["pay"], sf["amount"], sf["accrual"])]
        else:
            ff = [_fixed_flow(memo.advance(c["cal"], e, lag, "D", c.get("bdc", "ModifiedFollowing")), s * a, s, f)
                  for e, a, f in zip(sf["acc_end"], sf["amount"], sf["accrual"])]
        ix = c["index"]
        vf = _float_flows(sv, ix, -s, c.get("spread", 0.0), 1.0, memo, lag=lag,
                          pay_cal=c["cal"], pay_bdc=c.get("bdc", "ModifiedFollowing"),
                          par_coupons=c.get("par_coupons", True))
        return [_leg(c["ccy"], c["disc"], ff),
                _leg(c["ccy"], c["disc"], vf, index=ix)]
    if t == "FXFWD":
        # par_leg='rec': the received amount is the 'rate' reprice sets (nominal 1, accrual 1)
        rp = 1.0 if c.get("par_leg") == "rec" else 0.0
        return [_leg(c["rec_ccy"], c["rec_disc"], [_fixed_flow(c["date"], c["rec_amt"], rp, rp)]),
                _leg(c["pay_ccy"], c["pay_disc"], [_fixed_flow(c["date"], -c["pay_amt"])])]
    if t == "FXSWAP":
        # near: receive near_ccy amount, pay the other; far: the reverse at the forward rate
        return [_leg(c["a_ccy"], c["a_disc"], [_fixed_flow(c["near"], c["a_near"]),
                                                _fixed_flow(c["far"], c["a_far"])]),
                _leg(c["b_ccy"], c["b_disc"], [_fixed_flow(c["near"], c["b_near"]),
                                                _fixed_flow(c["far"], c["b_far"])])]
    if t == "XCCY":
        sr, sp = scs.pop(0), scs.pop(0)
        start = min(int(sr["acc_start"][0]), int(sp["acc_start"][0]))
        end = max(int(sr["acc_end"][-1]), int(sp["acc_end"][-1]))
        legs = []
        for side, sc, sgn in (("rec", sr, 1.0), ("pay", sp, -1.0)):
            d = c[side]
            n = d["nominal"]
            bdc = d.get("bdc", "ModifiedFollowing")
            fl = [_fixed_flow(memo.advance(d["cal"], start, 0, "D", bdc), -sgn * n)]
            fl += _float_flows(sc, d["index"], sgn * n, d.get("spread", 0.0), 1.0, memo,
                               par_coupons=c.get("par_coupons", True))
            fl.append(_fixed_flow(memo.advance(d["cal"], end, 0, "D", bdc), sgn * n))
            fl.sort(key=lambda f: f[1])
            legs.append(_leg(d["ccy"], d["disc"], fl, index=d["index"]))
        return legs
    raise ValueError(t)


_FLOW_COLS = ("kind", "date", "amount", "nominal", "accrual_period", "gearing", "spread",
              "fixing_date", "index_start", "index_end", "index_tau")
_INT_COLS = {"kind", "date", "fixing_date", "index_start", "index_end"}
_CODE_COLS = (("lg_ccy", "ccy"), ("lg_disc", "curve"), ("lg_proj", "curve"),
              ("lg_index", "index"))


class LegBook:
    """One immutable prepared book: legs (CSR flows per unit notional, signed) and packages
    (CSR legs with fixed ratios).  A package is the tradable unit; its contract dict carries
    ``type`` (family), ``netting_set`` (a **name**, None: not collateralised), ``liq_rank``,
    ``label`` and optional attributes (``issuer``, ``rating``, ``sector``: names).

    **Names, not set codes.** ``lg_ccy``, ``lg_disc``, ``lg_proj``, ``lg_index`` and
    ``pk_netting`` are codes into the book's own name tables ``names[kind]`` (kinds ``ccy``,
    ``curve``, ``index``, ``netting``), never into a scenario set's order.  ``attach(book,
    info, csa)`` resolves them once to the integers a kernel uses and raises on a missing name.

    Arrays (``a``): ``cf_lo`` [nleg+1], ``lg_*`` [nleg], ``cf_*`` [nflow] (see legkern).
    Package arrays: ``pk_lo`` [npkg+1], ``pk_leg``, ``pk_ratio``; derived ``pk_deriv_ratio``
    / ``pk_cash_ratio``, ``pk_netting`` (local code, -1 none), ``pk_last_pay`` (serial),
    ``pk_family``, ``pk_ccy`` (local code of the currency of the first cash leg, else of the
    first leg), ``pk_origin`` [npkg, 2] (cohort, row) of the package where it was created: a
    stable id kept by ``take`` / ``concat`` / ``merge``; ``pk_cost`` value per unit paid when
    it was bought (reserved book-value column; NaN unknown).  Picklable."""

    def __init__(self, contracts, conv, names, legs, pk_lo, pk_leg, pk_ratio):
        nf = [len(L["flows"]) for L in legs]
        a = {"cf_lo": np.concatenate([[0], np.cumsum(nf)]).astype(np.int64)}
        for k, dt in (("ccy", np.int32), ("disc", np.int32), ("proj", np.int32),
                      ("index", np.int32), ("zs", float)):
            a["lg_" + k] = np.array([L[k] for L in legs], dtype=dt)
        lg_deriv = np.array([L["deriv"] for L in legs], dtype=bool)
        fl = [f for L in legs for f in L["flows"]]
        for k, name in enumerate(_FLOW_COLS):
            a["cf_" + name] = np.array([f[k] for f in fl],
                                       dtype=np.int32 if name in _INT_COLS else float)
        a["cf_month"] = np.array([conv.month(p) for p in a["cf_date"]], dtype=np.int32)
        self._from_arrays(contracts, conv, names, a, lg_deriv, pk_lo, pk_leg, pk_ratio)

    def _from_arrays(self, contracts, conv, names, a, lg_deriv, pk_lo, pk_leg, pk_ratio,
                     origin=None, cost=None):
        self.contracts = contracts
        self.conv = conv
        self.names = names
        self.lg_deriv = np.asarray(lg_deriv, dtype=bool)
        self.nleg = len(a["cf_lo"]) - 1
        self.npkg = len(pk_lo) - 1
        nf = np.diff(a["cf_lo"])
        self.a = a
        self.pk_lo = np.asarray(pk_lo, dtype=np.int64)
        self.pk_leg = np.asarray(pk_leg, dtype=np.int64)
        self.pk_ratio = np.asarray(pk_ratio, dtype=float)
        self.pk_deriv_ratio = self.pk_ratio * self.lg_deriv[self.pk_leg]
        self.pk_cash_ratio = self.pk_ratio * ~self.lg_deriv[self.pk_leg]
        nt = names["netting"]
        self.pk_netting = np.array([-1 if c.get("netting_set") is None else nt.index(c["netting_set"])
                                    for c in contracts], dtype=np.int64)
        self.pk_family = tuple(c.get("family", c["type"]) for c in contracts)
        self.pk_liq_rank = np.array([c.get("liq_rank", 50) for c in contracts], dtype=np.int64)
        self.leg_pkg = np.zeros(self.nleg, dtype=np.int64)
        pk_ccy = np.zeros(self.npkg, dtype=np.int64)
        for p in range(self.npkg):
            legs = self.pk_leg[self.pk_lo[p]:self.pk_lo[p + 1]]
            self.leg_pkg[legs] = p
            cash = [l for l in legs if not self.lg_deriv[l]]
            pk_ccy[p] = a["lg_ccy"][cash[0] if cash else legs[0]] if len(legs) else 0
        self.pk_ccy = pk_ccy
        self.pk_has_deriv = np.array([bool(self.lg_deriv[self.pk_leg[self.pk_lo[p]:self.pk_lo[p + 1]]].any())
                                      for p in range(self.npkg)], dtype=bool)
        last = np.zeros(self.nleg, dtype=np.int64)
        for l in range(self.nleg):
            if nf[l]:
                last[l] = a["cf_date"][a["cf_lo"][l]:a["cf_lo"][l + 1]].max()
        self.lg_last_pay = last
        self.pk_last_pay = np.array([last[self.pk_leg[self.pk_lo[p]:self.pk_lo[p + 1]]].max()
                                     if self.pk_lo[p + 1] > self.pk_lo[p] else 0
                                     for p in range(self.npkg)], dtype=np.int64)
        self.pk_origin = (np.column_stack([np.full(self.npkg, -1), np.arange(self.npkg)]).astype(np.int64)
                          if origin is None else np.asarray(origin, dtype=np.int64).reshape(self.npkg, 2))
        self.pk_cost = np.full(self.npkg, np.nan) if cost is None else np.asarray(cost, float)
        self._att = {}
        self._dview = None

    def __getstate__(self):
        return dict(contracts=self.contracts, conv=self.conv, names=self.names, a=self.a,
                    lg_deriv=self.lg_deriv, pk=(self.pk_lo, self.pk_leg, self.pk_ratio),
                    origin=self.pk_origin, cost=self.pk_cost)

    def __setstate__(self, d):
        self._from_arrays(d["contracts"], d["conv"], d["names"], d["a"], d["lg_deriv"], *d["pk"],
                          origin=d["origin"], cost=d["cost"])

    kind = 'legs'

    @property
    def pk_last_month(self):
        """Model month of each package's last payment (cached)."""
        x = self.__dict__.get('_last_month')
        if x is None:
            x = self.__dict__['_last_month'] = np.array(
                [self.conv.month(d) for d in self.pk_last_pay], dtype=np.int64)
        return x

    @property
    def nflows(self):
        return int(self.a["cf_lo"][-1])

    def leg_units(self, q):
        """Units of each leg held for package units q."""
        return np.bincount(self.pk_leg, weights=self.pk_ratio * np.repeat(q, np.diff(self.pk_lo)),
                           minlength=self.nleg)

    def live_flows(self, date):
        return int((self.a["cf_date"] > date).sum())

    def attr(self, name, default=None):
        """A contract attribute per package (e.g. 'issuer', 'rating', 'sector'), as a tuple."""
        return tuple(c.get(name, default) for c in self.contracts)

    def with_origin(self, cohort):
        """The same book with every package's origin set to (cohort, row) (a new cohort)."""
        b = LegBook.__new__(LegBook)
        b._from_arrays(self.contracts, self.conv, self.names, self.a, self.lg_deriv, self.pk_lo,
                       self.pk_leg, self.pk_ratio,
                       origin=np.column_stack([np.full(self.npkg, int(cohort)), np.arange(self.npkg)]),
                       cost=self.pk_cost)
        return b

    def with_cost(self, cost):
        b = LegBook.__new__(LegBook)
        b._from_arrays(self.contracts, self.conv, self.names, self.a, self.lg_deriv, self.pk_lo,
                       self.pk_leg, self.pk_ratio, origin=self.pk_origin, cost=cost)
        return b

    def deriv_view(self):
        """The book restricted to its derivative legs (same packages, same ratios): its package
        value is ``values(book).pvd`` at a fraction of the cost (selective valuation mode)."""
        if self._dview is None:
            legs = [int(l) for l in range(self.nleg) if self.lg_deriv[l]]
            self._dview = _sub_legs(self, legs)
        return self._dview


def _sub_legs(book, legs):
    """Packages of ``book`` keeping only the legs ``legs`` (sorted leg indices)."""
    a = book.a
    keep = np.zeros(book.nleg, dtype=bool)
    keep[legs] = True
    newidx = -np.ones(book.nleg, dtype=np.int64)
    newidx[legs] = np.arange(len(legs))
    pk_lo, pk_leg, pk_ratio = [0], [], []
    for p in range(book.npkg):
        for e in range(book.pk_lo[p], book.pk_lo[p + 1]):
            l = book.pk_leg[e]
            if keep[l]:
                pk_leg.append(newidx[l])
                pk_ratio.append(book.pk_ratio[e])
        pk_lo.append(len(pk_leg))
    flows = [np.arange(a["cf_lo"][l], a["cf_lo"][l + 1]) for l in legs]
    fi = np.concatenate(flows).astype(np.int64) if flows else np.zeros(0, dtype=np.int64)
    out = {k: v[legs].copy() for k, v in a.items() if k.startswith("lg_")}
    out.update({k: v[fi].copy() for k, v in a.items() if k.startswith("cf_") and k != "cf_lo"})
    out["cf_lo"] = np.concatenate([[0], np.cumsum([len(f) for f in flows])]).astype(np.int64)
    b = LegBook.__new__(LegBook)
    b._from_arrays(book.contracts, book.conv, book.names, out, book.lg_deriv[legs], pk_lo,
                   np.asarray(pk_leg, np.int64), pk_ratio, origin=book.pk_origin, cost=book.pk_cost)
    return b


def prepare(contracts, conv, memo=None):
    """Thread-safe wrapper of ``_prepare`` (one book prepared at a time)."""
    with _PREP:
        return _prepare(contracts, conv, memo)


def _prepare(contracts, conv, memo=None):
    """Contracts (dicts) -> one LegBook, with one BondPortfolio call for every schedule.
    ``conv``: ``Conventions`` (index definitions, base date); names in the contracts (currency,
    curve roles, index, netting set) are kept as names."""
    import time
    global _LB, _NM
    _LB = conv
    _NM = _Names()
    memo = memo or _Memo()
    t0 = time.perf_counter()
    specs = [s for c in contracts for s in _specs(c)]
    scs = sched.legs(specs) if specs else []
    t1 = time.perf_counter()
    legs, pk_lo, pk_leg, pk_ratio = [], [0], [], []
    for c in contracts:
        parts = c["parts"] if c["type"] == "PKG" else [(c, 1.0)]
        for part, ratio in parts:
            for L in _legs(part, scs, memo):
                pk_leg.append(len(legs))
                pk_ratio.append(ratio)
                legs.append(L)
        pk_lo.append(len(pk_leg))
        _NM.code('netting', c.get("netting_set"))
    assert not scs
    t2 = time.perf_counter()
    book = LegBook(contracts, conv, _NM.tables(), legs, pk_lo, pk_leg, pk_ratio)
    book.prep_times = dict(schedules=t1 - t0, n_schedules=len(specs), legs=t2 - t1,
                           arrays=time.perf_counter() - t2)
    return book


def dated_book(contracts, conv, *, leg_pkg, ccy, disc, zs, cf_lo, cf_date, cf_amount):
    """A book of FIXED dated flows built from arrays (ABS-3): the flows a model projects -- a
    Cell-modelled asset's expected cash as of a node -- valued and risk-measured by the leg
    kernel like any contract's.  Leg ``l`` belongs to package ``leg_pkg[l]`` (non-decreasing:
    the legs of a package are contiguous, packages 0..len(contracts)-1), is paid in currency
    ``ccy[l]`` and discounted on role ``disc[l]`` (names, resolved by ``attach``) with
    z-spread ``zs[l]``; its flows are ``cf_lo[l]..cf_lo[l+1]`` of ``cf_date`` (serials) and
    ``cf_amount`` (per unit, signed).  Cash-instrument legs (not derivative), ratio 1."""
    leg_pkg = np.asarray(leg_pkg, dtype=np.int64)
    nleg, npkg = len(leg_pkg), len(contracts)
    if nleg and (np.any(np.diff(leg_pkg) < 0) or leg_pkg[0] < 0 or leg_pkg[-1] >= npkg):
        raise ValueError('dated_book: leg_pkg must be non-decreasing package numbers')
    nm = _Names()
    lg_ccy = np.array([nm.code('ccy', c) for c in ccy], dtype=np.int32)
    lg_disc = np.array([nm.code('curve', c) for c in disc], dtype=np.int32)
    cf_lo = np.asarray(cf_lo, dtype=np.int64)
    date = np.asarray(cf_date, dtype=np.int32)
    nf = len(date)
    if len(cf_lo) != nleg + 1 or cf_lo[0] != 0 or cf_lo[-1] != nf or len(cf_amount) != nf:
        raise ValueError('dated_book: cf_lo must bound the flows of every leg')
    z = np.zeros(nf)
    zi = np.zeros(nf, dtype=np.int32)
    u, inv = np.unique(date, return_inverse=True)
    a = {"cf_lo": cf_lo, "lg_ccy": lg_ccy, "lg_disc": lg_disc,
         "lg_proj": -np.ones(nleg, np.int32), "lg_index": -np.ones(nleg, np.int32),
         "lg_zs": np.asarray(zs, dtype=float).reshape(nleg).copy(),
         "cf_kind": np.full(nf, FIXED, np.int32), "cf_date": date.copy(),
         "cf_amount": np.asarray(cf_amount, dtype=float).copy(), "cf_nominal": z,
         "cf_accrual_period": z.copy(), "cf_gearing": z.copy(), "cf_spread": z.copy(),
         "cf_fixing_date": zi, "cf_index_start": zi.copy(), "cf_index_end": zi.copy(),
         "cf_index_tau": z.copy(),
         "cf_month": np.array([conv.month(int(d)) for d in u], dtype=np.int32)[inv]
         if nf else np.zeros(0, np.int32)}
    for c in contracts:
        nm.code('netting', c.get("netting_set"))
    counts = np.bincount(leg_pkg, minlength=npkg) if nleg else np.zeros(npkg, np.int64)
    b = LegBook.__new__(LegBook)
    b._from_arrays(list(contracts), conv, nm.tables(), a, np.zeros(nleg, bool),
                   np.concatenate([[0], np.cumsum(counts)]).astype(np.int64),
                   np.arange(nleg, dtype=np.int64), np.ones(nleg))
    return b


def take(book, pkgs):
    """The sub-book of packages ``pkgs`` (in that order): a cohort = take(candidates, rows).
    Name tables are kept; origins and cost columns follow the packages."""
    a = book.a
    pkgs = [int(p) for p in pkgs]
    legs = (np.concatenate([book.pk_leg[book.pk_lo[p]:book.pk_lo[p + 1]] for p in pkgs]).astype(np.int64)
            if pkgs else np.zeros(0, np.int64))
    ratio = (np.concatenate([book.pk_ratio[book.pk_lo[p]:book.pk_lo[p + 1]] for p in pkgs])
             if pkgs else np.zeros(0))
    pk_lo = np.concatenate([[0], np.cumsum([book.pk_lo[p + 1] - book.pk_lo[p] for p in pkgs])])
    flows = [np.arange(a["cf_lo"][l], a["cf_lo"][l + 1]) for l in legs]
    fi = np.concatenate(flows).astype(np.int64) if flows else np.zeros(0, dtype=np.int64)
    out = {k: v[legs].copy() for k, v in a.items() if k.startswith("lg_")}
    out.update({k: v[fi].copy() for k, v in a.items() if k.startswith("cf_") and k != "cf_lo"})
    out["cf_lo"] = np.concatenate([[0], np.cumsum([len(f) for f in flows])]).astype(np.int64)
    b = LegBook.__new__(LegBook)
    b._from_arrays([book.contracts[p] for p in pkgs], book.conv, book.names, out,
                   book.lg_deriv[legs], pk_lo, np.arange(len(legs)), ratio,
                   origin=book.pk_origin[pkgs] if pkgs else np.zeros((0, 2), np.int64),
                   cost=book.pk_cost[pkgs] if pkgs else np.zeros(0))
    return b


def _union_names(books):
    """Name tables of several books merged (first-seen order) and, per book, the remap of each
    of its local codes."""
    tabs = {k: [] for k in NAME_KINDS}
    maps = []
    for b in books:
        m = {}
        for k in NAME_KINDS:
            t = tabs[k]
            r = []
            for n in b.names[k]:
                if n not in t:
                    t.append(n)
                r.append(t.index(n))
            m[k] = np.asarray(r, dtype=np.int64)
        maps.append(m)
    return {k: tuple(v) for k, v in tabs.items()}, maps


def _remap(codes, m):
    codes = np.asarray(codes)
    out = codes.copy()
    ok = codes >= 0
    out[ok] = m[codes[ok]]
    return out


def concat(books):
    """One book holding the packages of several books (same conventions), in order.  Their name
    tables are merged and every local code is remapped, so books prepared separately (opening
    book, candidate pools, cohorts) combine without reference to any scenario set."""
    books = [b for b in books if b is not None and b.npkg]
    a0 = books[0].a
    names, maps = _union_names(books)
    out = {}
    for k in a0:
        if k == "cf_lo":
            continue
        parts = []
        for b, m in zip(books, maps):
            x = b.a[k]
            for col, kind in _CODE_COLS:
                if k == col:
                    x = _remap(x, m[kind]).astype(x.dtype)
            parts.append(x)
        out[k] = np.concatenate(parts)
    out["cf_lo"] = np.concatenate([[0], np.cumsum(np.concatenate([np.diff(b.a["cf_lo"]) for b in books]))]).astype(np.int64)
    leg_off = np.cumsum([0] + [b.nleg for b in books])
    pk_leg = np.concatenate([b.pk_leg + o for b, o in zip(books, leg_off)])
    pk_lo = np.concatenate([[0], np.cumsum(np.concatenate([np.diff(b.pk_lo) for b in books]))])
    c = LegBook.__new__(LegBook)
    c._from_arrays([x for b in books for x in b.contracts], books[0].conv, names, out,
                   np.concatenate([b.lg_deriv for b in books]), pk_lo, pk_leg,
                   np.concatenate([b.pk_ratio for b in books]),
                   origin=np.concatenate([b.pk_origin for b in books]),
                   cost=np.concatenate([b.pk_cost for b in books]))
    return c


def shift_float_spread(book, shift):
    """A copy of ``book`` whose derivative legs' quoted floating spread moves by ``shift[p]``
    per package (0: unchanged): the paid floating flows (negative nominal; a basis swap's
    quoted leg) where the package has any, else the received ones (an asset swap's spread)
    -- the dealer's side of a package's derivative part (CORE-1, fourth round: struck
    off-mid).  The contracts' leg spreads follow (``struck_spread_shift`` records it)."""
    shift = np.asarray(shift, float)
    if not np.any(shift):
        return book
    a = dict(book.a)
    a["cf_spread"] = book.a["cf_spread"].copy()
    con = [dict(c) for c in book.contracts]
    nf = np.diff(a["cf_lo"])
    leg_of_f = np.repeat(np.arange(book.nleg), nf)
    pkg_of_e = np.repeat(np.arange(book.npkg), np.diff(book.pk_lo))
    leg_pkg = np.full(book.nleg, -1)
    leg_pkg[np.asarray(book.pk_leg)] = pkg_of_e
    der = np.asarray(book.lg_deriv, bool)[leg_of_f]
    fl = (a["cf_kind"] == FLOAT) & der
    pk_f = leg_pkg[leg_of_f]
    paid = fl & (a["cf_nominal"] < 0.0)
    has_paid = np.zeros(book.npkg, bool)
    has_paid[np.unique(pk_f[paid])] = True
    side = np.where(has_paid[pk_f], paid, fl & (a["cf_nominal"] > 0.0))
    sel = side & (shift[pk_f] != 0.0)
    a["cf_spread"][sel] += shift[pk_f[sel]]

    def _shifted(c, d, paid_side):
        if c.get("type") == "XCCY":
            k = "pay" if paid_side else "rec"
            c = dict(c, **{k: dict(c[k], spread=c[k].get("spread", 0.0) + d)})
        elif c.get("type") == "IRS" and not paid_side:
            c = dict(c, spread=c.get("spread", 0.0) + d)
        if "parts" in c:
            c = dict(c, parts=[(_shifted(x, d, paid_side), r) for x, r in c["parts"]])
        return c
    for p in np.nonzero(shift)[0]:
        con[p] = dict(_shifted(con[p], float(shift[p]), bool(has_paid[p])),
                      struck_spread_shift=float(shift[p]))
    b = LegBook.__new__(LegBook)
    b._from_arrays(con, book.conv, book.names, a, book.lg_deriv, book.pk_lo, book.pk_leg,
                   book.pk_ratio, origin=book.pk_origin, cost=book.pk_cost)
    return b


def reprice(book, rates, spreads=None):
    """A copy of ``book`` whose fixed coupons pay ``rates[p]`` (None: unchanged) per package:
    amount = rate x accrual x signed nominal; ``spreads[p]`` (optional) replaces the cash
    legs' z-spread.  Array work only, so a Cell can set par rates at a decision date on
    schedules prepared before the run."""
    a = dict(book.a)
    a["cf_amount"] = book.a["cf_amount"].copy()
    con = [dict(c) for c in book.contracts]
    npk = np.diff(book.pk_lo)
    pkg_of_e = np.repeat(np.arange(book.npkg), npk)
    has = np.array([r is not None for r in rates], dtype=bool)
    rv = np.array([0.0 if r is None else float(r) for r in rates])
    # rate of each leg (the package's), NaN where unchanged
    leg_r = np.full(book.nleg, np.nan)
    sel = has[pkg_of_e]
    leg_r[book.pk_leg[sel]] = rv[pkg_of_e[sel]]
    nf = np.diff(a["cf_lo"])
    r_flow = np.repeat(leg_r, nf)
    cpn = (a["cf_kind"] == FIXED) & (a["cf_accrual_period"] != 0.0) & ~np.isnan(r_flow)
    a["cf_amount"][cpn] = r_flow[cpn] * a["cf_accrual_period"][cpn] * a["cf_nominal"][cpn]
    if spreads is not None:
        a["lg_zs"] = book.a["lg_zs"].copy()
        for p, z in enumerate(spreads):
            if z is None:
                continue
            for e in range(book.pk_lo[p], book.pk_lo[p + 1]):
                l = book.pk_leg[e]
                if not book.lg_deriv[l]:
                    a["lg_zs"][l] = float(z)
    for p in np.nonzero(has)[0]:
        con[p]["coupon" if con[p]["type"] == "BOND" else "fixed_rate"] = float(rv[p])
    b = LegBook.__new__(LegBook)
    b._from_arrays(con, book.conv, book.names, a, book.lg_deriv, book.pk_lo, book.pk_leg,
                   book.pk_ratio, origin=book.pk_origin, cost=book.pk_cost)
    return b
