"""Prepared leg books: contracts -> legs (CSR flows per unit of notional) -> packages.

Every instrument is a *package* of signed legs; a leg is a list of dated flows in one currency
discounted on one curve role.  A contract is a dict; ``prepare(contracts, epoch)`` turns a list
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
import datetime

import numpy as np

from . import legkern, sched
from .mkt import CCYS, CURVES, INDICES

FIXED, FLOAT = 0, 1
SH_KR, SH_BASIS, SH_SPREAD, SH_FX = 0, 1, 2, 3          # as in legkern


def month_index(serial, epoch):
    """Model month of a date: months since the epoch month (epoch = (year, month))."""
    d = datetime.date(1899, 12, 30) + datetime.timedelta(days=int(serial))
    return (d.year - epoch[0]) * 12 + (d.month - epoch[1])


class _Memo:
    def __init__(self):
        self.adv = {}
        self.yf = {}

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


def _leg(ccy, disc, flows, proj=-1, index=-1, zs=0.0, credit=0, deriv=True):
    return dict(ccy=CCYS.index(ccy), disc=CURVES.index(disc), proj=proj, index=index, zs=zs,
                credit=credit, deriv=deriv, flows=flows)


def _fixed_flow(pay, amt, nom=0.0, acc=0.0):
    """A FIXED flow; a fixed *coupon* also keeps its signed nominal and accrual fraction so
    that ``reprice`` can set its rate without regenerating the schedule."""
    return (FIXED, int(pay), float(amt), float(nom), float(acc), 0.0, 0.0, 0, 0, 0, 0.0)


def _float_flows(sc, idx_no, nom, spread, gear, memo, lag=0, pay_cal=None, pay_bdc=None,
                 par_coupons=True):
    """FLOAT flows of one schedule: QuantLib IborCoupon dates (fixing = accrual start minus
    fixing days on the index calendar; index value date; end date = index maturity for
    indexed coupons, or the par-coupon end for at-par coupons)."""
    ix = INDICES[idx_no]
    cal, fd = ix["cal"], ix["fixing_days"]
    out = []
    for k in range(len(sc["pay"])):
        a0, a1 = int(sc["acc_start"][k]), int(sc["acc_end"][k])
        fix = memo.advance(cal, a0, -fd, "D")
        fs = memo.advance(cal, fix, fd, "D")
        if par_coupons:
            nf = memo.advance(cal, a1, -fd, "D")
            fe = max(memo.advance(cal, nf, fd, "D"), fs + 1)
        else:
            fe = memo.advance(cal, fs, ix["months"], "M", ix["bdc"], ix["eom"])
        pay = int(sc["pay"][k]) if lag == 0 else memo.advance(pay_cal, a1, lag, "D", pay_bdc)
        out.append((FLOAT, pay, 0.0, float(nom), float(sc["accrual"][k]), float(gear),
                    float(spread), fix, fs, fe, memo.year_fraction(ix["dc"], fs, fe)))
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
        return [_spec(c["rec"], c["rec"]["tenor"], INDICES[c["rec"]["index"]]["dc"]),
                _spec(c["pay"], c["pay"]["tenor"], INDICES[c["pay"]["index"]]["dc"])]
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
        return [_leg(c["ccy"], c["disc"], fl, zs=c.get("zs", 0.0), credit=1, deriv=False)]
    if t == "FRN":
        sc = scs.pop(0)
        ix = c["index"]
        fl = _float_flows(sc, ix, 1.0, c["spread"], c.get("gear", 1.0), memo,
                          par_coupons=c.get("par_coupons", True))
        fl.append(_fixed_flow(sc["redemption"], 1.0))
        return [_leg(c["ccy"], c["disc"], fl, proj=INDICES[ix]["curve"], index=ix,
                     zs=c.get("zs", 0.0), credit=1, deriv=False)]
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
                _leg(c["ccy"], c["disc"], vf, proj=INDICES[ix]["curve"], index=ix)]
    if t == "FXFWD":
        return [_leg(c["rec_ccy"], c["rec_disc"], [_fixed_flow(c["date"], c["rec_amt"])]),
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
            legs.append(_leg(d["ccy"], d["disc"], fl, proj=INDICES[d["index"]]["curve"],
                             index=d["index"]))
        return legs
    raise ValueError(t)


class LegBook:
    """One immutable prepared book: legs (CSR flows) and packages (CSR legs with ratios)."""

    def __init__(self, contracts, epoch, legs, pk_lo, pk_leg, pk_ratio):
        self.contracts = contracts
        self.epoch = epoch
        self.nleg = len(legs)
        self.npkg = len(pk_lo) - 1
        nf = [len(L["flows"]) for L in legs]
        a = {"lg_lo": np.concatenate([[0], np.cumsum(nf)]).astype(np.int64)}
        for k, dt in (("ccy", np.int32), ("disc", np.int32), ("proj", np.int32),
                      ("index", np.int32), ("credit", np.int32), ("zs", float)):
            a["lg_" + k] = np.array([L[k] for L in legs], dtype=dt)
        self.lg_deriv = np.array([L["deriv"] for L in legs], dtype=bool)
        fl = [f for L in legs for f in L["flows"]]
        cols = ("kind", "pay", "amt", "nom", "acc", "gear", "spr", "fix", "fs", "fe", "ftau")
        ints = {"kind", "pay", "fix", "fs", "fe"}
        for k, name in enumerate(cols):
            a["cf_" + name] = np.array([f[k] for f in fl],
                                       dtype=np.int32 if name in ints else float)
        a["cf_month"] = np.array([month_index(p, epoch) for p in a["cf_pay"]], dtype=np.int32)
        self._from_arrays(contracts, epoch, a, self.lg_deriv, pk_lo, pk_leg, pk_ratio)

    def _from_arrays(self, contracts, epoch, a, lg_deriv, pk_lo, pk_leg, pk_ratio):
        self.contracts = contracts
        self.epoch = epoch
        self.lg_deriv = lg_deriv
        self.nleg = len(a["lg_lo"]) - 1
        self.npkg = len(pk_lo) - 1
        nf = np.diff(a["lg_lo"])
        self.a = a
        self.pk_lo = np.asarray(pk_lo, dtype=np.int64)
        self.pk_leg = np.asarray(pk_leg, dtype=np.int64)
        self.pk_ratio = np.asarray(pk_ratio, dtype=float)
        self.pk_deriv_ratio = self.pk_ratio * self.lg_deriv[self.pk_leg]
        self.pk_cash_ratio = self.pk_ratio * ~self.lg_deriv[self.pk_leg]
        self.pk_netting = np.array([c.get("netting_set", -1) for c in contracts], dtype=np.int64)
        self.pk_csa = np.array([CCYS.index(c.get("csa", "USD")) for c in contracts], dtype=np.int64)
        self.leg_pkg = np.zeros(self.nleg, dtype=np.int64)
        for p in range(self.npkg):
            self.leg_pkg[self.pk_leg[self.pk_lo[p]:self.pk_lo[p + 1]]] = p
        self.kbook = legkern.Book(a)
        last = [a["cf_pay"][a["lg_lo"][l]:a["lg_lo"][l + 1]].max() if nf[l] else 0
                for l in range(self.nleg)]
        self.lg_last_pay = np.array(last, dtype=np.int64)
        self.pk_last_pay = np.array([self.lg_last_pay[self.pk_leg[self.pk_lo[p]:self.pk_lo[p + 1]]].max()
                                     for p in range(self.npkg)], dtype=np.int64)

    @property
    def nflows(self):
        return int(self.a["lg_lo"][-1])

    def save(self, path):
        import pickle
        with open(path, "wb") as f:
            pickle.dump(dict(contracts=self.contracts, epoch=self.epoch, a=self.a,
                             lg_deriv=self.lg_deriv, pk=(self.pk_lo, self.pk_leg, self.pk_ratio)), f)

    @staticmethod
    def load(path):
        import pickle
        with open(path, "rb") as f:
            d = pickle.load(f)
        b = LegBook.__new__(LegBook)
        b._from_arrays(d["contracts"], d["epoch"], d["a"], d["lg_deriv"], *d["pk"])
        return b


def prepare(contracts, epoch=(2025, 1), memo=None):
    import time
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
    book = LegBook(contracts, epoch, legs, pk_lo, pk_leg, pk_ratio)
    book.prep_times = dict(schedules=t1 - t0, n_schedules=len(specs), legs=t2 - t1,
                           dates_computed=len(memo.adv) + len(memo.yf),
                           arrays=time.perf_counter() - t2)
    return book


def shocks(n_ccy=len(CCYS), per_ccy=True, basis=True, spread=True, fx=True, bp=1e-4, fx_rel=0.01,
           keys=None):
    """A shock set: five key rates (per currency, or one set for all currencies), basis,
    spread, FX of each non-reporting currency.  Returns (legkern.Shocks, labels)."""
    from .mkt import KEYS
    keys = KEYS if keys is None else keys
    t, k, c, z, lab = [], [], [], [], []
    ccys = range(n_ccy) if per_ccy else [-1]
    for cc in ccys:
        for kk in range(len(keys)):
            t.append(SH_KR); k.append(kk); c.append(cc); z.append(bp)
            lab.append(f"KR{keys[kk]:g}y" + (f".{CCYS[cc]}" if cc >= 0 else ""))
    if basis:
        t.append(SH_BASIS); k.append(-1); c.append(-1); z.append(bp); lab.append("basis")
    if spread:
        t.append(SH_SPREAD); k.append(-1); c.append(-1); z.append(bp); lab.append("spread")
    if fx:
        for cc in range(1, n_ccy):
            t.append(SH_FX); k.append(-1); c.append(cc); z.append(fx_rel)
            lab.append(f"FX.{CCYS[cc]}")
    kr_tab = -np.ones((n_ccy + 1, len(keys)), dtype=np.int32)
    for j in range(len(t)):
        if t[j] == SH_KR:
            kr_tab[c[j] + 1, k[j]] = j
    sh = legkern.Shocks(np.array(t, dtype=np.int32), np.array(k, dtype=np.int32),
                        np.array(c, dtype=np.int32), np.array(z, dtype=float),
                        np.asarray(keys, dtype=float), kr_tab)
    return sh, lab


def scratch(J):
    n = max(J, 8)
    return np.zeros((6, n)), np.zeros((6, n), dtype=np.int32)


def value_risk(book, market, sh=None, do_risk=True, v1=False):
    """(leg values [nleg], leg risk [nleg, J], package values [npkg], package risk [npkg, J])
    per unit; package figures in the reporting currency."""
    if sh is None:
        sh, _ = shocks()
    J = sh.nj
    lv = np.zeros(book.nleg)
    lk = np.zeros((book.nleg, J))
    scr, iscr = scratch(J)
    mk = market.kernel()
    if v1:
        err = legkern.leg_value_risk_v1(book.kbook, mk, sh, 0, book.nleg, do_risk, lv, lk, scr)
    else:
        err = legkern.leg_value_risk(book.kbook, mk, sh, 0, book.nleg, do_risk, lv, lk, scr, iscr)
    if err:
        raise ValueError(f"leg kernel error {err} (missing fixing)")
    pv = np.zeros(book.npkg)
    pk = np.zeros((book.npkg, J))
    legkern.pkg_value_risk(book.pk_lo, book.pk_leg, book.pk_ratio, book.kbook, mk, sh, lv, lk,
                           0, book.npkg, do_risk, pv, pk, scr)
    return lv, lk, pv, pk


def receipts(book, fixings, m0, nm):
    """R[leg, m]: cash per unit of leg in model month m0 + m on one path's fixings (leg currency)."""
    out = np.zeros((book.nleg, nm))
    err = legkern.leg_receipts(book.kbook, fixings.table, fixings.base, m0, 0, book.nleg, out)
    if err:
        raise ValueError("missing fixing in receipts")
    return out


def take(book, pkgs):
    """The sub-book of packages ``pkgs`` (in that order): a cohort = take(candidates, selection)."""
    a = book.a
    legs = np.concatenate([book.pk_leg[book.pk_lo[p]:book.pk_lo[p + 1]] for p in pkgs]).astype(np.int64)
    ratio = np.concatenate([book.pk_ratio[book.pk_lo[p]:book.pk_lo[p + 1]] for p in pkgs])
    pk_lo = np.concatenate([[0], np.cumsum([book.pk_lo[p + 1] - book.pk_lo[p] for p in pkgs])])
    flows = [np.arange(a["lg_lo"][l], a["lg_lo"][l + 1]) for l in legs]
    fi = np.concatenate(flows) if flows else np.zeros(0, dtype=np.int64)
    out = {k: v[legs].copy() for k, v in a.items() if k.startswith("lg_") and k != "lg_lo"}
    out.update({k: v[fi].copy() for k, v in a.items() if k.startswith("cf_")})
    out["lg_lo"] = np.concatenate([[0], np.cumsum([len(f) for f in flows])]).astype(np.int64)
    b = LegBook.__new__(LegBook)
    b._from_arrays([book.contracts[p] for p in pkgs], book.epoch, out, book.lg_deriv[legs],
                   pk_lo, np.arange(len(legs)), ratio)
    return b


def reprice(book, rates):
    """A copy of ``book`` whose fixed coupons pay ``rates[p]`` (None: unchanged) per package:
    amount = rate x accrual x signed nominal.  Array work only (no schedule generation), so a
    Cell can set par rates at a decision date on schedules prepared before the run."""
    a = {k: v.copy() for k, v in book.a.items()}
    con = [dict(c) for c in book.contracts]
    for p, r in enumerate(rates):
        if r is None:
            continue
        for e in range(book.pk_lo[p], book.pk_lo[p + 1]):
            l = book.pk_leg[e]
            sl = slice(a["lg_lo"][l], a["lg_lo"][l + 1])
            cpn = (a["cf_kind"][sl] == FIXED) & (a["cf_acc"][sl] != 0.0)
            a["cf_amt"][sl][cpn] = float(r) * a["cf_acc"][sl][cpn] * a["cf_nom"][sl][cpn]
        con[p]["coupon" if con[p]["type"] == "BOND" else "fixed_rate"] = float(r)
    b = LegBook.__new__(LegBook)
    b._from_arrays(con, book.epoch, a, book.lg_deriv, book.pk_lo, book.pk_leg, book.pk_ratio)
    return b
