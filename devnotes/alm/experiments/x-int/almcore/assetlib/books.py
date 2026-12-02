"""Prepared leg books: contracts -> legs (CSR flows per unit of notional) -> packages.

Every instrument is a *package* of signed legs; a leg is a list of dated flows in one currency
discounted on one curve role.  A contract is a dict; ``prepare(contracts, labels)`` turns a list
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


class Labels:
    """The universe a book is prepared against: currencies, curve role names, indices and the
    base date that defines model months.  Taken from the scenario set (``of(info, indices)``)
    so that books and contexts agree on every integer code."""

    def __init__(self, currencies, roles, indices, base_date, reporting):
        self.currencies = tuple(currencies)
        self.roles = tuple(roles)
        self.indices = tuple(indices)
        self.index_names = tuple(ix.name for ix in indices)
        self.base_date = int(base_date)
        self.reporting = reporting
        self._months = {}

    @classmethod
    def of(cls, info, indices):
        return cls(info.currencies, [r.name for r in info.roles], indices, info.base_date,
                   info.reporting_ccy)

    def index(self, name):
        return self.indices[self.index_names.index(name)]

    def month(self, serial):
        m = self._months.get(int(serial))
        if m is None:
            m = self._months[int(serial)] = month_of_date(self.base_date, int(serial))
        return m

    def key(self):
        return (self.currencies, self.roles, self.index_names, self.base_date, self.reporting)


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


_LB = None      # the Labels of the book being prepared (set by prepare)


def _leg(ccy, disc, flows, index=None, zs=0.0, deriv=True):
    ix = -1 if index is None else _LB.index_names.index(index)
    proj = -1 if index is None else _LB.roles.index(_LB.index(index).role)
    return dict(ccy=_LB.currencies.index(ccy), disc=_LB.roles.index(disc), proj=proj, index=ix,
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


class LegBook:
    """One immutable prepared book: legs (CSR flows per unit notional, signed) and packages
    (CSR legs with fixed ratios).  A package is the tradable unit; its contract dict carries
    ``type`` (family), ``netting_set`` (-1: none), ``liq_rank`` and a ``label``.

    Arrays (``a``): ``cf_lo`` [nleg+1], ``lg_*`` [nleg], ``cf_*`` [nflow] (see legkern).
    Package arrays: ``pk_lo`` [npkg+1], ``pk_leg``, ``pk_ratio``; derived ``pk_deriv_ratio``
    / ``pk_cash_ratio`` (ratios of derivative / cash legs), ``pk_netting``, ``pk_last_pay``
    (serial), ``pk_family``, ``pk_ccy`` (currency of the package's first cash leg, else of its
    first leg: the reporting key "by family and currency").  Picklable (the kernel view is
    rebuilt)."""

    def __init__(self, contracts, labels, legs, pk_lo, pk_leg, pk_ratio):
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
        a["cf_month"] = np.array([labels.month(p) for p in a["cf_date"]], dtype=np.int32)
        self._from_arrays(contracts, labels, a, lg_deriv, pk_lo, pk_leg, pk_ratio)

    def _from_arrays(self, contracts, labels, a, lg_deriv, pk_lo, pk_leg, pk_ratio):
        self.contracts = contracts
        self.labels = labels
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
        self.pk_netting = np.array([c.get("netting_set", -1) for c in contracts], dtype=np.int64)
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
        self.kbook = legkern.Book(a)
        # units of leg l per package unit, as a sparse map for reductions
        self.leg_of_pkg = (self.pk_leg, np.repeat(np.arange(self.npkg), np.diff(self.pk_lo)))

    def __getstate__(self):
        return dict(contracts=self.contracts, labels=self.labels, a=self.a,
                    lg_deriv=self.lg_deriv, pk=(self.pk_lo, self.pk_leg, self.pk_ratio))

    def __setstate__(self, d):
        self._from_arrays(d["contracts"], d["labels"], d["a"], d["lg_deriv"], *d["pk"])

    @property
    def nflows(self):
        return int(self.a["cf_lo"][-1])

    def leg_units(self, q):
        """Units of each leg held for package units q."""
        return np.bincount(self.pk_leg, weights=self.pk_ratio * np.repeat(q, np.diff(self.pk_lo)),
                           minlength=self.nleg)

    def live_flows(self, date):
        return int((self.a["cf_date"] > date).sum())


def prepare(contracts, labels, memo=None):
    """Contracts (dicts) -> one LegBook, with one BondPortfolio call for every schedule."""
    import time
    global _LB
    _LB = labels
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
    assert not scs
    t2 = time.perf_counter()
    book = LegBook(contracts, labels, legs, pk_lo, pk_leg, pk_ratio)
    book.prep_times = dict(schedules=t1 - t0, n_schedules=len(specs), legs=t2 - t1,
                           arrays=time.perf_counter() - t2)
    return book


def take(book, pkgs):
    """The sub-book of packages ``pkgs`` (in that order): a cohort = take(candidates, rows)."""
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
    b._from_arrays([book.contracts[p] for p in pkgs], book.labels, out, book.lg_deriv[legs],
                   pk_lo, np.arange(len(legs)), ratio)
    return b


def concat(books):
    """One book holding the packages of several books (same labels), in order."""
    books = [b for b in books if b is not None and b.npkg]
    a0 = books[0].a
    out = {}
    for k in a0:
        if k == "cf_lo":
            continue
        out[k] = np.concatenate([b.a[k] for b in books])
    out["cf_lo"] = np.concatenate([[0], np.cumsum(np.concatenate([np.diff(b.a["cf_lo"]) for b in books]))]).astype(np.int64)
    leg_off = np.cumsum([0] + [b.nleg for b in books])
    pk_leg = np.concatenate([b.pk_leg + o for b, o in zip(books, leg_off)])
    pk_lo = np.concatenate([[0], np.cumsum(np.concatenate([np.diff(b.pk_lo) for b in books]))])
    c = LegBook.__new__(LegBook)
    c._from_arrays([x for b in books for x in b.contracts], books[0].labels, out,
                   np.concatenate([b.lg_deriv for b in books]), pk_lo, pk_leg,
                   np.concatenate([b.pk_ratio for b in books]))
    return c


def reprice(book, rates, spreads=None):
    """A copy of ``book`` whose fixed coupons pay ``rates[p]`` (None: unchanged) per package:
    amount = rate x accrual x signed nominal; ``spreads[p]`` (optional) replaces the cash
    legs' z-spread.  Array work only, so a Cell can set par rates at a decision date on
    schedules prepared before the run."""
    a = {k: v.copy() for k, v in book.a.items()}
    con = [dict(c) for c in book.contracts]
    for p, r in enumerate(rates):
        for e in range(book.pk_lo[p], book.pk_lo[p + 1]):
            l = book.pk_leg[e]
            if spreads is not None and spreads[p] is not None and not book.lg_deriv[l]:
                a["lg_zs"][l] = float(spreads[p])
            if r is None:
                continue
            sl = slice(a["cf_lo"][l], a["cf_lo"][l + 1])
            cpn = (a["cf_kind"][sl] == FIXED) & (a["cf_accrual_period"][sl] != 0.0)
            a["cf_amount"][sl][cpn] = float(r) * a["cf_accrual_period"][sl][cpn] * a["cf_nominal"][sl][cpn]
        if r is not None:
            con[p]["coupon" if con[p]["type"] == "BOND" else "fixed_rate"] = float(r)
    b = LegBook.__new__(LegBook)
    b._from_arrays(con, book.labels, a, book.lg_deriv, book.pk_lo, book.pk_leg, book.pk_ratio)
    return b
