"""The inner (rule-based) strategy: predetermined, deterministic, and it sells.

What an inner projection may use: no optimisation, fixed priorities, the same named rows as the
outer LP to check against.  In this order (all amounts from the decision data of the mandate,
``xmandate.decision_data``, per held unit):

1. **Cash targets** per currency: the constrained ladder buckets' shortfall with the buffer;
   on top, in the reporting currency, whatever the **floor contract** still needs: liquidity
   after the plan (every currency at fx) >= the decision's floor + the margin buffer of the
   post-trade positions (the worst named stress revalued, net or gross by netting set; the
   fixed buffer of the inputs without stress columns).  No other cash floor.
2. **Rebalancing sales** (sell where required to keep the allocation within its limits): group
   limits (issuer, rating, sector, currency upper limits) -- the excess of each group is sold
   pro rata across its sellable positions; key-rate bands -- where the assets' key-rate risk at
   (currency, key) exceeds the liabilities' by more than the band, the holdings whose remaining
   maturity is nearest that key are sold pro rata until the gap is back at half the band (keys
   from the longest).
3. **Shortfall sales**: a currency below its cash target after FX from other currencies'
   surplus sells cash instruments of that currency, either by a **fixed priority**
   (``sale_mode='priority'``: government first, then by rating, then shortest remaining
   maturity) or **pro rata** (``'pro_rata'``: every sellable position in proportion); a
   shortfall left then sells other currencies' cash instruments (same order) and converts the
   proceeds.  Unsellable holdings (``held['sellable']`` False) are never sold; derivatives are
   not closed.  What a framework calls these modes is framework data (``frameworks/``).
4. **Purchases by ladder**: the budget per currency (cash above target, split by liability
   currency shares with explicit FX) buys, for each key from the longest whose asset risk falls
   short of the liabilities' by more than the band, the eligible bond nearest the key tenor by
   a fixed preference (highest spread, then issuer, then terms hash), sized to close the gap
   within issuer/rating headroom, budget and turnover, spread over ``buy_names`` names; any
   remainder buys bonds in the tenor window ``rest_tenor`` by the same preference.
5. **FX hedge** of each foreign currency whose exposure exceeds its limit, with the one-year
   forward selected by its legs (the forward whose value by currency is long / short that
   currency against the reporting currency, as the exposure needs); **swap overlay** (par swaps
   at the key tenors) for key-rate gaps the budget could not close, within the notional limit.
   Both are capped so that the margin buffer of the post-trade positions stays within the cash
   above the floor.

Every step is a closed-form sizing; ordering ties are broken by the terms hash (candidates) and
the stable origin ids (held units), so the plan does not depend on the order of the pool or the
blocking of the book.  Nothing assumes the reporting currency's index or the number of
currencies (``D.rep``, ``D.C``).
"""
from dataclasses import replace

import numpy as np

from .state import KR_SCALE
from ..portfoliolib.tradeplan import TradePlan
from .xmandate import decision_data, digest, turnover_report

KEY_MONTHS = np.array([24, 60, 120, 240, 360])


class _Book:
    """Running post-trade aggregates of one rule decision."""

    def __init__(self, D, p):
        h, c = D.held, D.cand
        self.D, self.p = D, p
        self.fx = D.fx
        q = h['q']
        self.kr = q @ h['kr']                                   # [CJ], scaled
        self.lad = q @ h['lad']                                  # [C nb], local
        self.vccy = q @ h['vccy']
        self.cash = D.ccys['cash0'].astype(float).copy()
        self.sold = np.zeros(h.n)                                # units sold per held unit
        self.buys = {}
        self.fxconv = []
        self.cost = np.zeros(D.C)
        # turnover (third review F2, owner 2026-12-03): no cap by default; the optional cap
        # is xmandate.turnover_limits' ('traded': discretionary sales + purchases)
        self.tv = D.turnover
        self.disc_sold = self.forced_sold = self.bought = 0.0
        self.inv = {lim.attr: {} for lim in p.limits}
        hinv = q * h['inv']
        for lim in p.limits:
            k = h[lim.attr]
            ok = k >= 0
            s = np.bincount(k[ok], hinv[ok])
            self.inv[lim.attr] = {int(i): float(s[i]) for i in np.nonzero(s)[0]}
        self.margin = _Margin(D, p)

    @property
    def turnover_left(self):
        """Room for purchases under the optional cap (INF without one)."""
        return self.tv['cap'] - self.disc_sold - self.bought

    def sales_room(self):
        """Room for discretionary sales under the optional cap (INF without one)."""
        return max(self.tv['cap'] - self.disc_sold - self.bought, 0.0)

    # ------------------------------------------------------------------ trades
    def sell_discretionary(self, idx, units):
        """A rebalancing sale, scaled down to the discretionary sales room (third review F2)."""
        h = self.D.held
        units = np.minimum(units, h['free'][idx] - self.sold[idx])
        val = float(np.maximum(units, 0.0) @ h['absinv'][idx])
        room = self.sales_room()
        if val > room:
            units = units * (room / val) if val > 0 else units * 0.0
        return self.sell(idx, units)

    def sell(self, idx, units, forced=False):
        """Sell ``units`` (>= 0, reduce |q|) of held units ``idx`` (vectorised); ``forced``:
        to bring liquidity up to the floor + buffer (exempt from the turnover cap)."""
        D, h = self.D, self.D.held
        units = np.minimum(units, h['free'][idx] - self.sold[idx])
        ok = units > 1e-12
        idx, units = idx[ok], units[ok]
        if not len(idx):
            return 0.0
        sg = h['sgn'][idx]
        self.sold[idx] += units
        dq = -sg * units
        self.kr += dq @ h['kr'][idx]
        self.lad += dq @ h['lad'][idx]
        self.vccy += dq @ h['vccy'][idx]
        self.margin.add(h, idx, dq)
        c = h['ccy'][idx]
        self.cash += np.bincount(c, units * h['proceeds'][idx], minlength=D.C)
        self.cost += np.bincount(c, units * h['cost'][idx] / self.fx[c], minlength=D.C)
        val = float(units @ h['absinv'][idx])
        if forced:
            self.forced_sold += val
        else:
            self.disc_sold += val
        for lim in self.p.limits:
            k = h[lim.attr][idx]
            m = k >= 0
            if m.any():
                s = np.bincount(k[m], dq[m] * h['inv'][idx][m])
                for i in np.nonzero(s)[0]:
                    self.inv[lim.attr][int(i)] = self.inv[lim.attr].get(int(i), 0.0) + s[i]
        return float(units @ h['proceeds'][idx])

    def buy(self, i, u):
        D, c_ = self.D, self.D.cand
        c = int(c_['ccy'][i])
        self.buys[i] = self.buys.get(i, 0.0) + u
        self.cash[c] -= u * c_['price'][i]          # cash part + fee + derivative posting
        # the fee is the cash part's bid-offer; a derivative part's is posted as margin
        self.cost[c] += u * c_['cost_cash'][i] / self.fx[c]
        self.kr += u * c_['kr'][i]
        self.lad += u * c_['lad'][i]
        self.vccy += u * c_['vccy'][i]
        self.margin.add(c_, np.array([i]), np.array([u]))
        self.bought += abs(u * c_['inv'][i])
        for lim in self.p.limits:
            k = int(c_[lim.attr][i])
            if k >= 0:
                self.inv[lim.attr][k] = self.inv[lim.attr].get(k, 0.0) + u * c_['inv'][i]

    def unsell(self, idx, units):
        """Undo ``units`` of this decision's own sale of held units ``idx`` (the reverse of
        ``sell``, a discretionary sale; sixth check m1: the overlay nets its own unwinds)."""
        D, h = self.D, self.D.held
        units = np.minimum(units, self.sold[idx])
        ok = units > 1e-12
        idx, units = idx[ok], units[ok]
        if not len(idx):
            return
        sg = h['sgn'][idx]
        self.sold[idx] -= units
        dq = sg * units
        self.kr += dq @ h['kr'][idx]
        self.lad += dq @ h['lad'][idx]
        self.vccy += dq @ h['vccy'][idx]
        self.margin.add(h, idx, dq)
        c = h['ccy'][idx]
        self.cash -= np.bincount(c, units * h['proceeds'][idx], minlength=D.C)
        self.cost -= np.bincount(c, units * h['cost'][idx] / self.fx[c], minlength=D.C)
        self.disc_sold -= float(units @ h['absinv'][idx])
        for lim in self.p.limits:
            k = h[lim.attr][idx]
            m = k >= 0
            if m.any():
                s = np.bincount(k[m], dq[m] * h['inv'][idx][m])
                for i in np.nonzero(s)[0]:
                    self.inv[lim.attr][int(i)] = self.inv[lim.attr].get(int(i), 0.0) + s[i]

    def unbuy(self, i, u):
        """Undo ``u`` units of this decision's own purchase of candidate ``i``."""
        u = min(u, self.buys.get(i, 0.0))
        if u <= 1e-12:
            return
        c_ = self.D.cand
        c = int(c_['ccy'][i])
        self.buys[i] -= u
        self.cash[c] += u * c_['price'][i]
        self.cost[c] -= u * c_['cost_cash'][i] / self.fx[c]
        self.kr -= u * c_['kr'][i]
        self.lad -= u * c_['lad'][i]
        self.vccy -= u * c_['vccy'][i]
        self.margin.add(c_, np.array([i]), np.array([-u]))
        self.bought -= abs(u * c_['inv'][i])
        for lim in self.p.limits:
            k = int(c_[lim.attr][i])
            if k >= 0:
                self.inv[lim.attr][k] = self.inv[lim.attr].get(k, 0.0) - u * c_['inv'][i]

    def convert(self, o, c, amt):
        if amt <= 0:
            return
        self.cash[o] -= amt
        self.cash[c] += amt * self.fx[o] / self.fx[c] * (1 - self.p.fx_cost)
        self.fxconv.append((o, c, amt))

    def liquidity(self):
        return float(self.cash @ self.fx)


class _Margin:
    """The buffer of the running post-trade positions: per named stress and netting set, the
    change of the derivatives' value ([S, NS]); reduced net or gross as the inputs say.  With
    the cash-flow bracket (``D.window``; second review N1) also the window's cash flow of the
    running positions, ``cf = window + sum wcf q``, and the buffer is
    ``max(0, -(cf + min_k agg_k))``.  Without stress columns or window: the fixed buffer of the
    inputs (or, outside the core, X-OPT's linear estimate, both directions)."""

    def __init__(self, D, p):
        self.D, self.S = D, D.S
        self.mode = D.buffer_mode
        self.win = getattr(D, 'window', None)
        self.capg = bool(getattr(D, 'cap_gains', False))
        h = D.held
        self.cf = 0.0 if self.win is None else float(self.win)    # + the held units (add)
        if self.S:
            self.cols = [f'dvd{k}' for k in range(self.S)]
            self.NS = max(D.nets.n, 1)
            self.m = np.zeros((self.S, self.NS))
            self.add(h, np.arange(h.n), h['q'])
        else:
            self.lin = float(h['q'] @ h['dvd'])
            if self.win is not None:
                self.cf += float(h['q'] @ h['wcf'])

    def copy(self):
        out = _Margin.__new__(_Margin)
        out.__dict__.update(self.__dict__)
        if self.S:
            out.m = self.m.copy()
        return out

    def add(self, ix, idx, dq):
        if not len(idx):
            return
        if self.win is not None:
            self.cf += float(dq @ ix['wcf'][idx])
        if not self.S:
            self.lin += float(dq @ ix['dvd'][idx])
            return
        ns = ix['netting'][idx]
        ok = ns >= 0
        for k, col in enumerate(self.cols):
            self.m[k] += np.bincount(ns[ok], dq[ok] * ix[col][idx][ok], minlength=self.NS)

    def _agg(self):
        """[S]: the change of the derivatives' value under each stress, net or gross."""
        if self.mode == 'gross':
            return np.minimum(self.m, 0.0).sum(axis=1)
        return self.m.sum(axis=1)

    def buffer(self):
        if self.win is not None:
            worst = float(self._agg().min()) if self.S else 0.0
            if self.capg:
                worst = min(0.0, worst)
            return float(max(0.0, -(self.cf + worst)))
        if self.S:
            return float(max(0.0, -self._agg().min()))
        if self.D.floor is not None:
            return self.D.buffer
        return abs(self.lin)

    def cap(self, c, i, room, fee=0.0):
        """Most units of candidate ``i`` (a derivative) that keep buffer + fees within
        ``room`` (cash above the floor, reporting).  The buffer is ``max(0, -(cf + worst))``,
        so each stress (and, with the bracket, the cash flows alone when gains are capped or
        there are no stresses) gives one linear bound: ``u (fee - w - dv_k) <= room + cf +
        base_k`` with ``w`` the unit's window cash flow."""
        if self.win is not None:
            w = float(c['wcf'][i])
            out = room / fee if fee > 0 else np.inf
            bounds = []
            if not self.S or self.capg:
                bounds.append((fee - w, room + self.cf))
            if self.S:
                dv = np.array([c[col][i] for col in self.cols])
                n = int(c['netting'][i])
                for k in range(self.S):
                    if self.mode == 'gross' and n >= 0:
                        other = float(np.minimum(np.delete(self.m[k], n), 0.0).sum())
                        bounds.append((fee - w - dv[k], room + self.cf + other + self.m[k, n]))
                        # a gross set's gain counts 0: the bound without the set's own change
                        bounds.append((fee - w, room + self.cf + other))
                    else:
                        bounds.append((fee - w - dv[k], room + self.cf + self.m[k].sum()))
            for slope, avail in bounds:
                if slope > 0:
                    out = min(out, avail / slope)
            return max(out, 0.0)
        if not self.S:
            if self.D.floor is not None:
                return (room - self.D.buffer) / fee if fee > 0 else np.inf
            d0, s0 = float(c['dvd'][i]), self.lin                   # |S + u dv| <= room
            return ((room - s0) / d0 if d0 > 0 else (-room - s0) / d0) if d0 != 0 else np.inf
        dv = np.array([c[col][i] for col in self.cols])
        n = int(c['netting'][i])
        out = room / fee if fee > 0 else np.inf
        for k in range(self.S):
            if self.mode == 'gross' and n >= 0:
                other = float(np.maximum(0.0, -np.delete(self.m[k], n)).sum())
                base, avail = self.m[k, n], room - other
            else:
                base, avail = self.m[k].sum(), room
            slope = fee - dv[k]                       # d(call + fees) / du, call = -(base + u dv)
            if slope > 0:
                out = min(out, (avail + base) / slope)
        return max(out, 0.0)


def _limits(p):
    """{attr: (default max share, {key: (lo, hi)}, exempt)}."""
    out = {}
    for lim in p.limits:
        out[lim.attr] = (lim.max_share, {k: (lo, hi) for k, lo, hi in lim.per_key},
                         set(lim.exempt))
    return out


def _cap(limits, attr, key, base):
    mx, per, ex = limits[attr]
    if key in ex or key < 0:
        return np.inf
    return per.get(key, (0.0, mx))[1] * base


def _sell_for(B, idx, amount, sale_mode, hash_h):
    """Sell held units ``idx`` (one currency) to raise ``amount`` (local) by the sale mode.
    With the cash-flow bracket (second review N1) a unit's relief is its proceeds less the
    window cash flow it gives up (the buffer rises by it): a bond paying out within the window
    raises cash and the buffer alike, so it is not sold for the floor + buffer, and the
    amount sold is sized on the relief."""
    h = B.D.held
    left = h['free'][idx] - B.sold[idx]
    pr = h['proceeds'][idx]
    if B.margin.win is not None:
        rel = pr - h['wcf'][idx] / B.fx[h['ccy'][idx]]
        ok = rel > 1e-9 * np.maximum(np.abs(pr), 1e-12)
        idx, left, pr = idx[ok], left[ok], rel[ok]
    if sale_mode == 'pro_rata':
        tot = float(left @ pr)
        if tot > 0:
            B.sell(idx, min(1.0, amount * 1.0001 / tot) * left, forced=True)
        return
    gov = (h['sector'][idx] != 0).astype(int)
    order = np.lexsort((hash_h[idx], h['last'][idx], h['rating'][idx], gov))
    idx, left, pr = idx[order], left[order], pr[order]
    cum = np.cumsum(left * pr)
    kcut = int(np.searchsorted(cum, amount * 1.0001))
    units = left.copy()
    units[kcut + 1:] = 0.0
    if kcut < len(idx):
        prev = cum[kcut - 1] if kcut > 0 else 0.0
        units[kcut] = max(amount * 1.0001 - prev, 0.0) / max(pr[kcut], 1e-12)
    B.sell(idx, units, forced=True)


def decide(mandate, state, cands, liab, mkt, *, sale_mode='priority', rebalance=True, D=None):
    """The rule decision -> TradePlan (method 'rule').  ``D`` may be passed (decision data of a
    per-unit mandate) to share it with a checker."""
    p = mandate.params
    if D is None:
        D = decision_data(replace(p, sell_granularity='unit'), state, cands, liab, mkt)
    h, c = D.held, D.cand
    B = _Book(D, p)
    C, J, nb, fx, base, rep = D.C, D.J, D.nb, D.fx, D.base, D.rep
    lims = _limits(p)
    band = p.kr_tol_rel * np.abs(D.L_kr) + p.kr_tol_abs
    cashinst = ~h['deriv'] & (h['kind'] == 0) & (h['q'] > 0) & h['sellable']
    hash_h = _held_hash(h)
    floor = p.min_cash_share * base if D.floor is None else D.floor
    # ------------------------------------------------------------------ 1. cash targets
    need = D.liab_lad.reshape(C, nb)

    def targets(vm=True):
        """Cash per currency: the ladder's shortfall; then, in the reporting currency, what
        floor + buffer of the post-trade positions still needs on the total."""
        t = np.maximum(need - B.lad.reshape(C, nb), 0.0).max(1) * 1.001
        short = (floor + (B.margin.buffer() if vm else 0.0)) * 1.0001 - float(t @ fx)
        if short > 0:
            t[rep] += short / fx[rep]
        return t
    # ------------------------------------------------------------------ 2. rebalancing sales
    if rebalance:
        for attr in lims:
            k_all = h[attr]
            for key, v in sorted(B.inv[attr].items()):
                excess = v - _cap(lims, attr, key, base)
                if excess <= 1e-9:
                    continue
                idx = np.nonzero(cashinst & (k_all == key))[0]
                val = (h['free'][idx] - B.sold[idx]) * h['inv'][idx]
                tot = val.sum()
                if tot > 0:
                    f = min(1.0, excess * 1.0001 / tot)
                    B.sell_discretionary(idx, f * (h['free'][idx] - B.sold[idx]))
    if p.kr_rebalance not in ('swaps', 'bonds'):
        raise ValueError(f"kr_rebalance must be 'swaps' or 'bonds', not {p.kr_rebalance!r}")
    kr_by_bonds = p.kr_rebalance == 'bonds' or not p.allow_derivatives
    rem = np.maximum(h['last'] - D.as_of, 0)
    nearest = np.argmin(np.abs(rem[:, None] - KEY_MONTHS[None, :]), axis=1)

    def kr_sales():
        """Sell the cash instruments nearest each key whose asset risk exceeds the
        liabilities' by more than the band, until the gap is back at half the band."""
        for cc in range(C):
            for j in range(J - 1, -1, -1):
                col = cc * J + j
                over = (D.L_kr[col] - B.kr[col]) - band[col]      # > 0: assets too sensitive
                if over <= 0:
                    continue
                idx = np.nonzero(cashinst & (h['ccy'] == cc) & (nearest == j))[0]
                left = h['free'][idx] - B.sold[idx]
                per = -(left * h['kr'][idx, col]).sum()            # risk removed by selling all
                if per > 0:
                    f = min(1.0, (over + 0.5 * band[col]) / per)
                    s0 = B.sold.copy()
                    B.sell_discretionary(idx, f * left)
                    v = float(np.maximum(B.sold - s0, 0.0) @ h['absinv'])
                    k = f'{cc}:{int(KEY_MONTHS[j])}'
                    krs['by_key'][k] = krs['by_key'].get(k, 0.0) + v
    krs = dict(by_key={}, mode='bonds' if kr_by_bonds else 'swaps', bond_sales=0.0, bond_bidoffer=0.0,
               swap_notional=0.0, swap_bidoffer=0.0, margin_sales=0.0, swap_unwound=0.0,
               purchases_held_back=0.0, purchases_given_back=0.0, hold_back_rounds=0,
               hold_back_capped=False, overlay_rounds=0, overlay_capped=False)

    def _kr_sold(before):
        d = np.maximum(B.sold - before, 0.0)
        krs['bond_sales'] += float(d @ h['absinv'])
        krs['bond_bidoffer'] += float(d @ h['cost_cash'])
    if rebalance and kr_by_bonds:
        s0 = B.sold.copy()
        kr_sales()
        _kr_sold(s0)
    # ------------------------------------------------------------------ 3. shortfall sales
    # (run after the swap netting below: an unwound swap changes the buffer they are sized on)
    trace = [('after rebalancing', B.cash.copy(), targets().copy())]
    order = [rep] + [x for x in range(C) if x != rep]

    def shortfall_sales():
        target = targets()                   # after rebalancing (sales change the ladder)
        for _ in range(4):                     # sales lower receipts, so the ladder may need more
            if np.all(B.cash >= target - 1e-9 * max(1.0, float(np.abs(target).max()))):
                break
            if p.fx_conversion and C > 1:
                _fx_fill(B, target, C)
            for cc in range(C):
                short = target[cc] - B.cash[cc]
                if short > 0:
                    _sell_for(B, np.nonzero(cashinst & (h['ccy'] == cc))[0], short, sale_mode,
                              hash_h)
            if p.fx_conversion and C > 1:      # a shortfall left: other currencies' assets
                for cc in order:
                    for o in order:
                        short = target[cc] - B.cash[cc]
                        if o == cc or short <= 1e-9:
                            continue
                        spare = max(B.cash[o] - target[o], 0.0)
                        want = short * fx[cc] / fx[o] / (1 - p.fx_cost)
                        if want > spare:
                            _sell_for(B, np.nonzero(cashinst & (h['ccy'] == o))[0], want - spare,
                                      sale_mode, hash_h)
                        B.convert(o, cc, min(want, max(B.cash[o] - target[o], 0.0)))
            target = targets()
    # ------------------------------------------------------------------ 4. purchases by ladder
    live = np.asarray(cands.ev.live, bool)[c['row']]
    lim = p.fx_exposure_max * base
    fwd = np.nonzero((c['kind'] == 3) & live)[0]

    def lad_cap(li, cash, lad):
        """Most units of an action changing the ladder's receipts by ``li`` a unit that keep
        cash + receipts >= the ladder need in every bucket of the book ``cash`` / ``lad``."""
        room = (np.repeat(cash, nb) + lad - need.ravel())
        neg = li < -1e-15
        return float(np.min(np.maximum(room[neg], 0.0) / -li[neg])) if neg.any() else np.inf

    def ladder_cap(i):
        """Most units of candidate i that keep cash + receipts >= the ladder need."""
        return lad_cap(c['lad'][i], B.cash, B.lad)

    def hedges():
        """[(forward, units)] for each foreign currency whose exposure exceeds its limit."""
        out = []
        for f in range(C):
            if f == rep or not len(fwd):
                continue
            e = B.vccy[f] + B.cash[f] * fx[f] - D.ccys['liab_v'][f]
            i = _forward(c, fwd, f, rep, -np.sign(e)) if abs(e) > lim else None
            if i is not None:
                out.append((i, min((abs(e) - 0.5 * lim) / max(abs(c['vccy'][i, f]), 1e-12),
                                   ladder_cap(i))))
        return out
    def room():
        """Cash available to the margin buffer, reporting: the target is max(ladder, floor +
        buffer) (``targets``), so the buffer may use the cash above the floor -- the ladder's
        cash counts towards floor + buffer too -- as long as each currency's ladder is held
        (fifth review F1: this subtracted the ladder and then the whole buffer, ladder +
        buffer, and the rule sold about 15x the margin its swaps needed).  All currencies'
        cash counts, less each currency's shortfall below its own ladder (sixth check m7: it
        was a jump to 0 when the reporting currency was below its ladder, and m2: foreign
        cash above its ladder was not counted, so the margin sale overshot by it)."""
        t0 = np.maximum(need - B.lad.reshape(C, nb), 0.0).max(1) * 1.001
        short = float(np.maximum(t0 - B.cash, 0.0) @ fx)       # ladders the cash does not meet
        return max(float(B.cash @ fx) - floor * 1.0001 - short, 0.0) / 1.0001

    held_irs = np.nonzero(h['deriv'] & (h['kind'] == 1))[0] if h.n else np.zeros(0, int)
    near_h = (np.argmin(np.abs(np.maximum(h['last'] - D.as_of, 0)[:, None]
                               - KEY_MONTHS[None, :]), axis=1) if h.n else np.zeros(0, int))

    tenor_c = D.cands.book.u_tenor[c['row']]
    near_c = np.argmin(np.abs(np.asarray(tenor_c, float)[:, None] - KEY_MONTHS[None, :]), axis=1)
    # this decision's own swap trades by (currency, key) column: [kind, index, units] with kind
    # 'sell' (an unwind) or 'buy' -- the overlay nets against them (sixth check m1)
    ledger = {}
    margin_sold = np.zeros(h.n)                   # units sold for margin in this decision
    # why the last plan left a key's gap open ('ladder', 'notional', 'no swap'), and the keys
    # whose swaps the last execution cut for the margin room: the gap left is reported by cause
    plan_why, room_cut = {}, set()
    # the key rates of the last plan's simulated book (ninth check: a key that plan closed
    # through swaps at other keys, which the execution cut for the margin room, is left for
    # the margin room -- W1 run 0, month 35, key 1:24 was labelled 'other')
    plan_kr = [None]
    traded = [0.0]                              # swap notional traded, gross (the overlay stop)
    bought = []                                 # this decision's bond purchases, in order
    unbought = []                               # and what hold_back undid of them, in order

    def risk(kind, i, col):
        """Change of key-rate risk at ``col`` per unit of an action."""
        if kind in ('sell', 'unsell'):
            e = -h['sgn'][i] * h['kr'][i, col]
            return e if kind == 'sell' else -e
        e = c['kr'][i, col]
        return e if kind == 'buy' else -e

    def col_of(kind, i):
        if kind in ('sell', 'unsell'):
            return int(h['ccy'][i]) * J + int(near_h[i])
        return int(c['ccy'][i]) * J + int(near_c[i])

    def plan_swaps(over_only, passes=None):
        """[(kind, index, units)] closing key-rate gaps beyond the band (``over_only``: only
        where the assets are too sensitive), keys from the longest, on a simulated book and
        repeated until no key needs a trade (a swap moves the other keys' risk too: the
        sixth check's m2 -- a shorter key's swap put a longer key back over its band).  At each
        (currency, key) one direction per decision (sixth check m1): this decision's own swap
        trades there that run against the gap are undone first ('unsell' an unwind, 'unbuy' a
        purchase), then held swaps whose risk runs the other way are unwound (fifth review
        F1b), then par swaps at the key tenor are struck, within the derivative notional limit
        and the ladder.  The plan is netted per instrument."""
        if passes is None:
            # 'bonds' (the earlier rule): its final overlay planned each key once
            passes = 1 if kr_by_bonds else 6
        sim_kr = B.kr.copy()
        sim_sold = B.sold.copy()
        # the ladder on the simulated book (seventh check m3: each pass re-applied the ladder
        # cap of the real book, so a capped key re-bought its cap every pass)
        sim_cash, sim_lad = B.cash.copy(), B.lad.copy()
        sim_led = {k: [list(e) for e in v] for k, v in ledger.items()}
        net = {}                                         # ('sell' | 'buy', index) -> units
        notional_left = p.deriv_notional_max * base - float(h['absq'] @ h['notional']) \
            - sum(abs(u) * c['notional'][i] for i, u in B.buys.items()) \
            + float(B.sold @ h['notional'])
        sw = np.nonzero((c['kind'] == 1) & live)[0]

        def act(kind_, i, v, col):
            nonlocal notional_left
            base_ = 'sell' if kind_ in ('sell', 'unsell') else 'buy'
            sg = 1.0 if kind_ in ('sell', 'buy') else -1.0
            net[(base_, i)] = net.get((base_, i), 0.0) + sg * v
            if base_ == 'sell':
                sim_kr[:] += sg * v * (-h['sgn'][i] * h['kr'][i])
                sim_sold[i] += sg * v
                notional_left += sg * v * h['notional'][i]
                sim_lad[:] -= sg * v * h['sgn'][i] * h['lad'][i]
                sim_cash[int(h['ccy'][i])] += sg * v * h['proceeds'][i]
            else:
                sim_kr[:] += sg * v * c['kr'][i]
                notional_left -= sg * v * c['notional'][i]
                sim_lad[:] += sg * v * c['lad'][i]
                sim_cash[int(c['ccy'][i])] -= sg * v * c['price'][i]
            led = sim_led.setdefault(col, [])
            if sg > 0:
                led.append([base_, i, v])
            else:
                for e in led:
                    if e[0] == base_ and e[1] == i and v > 0:
                        d_ = min(e[2], v)
                        e[2] -= d_
                        v -= d_

        plan_why.clear()
        for _ in range(passes):
            moved = False
            for cc in range(C):
                for j in range(J - 1, -1, -1):
                    col = cc * J + j
                    plan_why.pop(col, None)
                    gap = D.L_kr[col] - sim_kr[col]
                    if abs(gap) <= band[col] or (over_only and gap <= band[col]):
                        continue
                    # purchases undone before unwinds: a held swap goes before a new one
                    cut = False
                    for kind_, i, u in sorted(sim_led.get(col, []),
                                              key=lambda e: (e[0] != 'buy', -e[2])):
                        if abs(gap) <= 1e-9 or u <= 1e-12:
                            continue
                        back = 'unsell' if kind_ == 'sell' else 'unbuy'
                        e = risk(back, i, col)
                        if np.sign(e) != np.sign(gap) or e == 0:
                            continue
                        # within the ladder (seventh check m3): undoing a trade changes the
                        # receipts too
                        li = (h['sgn'][i] * h['lad'][i] if back == 'unsell'
                              else -c['lad'][i])
                        full = min(u, gap / e)
                        v = min(full, lad_cap(li, sim_cash, sim_lad))
                        cut |= v < full * (1 - 1e-9)
                        if v > 1e-12:
                            act(back, i, v, col)
                            gap -= v * e
                            moved = True
                    if cut:
                        # the ladder holds this decision's own trade: nothing struck against it
                        # at the key (one direction a key)
                        plan_why[col] = 'ladder'
                        continue
                    if abs(gap) <= 0.5 * band[col]:
                        continue
                    if len(held_irs) and not kr_by_bonds:
                        hi = held_irs[(h['ccy'][held_irs] == cc) & (near_h[held_irs] == j)]
                        left = h['free'][hi] - sim_sold[hi]
                        e = -h['sgn'][hi] * h['kr'][hi, col]
                        ok = (left > 1e-12) & (np.sign(e) == np.sign(gap)) & (e != 0)
                        for k in hi[ok][np.argsort(-np.abs(e[ok]), kind='stable')]:
                            if abs(gap) <= 1e-9:
                                break
                            ek = -h['sgn'][k] * h['kr'][k, col]
                            full = min(h['free'][k] - sim_sold[k], gap / ek)
                            # within the ladder, like the other actions (eighth check m-5): an
                            # unwind gives up the swap's receipts
                            u = min(full, lad_cap(-h['sgn'][k] * h['lad'][k], sim_cash, sim_lad))
                            if u < full * (1 - 1e-9):
                                plan_why[col] = 'ladder'
                            if u > 1e-12:
                                act('sell', int(k), float(u), col)
                                gap -= u * ek
                                moved = True
                    if abs(gap) <= 0.5 * band[col]:
                        continue
                    if notional_left <= 0:
                        plan_why[col] = 'notional'
                        continue
                    # the par swap at the key tenor (within six months: a candidate starts at
                    # the node's spot date, so its term in months may differ from the key)
                    cand = sw[(c['ccy'][sw] == cc) & (np.abs(tenor_c[sw] - KEY_MONTHS[j]) <= 6)]
                    cand = cand[np.sign(c['kr'][cand, col]) == np.sign(gap)]
                    if not len(cand):
                        plan_why[col] = 'no swap'
                        continue
                    i = int(cand[np.lexsort((c['hash'][cand], c['netting'][cand]))[0]])
                    full = gap / c['kr'][i, col]
                    b_not = notional_left / max(c['notional'][i], 1e-12)
                    b_lad = lad_cap(c['lad'][i], sim_cash, sim_lad)
                    want = min(full, b_not, b_lad)
                    if want < full * (1 - 1e-9):
                        plan_why[col] = 'ladder' if b_lad <= b_not else 'notional'
                    if want > 1e-9:
                        act('buy', i, float(want), col)
                        moved = True
            if not moved:
                break
        out = []
        # in the order the keys first traded them (longest key first): where the plan does not
        # fit the room, each swap is capped in turn, so the order is the priority
        for (base_, i), v in net.items():
            if abs(v) <= 1e-12:
                continue
            if base_ == 'sell':
                out.append(('sell' if v > 0 else 'unsell', int(i), float(abs(v))))
            else:
                out.append(('buy' if v > 0 else 'unbuy', int(i), float(abs(v))))
        # undo and unwind (margin released) before striking (a stable sort: key order kept)
        out.sort(key=lambda x: x[0] == 'buy')
        plan_kr[0] = sim_kr.copy()
        return out

    def effect(kind, i, x):
        """(margin change [table, index, units], reporting cash change) of ``x`` units."""
        if kind in ('sell', 'unsell'):
            sg = 1.0 if kind == 'sell' else -1.0
            cc = int(h['ccy'][i])
            dc = sg * x * h['proceeds'][i] * fx[cc]
            return (h, i, -h['sgn'][i] * sg * x), (dc if cc == rep else min(dc, 0.0))
        sg = 1.0 if kind == 'buy' else -1.0
        cc = int(c['ccy'][i])
        dc = -sg * x * c['price'][i] * fx[cc]
        return (c, i, sg * x), (dc if cc == rep else min(dc, 0.0))

    def plan_margin(plan_):
        """(the requirement the plan adds beyond the cash available to the margin -- the
        buffer after it less the room and the cash the plan itself brings or takes: a
        purchase's price with its fee, an unwind's proceeds net of its cost (sixth check m2: an
        unwind's cost was counted again as a fee) --, the cash it takes)."""
        tmp = B.margin.copy()
        dcash = 0.0
        for kind_, i, u in plan_:
            (tab, ii, dq), dc = effect(kind_, i, u)
            tmp.add(tab, np.array([ii]), np.array([dq]))
            dcash += dc
        return tmp.buffer() - room() - dcash, -dcash

    def action_cap(kind, i, u):
        """Most of ``u`` units of an action that keep the buffer within the cash above the
        floor -- or, where the headroom is already short, do not make it shorter; the headroom
        is concave in the units, bisected (a purchase: ``_Margin.cap``)."""
        if kind == 'buy':
            return min(u, B.margin.cap(c, i, room(), c['cost'][i]))

        def head(x):
            (tab, ii, dq), dc = effect(kind, i, x)
            tmp = B.margin.copy()
            tmp.add(tab, np.array([ii]), np.array([dq]))
            return room() + dc - tmp.buffer()
        floor_h = min(head(0.0), 0.0)
        if head(u) >= floor_h:
            return u
        lo, hi = 0.0, u
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if head(mid) >= floor_h else (lo, mid)
        return lo

    def book(kind_, i, u):
        """Execute one action and keep the ledger."""
        col = col_of(kind_, i)
        led = ledger.setdefault(col, [])
        traded[0] += u * (h['notional'][i] if kind_ in ('sell', 'unsell') else c['notional'][i])
        if kind_ == 'sell':
            B.sell(np.array([i]), np.array([u]))
            krs['swap_unwound'] += u * h['notional'][i]
            krs['swap_bidoffer'] += u * h['cost_deriv'][i]
            led.append(['sell', i, u])
        elif kind_ == 'unsell':
            B.unsell(np.array([i]), np.array([u]))
            krs['swap_unwound'] -= u * h['notional'][i]
            krs['swap_bidoffer'] -= u * h['cost_deriv'][i]
            _take(led, 'sell', i, u)
        elif kind_ == 'buy':
            cc = int(c['ccy'][i])
            fee = u * c['cost'][i] / fx[cc]
            if B.cash[cc] < fee and cc != rep:              # pay the fee in its currency
                B.convert(rep, cc, (fee - B.cash[cc]) * fx[cc] / fx[rep] / (1 - p.fx_cost))
            B.buy(i, u)
            krs['swap_notional'] += u * c['notional'][i]
            krs['swap_bidoffer'] += u * c['cost_deriv'][i]
            led.append(['buy', i, u])
        else:
            B.unbuy(i, u)
            krs['swap_notional'] -= u * c['notional'][i]
            krs['swap_bidoffer'] -= u * c['cost_deriv'][i]
            _take(led, 'buy', i, u)

    def _take(led, kind_, i, u):
        for e in led:
            if e[0] == kind_ and e[1] == i and u > 0:
                d_ = min(e[2], u)
                e[2] -= d_
                u -= d_

    def raise_margin(plan_):
        """Sell cash instruments of the reporting currency for the margin the plan needs beyond
        the cash available, once, re-measured (the sale's own bid-offer and relief) and a hair
        (1e-9 of the room) beyond the measure, so rounding cannot leave the plan a few 1e-12
        short of fitting -- a merged and an unmerged book must take the same branch.  Returns
        whether the plan fits."""
        short, _ = plan_margin(plan_)
        eps = 1e-9 * max(room(), 1.0)
        for _ in range(3):
            if short <= 0:
                break
            # (no bond purchase precedes this: raise_margin runs before the purchases, and
            # the final overlay only holds purchases back -- eighth check m-9 removed a guard
            # that could not fire)
            s0 = B.sold.copy()
            _sell_for(B, np.nonzero(cashinst & (h['ccy'] == rep))[0], (short + eps) / fx[rep],
                      sale_mode, hash_h)
            d_ = np.maximum(B.sold - s0, 0.0)
            margin_sold[:] += d_
            krs['margin_sales'] += float(d_ @ h['absinv'])
            krs['bond_bidoffer'] += float(d_ @ h['cost_cash'])
            short, _ = plan_margin(plan_)
        return short <= 0

    def give_back():
        """Undo the part of this decision's margin sale the book no longer needs (the bonds
        sold for margin move the key rates, and the round that follows may release margin):
        the margin-sold units bought back pro rata, re-measured."""
        for _ in range(3):
            excess = -plan_margin([])[0]
            idx = np.nonzero(margin_sold > 1e-12)[0]
            if excess <= 1e-9 * max(room(), 1.0) or not len(idx):
                return
            val = float(margin_sold[idx] @ h['proceeds'][idx]) * fx[rep]
            f = min(1.0, excess / val) if val > 0 else 0.0
            u = f * margin_sold[idx]
            B.unsell(idx, u)
            margin_sold[idx] -= u
            krs['margin_sales'] -= float(u @ h['absinv'][idx])
            krs['bond_bidoffer'] -= float(u @ h['cost_cash'][idx])

    def execute(plan_, fits=None):
        """Execute a plan in order; unless it fits the cash above the floor, each action is
        capped by the margin headroom (``action_cap``)."""
        if fits is None:
            fits = plan_margin(plan_)[0] <= 0
        short_cols = set()                  # a key whose unwinds the room cut short
        room_cut.clear()
        for kind_, i, u in plan_:
            u0 = u
            u = u if fits else action_cap(kind_, i, u)
            if u < u0 * (1 - 1e-9):
                room_cut.add(col_of(kind_, i))
            if kind_ == 'buy' and col_of(kind_, i) in short_cols:
                room_cut.add(col_of(kind_, i))
                continue                    # no new swap where a held one could still go
            if kind_ in ('sell', 'unsell', 'unbuy') and u < u0 * (1 - 1e-9):
                short_cols.add(col_of(kind_, i))
            if u > 1e-12:
                book(kind_, i, u)

    if p.allow_derivatives and not kr_by_bonds:
        # fifth review F1b: held swaps whose risk runs against a key-rate gap beyond the band
        # are unwound first -- before the liquidity sales are sized, since an unwind changes
        # the buffer (on the hedged fixture position the overlay unwound the payer after the
        # sales had raised its 1.1M buffer, and the cash sat idle)
        execute([x for x in plan_swaps(False) if x[0] == 'sell'], fits=False)
    shortfall_sales()
    target = targets()
    trace.append(('after shortfall sales', B.cash.copy(), target.copy()))
    if p.allow_derivatives:                      # reserve the stressed VM of a swap overlay
        target[rep] += p.vm_stress_bp * float(np.abs(D.L_kr - B.kr).sum()) / KR_SCALE / fx[rep]
    if rebalance and not kr_by_bonds and p.allow_derivatives:
        # key-rate rebalancing by swaps (fourth round), sized as one netted plan (sixth check
        # m2): the swaps for every gap -- payers where the assets are too sensitive, receivers
        # where they are not, each key netted against this decision's own trades -- and the
        # margin of that whole plan raised once, before any purchase.  The part where the
        # assets are too sensitive is struck now; the rest after the purchases (which may close
        # it with bonds), within the margin held back for it -- never by a later sale
        # struck whole if the reporting currency's cash instruments can raise its margin (else
        # each swap within the room); the margin raised once on the book as it then is (sixth
        # check m2: it was raised for the first swaps alone, before the receivers and the bond
        # sales lowered it); the bonds sold for margin move the key rates too, so the plan is
        # redone on the new book (at most three rounds; the rounds net: one direction a key)
        cap_ = np.nonzero(cashinst & (h['ccy'] == rep))[0]

        def strike(over_only):
            plan_all = plan_swaps(over_only)
            if plan_all:
                sellable = float(((h['free'][cap_] - B.sold[cap_]) * h['proceeds'][cap_])
                                 .sum()) * fx[rep]
                execute(plan_all, fits=plan_margin(plan_all)[0] <= 0.99 * sellable)
            return bool(plan_all)
        # where the assets are too sensitive, before any purchase (rounds: a swap moves the
        # other keys' risk too)
        for _ in range(3):
            if not strike(True):
                break
        # what the swaps could not close (notional limit, margin room, no swap at the key):
        # bonds nearest the key sold, reported -- before the purchases
        s0 = B.sold.copy()
        kr_sales()
        _kr_sold(s0)
        # the margin, once, on the decision's netted plan (sixth check m2): when the whole
        # plan -- with the receivers the remaining gaps need, which may release margin -- still
        # needs more than the cash above the floor, nothing will be bought, so those swaps are
        # struck now too and the margin is raised on the book they leave; the bonds sold for it
        # move the key rates, so one more round follows, and what the book then no longer
        # needs is bought back (``give_back``)
        if plan_margin(plan_swaps(False))[0] > 0:
            for _ in range(3):
                if not strike(False):
                    break
            raise_margin([])
            if strike(False):
                raise_margin([])
            give_back()
        target = targets()                  # the swaps' margin buffer is held before buying
        target[rep] += p.vm_stress_bp * float(np.abs(D.L_kr - B.kr).sum()) / KR_SCALE / fx[rep]
        if krs['margin_sales'] > 0:
            # a decision that sold for margin buys nothing with it (fifth review F1): what the
            # re-measured sale left over stays in cash (``margin_excess``)
            target = np.maximum(target, B.cash)
        trace.append(('after key-rate swaps', B.cash.copy(), target.copy()))
    # reserve the margin buffer and fees of the FX hedge (step 5) before buying
    # and the cash its settlement takes from the ladder, by currency
    tmp, fees = B.margin.copy(), 0.0
    for i, u in hedges():
        tmp.add(c, np.array([i]), np.array([u]))
        fees += u * c['cost'][i]
        target += u * np.maximum(-c['lad'][i].reshape(C, nb), 0.0).max(1)
    extra = tmp.buffer() - B.margin.buffer() + fees
    if extra > 0:
        target[rep] += extra / fx[rep]
    budget = np.maximum(B.cash - target, 0.0)
    if p.fx_conversion and C > 1:
        lv = D.ccys['liab_v']
        want = (lv / lv.sum() * float(budget @ fx) / fx) if lv.sum() > 0 else budget.copy()
        for a_ in range(C):
            for o in range(C):
                if o != a_ and budget[a_] < want[a_] and budget[o] > want[o]:
                    amt = min(budget[o] - want[o], (want[a_] - budget[a_]) * fx[a_] / fx[o])
                    B.convert(o, a_, amt)
                    budget[o] -= amt
                    budget[a_] += amt * fx[o] / fx[a_] * (1 - p.fx_cost)
    bonds = np.nonzero((c['kind'] == 0) & live)[0]
    spread = np.where(np.abs(c['v']) > 0, c['carry'] / np.maximum(np.abs(c['v']), 1e-12), 0.0)
    tenor = D.cands.book.u_tenor[c['row']]
    pref = lambda ix: ix[np.lexsort((c['hash'][ix], c['issuer'][ix], -spread[ix]))]

    def headroom(i):
        out = np.inf
        for attr in lims:
            k = int(c[attr][i])
            out = min(out, _cap(lims, attr, k, base) - B.inv[attr].get(k, 0.0))
        return max(out, 0.0)

    def size(i, u):
        price = c['price'][i]
        cc = int(c['ccy'][i])
        inv = max(c['inv'][i], 1e-12)
        return min(u, (B.cash[cc] - target[cc]) / price, headroom(i) / inv,
                   B.turnover_left / inv)

    k_names = max(1, int(getattr(p, 'buy_names', 1)))
    for cc in range(C):
        cb = bonds[c['ccy'][bonds] == cc]
        for j in range(J - 1, -1, -1):
            col = cc * J + j
            near = pref(cb[np.abs(tenor[cb] - KEY_MONTHS[j]) <= 12])
            near = near[c['kr'][near, col] < 0]
            n_left = min(k_names, len(near))
            for i in near:
                gap = D.L_kr[col] - B.kr[col]                   # < 0: need more asset risk
                if (gap > -band[col] or B.cash[cc] - target[cc] <= 1e-9
                        or B.turnover_left <= 0):
                    break
                per = c['kr'][i, col]
                # spread the purchase over ``buy_names`` names (diversification setting)
                u = size(i, gap / per / max(n_left, 1))
                if u > 1e-9:
                    B.buy(i, u)
                    bought.append([int(i), float(u)])
                    n_left = max(n_left - 1, 1)
        lo_t, hi_t = getattr(p, 'rest_tenor', (36, 84))
        rest = pref(cb[(tenor[cb] >= lo_t) & (tenor[cb] <= hi_t)])
        n_left = min(k_names, len(rest))
        for i in rest:
            if B.cash[cc] - target[cc] <= 1e-6 or B.turnover_left <= 0:
                break
            u = size(i, (B.cash[cc] - target[cc]) / c['price'][i] / max(n_left, 1)
                     if k_names > 1 else np.inf)
            if u > 1e-9:
                B.buy(i, u)
                bought.append([int(i), float(u)])
                n_left = max(n_left - 1, 1)
    trace.append(('after purchases', B.cash.copy(), target.copy()))

    def hold_back():
        """The margin of the overlay that follows the purchases, held back from them (seventh
        check M1: the purchases spent the room, the bonds they bought moved the key rates, and
        the overlay's swaps were then capped to nothing -- a few units of margin left key-rate
        gaps of millions open): while the post-purchase plan needs more than the cash above
        the floor, this decision's own bond purchases are undone, the last first, for that
        cash (an 'unbuy': no sale, no bid-offer -- the decision buys that much less), and the
        plan is re-made on the book they leave (undoing a purchase moves the key rates too).
        It converges geometrically (22-28x a round on the fixture) and runs until the plan
        fits; the rounds are reported (``hold_back_rounds``), and ``hold_back_capped`` if the
        safety cap of 40 ever ends it (eighth check m-10)."""
        for rnd in range(40):
            short, _ = plan_margin(plan_swaps(False))
            if short <= 0 or not bought:
                krs['hold_back_rounds'] = max(krs['hold_back_rounds'], rnd)
                return
            want = short * (1 + 1e-6) + 1e-9 * max(room(), 1.0)
            for e in reversed(bought):
                i, u = e
                if u <= 1e-12:
                    continue
                per = c['price'][i] * fx[int(c['ccy'][i])]      # reporting cash a unit returns
                x = min(u, want / max(per, 1e-12))
                B.unbuy(i, x)
                e[1] -= x
                unbought.append([int(i), float(x)])
                krs['purchases_held_back'] += x * per
                want -= x * per
                if want <= 0:
                    break
            while bought and bought[-1][1] <= 1e-12:
                bought.pop()
        krs['hold_back_rounds'] = 40
        krs['hold_back_capped'] = True

    def give_back_purchases():
        """What the re-made plan no longer needs of the cash held back is bought again (eighth
        check m-6: the held-back cash was sized on the first round's plan, and up to 605 sat
        idle): the units undone last are bought first, up to the cash above the requirement of
        the plan; then held back again for whatever that purchase moves (``hold_back``)."""
        for _ in range(3):
            if not unbought:
                return
            excess = -plan_margin(plan_swaps(False))[0]
            if excess <= 1e-9 * max(room(), 1.0):
                return
            want = excess * (1 - 1e-6)
            while unbought and want > 0:
                i, x = unbought[-1]
                per = c['price'][i] * fx[int(c['ccy'][i])]
                y = min(x, want / max(per, 1e-12))
                B.buy(i, y)
                bought.append([i, y])
                krs['purchases_held_back'] -= y * per
                krs['purchases_given_back'] += y * per
                want -= y * per
                if y >= x * (1 - 1e-12):
                    unbought.pop()
                else:
                    unbought[-1][1] -= y
            hold_back()

    # ------------------------------------------------------------------ 5. FX hedge, swaps
    for i, u in hedges():
        u = min(u, B.margin.cap(c, i, room(), c['cost'][i]))
        if u > 1e-9:
            B.buy(i, u)
    if p.allow_derivatives:
        # within the room, no sale after a purchase; repeated while the overlay still trades
        # (a swap moves the other keys too: in the 'bonds' setting the plan makes one pass)
        # ninth check m2: a round that trades less than 1e-8 of the base in swap notional, gross
        # (struck, unwound and undone alike), ends it (run 24 month 23 traded 0.001 units in each
        # of rounds 2-6); the rounds are reported, and ``overlay_capped`` if the last round still
        # traded
        rounds = int(getattr(p, 'overlay_rounds', 6))
        for rnd in range(rounds):
            hold_back()
            give_back_purchases()
            plan_ = plan_swaps(False)
            if not plan_:
                break
            n0 = traded[0]
            execute(plan_)
            krs['overlay_rounds'] = rnd + 1
            if traded[0] - n0 <= 1e-8 * base:       # the round traded (gross) below 1e-8 x base
                break
        else:
            krs['overlay_capped'] = bool(rounds)
    # what the margin sales left above the requirement (sixth check m2: they are sized on the
    # decision's netted plan, so ~0 whenever they happened)
    t_end = targets()
    krs['margin_excess'] = float(max(float(B.cash @ fx) - float(t_end @ fx), 0.0)) \
        if krs['margin_sales'] > 0 else 0.0
    trace.append(('after overlay', B.cash.copy(), target.copy()))
    # the key-rate risk left beyond the band (the swaps limited by the notional limit, the
    # ladder's cash or the margin room; no swap at the key), by key -- reported
    # the ladder the plan leaves short (cash + receipts below the need, worst bucket of each
    # currency, reporting): the swaps are capped by it (seventh check m3)
    lad_room = (np.repeat(B.cash, nb) + B.lad - need.ravel()).reshape(C, nb)
    krs['ladder_short'] = float(np.maximum(-lad_room.min(1), 0.0) @ fx)
    gap = D.L_kr - B.kr
    beyond = np.maximum(np.abs(gap) - band, 0.0)
    krs['gap_left'] = {f'{cc}:{int(KEY_MONTHS[j])}': float(beyond[cc * J + j])
                       for cc in range(C) for j in range(J) if beyond[cc * J + j] > 1e-9}
    # and why (seventh check M1): the margin room (the last overlay's swaps cut by it), the
    # ladder, the notional limit, no swap at the key, or 'other' (not planned: a key the
    # overlay does not trade in this setting, or one closed within its band and moved since)
    sw_all = np.nonzero((c['kind'] == 1) & live)[0]
    nl_end = p.deriv_notional_max * base - float(h['absq'] @ h['notional']) \
        - sum(abs(u) * c['notional'][i] for i, u in B.buys.items()) + float(B.sold @ h['notional'])

    def cause_now(cc, j):
        """A key the last plan left without a reason ('other'): the cap that binds the par swap
        at the key on the final book -- the ladder, the notional left, the margin room -- the
        tightest one first (eighth check m-4: such keys were labelled 'other' while the margin
        bound)."""
        col = cc * J + j
        g = gap[col]
        cand = sw_all[(c['ccy'][sw_all] == cc) & (np.abs(tenor_c[sw_all] - KEY_MONTHS[j]) <= 6)]
        cand = cand[np.sign(c['kr'][cand, col]) == np.sign(g)]
        if not len(cand):
            return 'no swap'
        i = int(cand[np.lexsort((c['hash'][cand], c['netting'][cand]))[0]])
        need = (abs(g) - 0.5 * band[col]) / max(abs(c['kr'][i, col]), 1e-300)
        caps = {'ladder': ladder_cap(i), 'notional': nl_end / max(c['notional'][i], 1e-12),
                'margin room': B.margin.cap(c, i, room(), c['cost'][i])}
        tight = sorted((v / need, k) for k, v in caps.items() if v < need * (1 - 1e-9))
        return tight[0][1] if tight else 'other'

    krs['gap_cause'] = {}
    krs['closed_by_cut_keys'] = []      # 'margin room' through the swaps at other keys
    for cc in range(C):
        for j in range(J):
            col = cc * J + j
            if beyond[col] <= 1e-9:
                continue
            why = 'margin room' if col in room_cut else plan_why.get(col, 'other')
            if why == 'other' and room_cut and plan_kr[0] is not None \
                    and abs(D.L_kr[col] - plan_kr[0][col]) <= band[col]:
                why = 'margin room'     # closed by swaps at other keys the room cut
                krs['closed_by_cut_keys'].append(f'{cc}:{int(KEY_MONTHS[j])}')
            krs['gap_cause'][f'{cc}:{int(KEY_MONTHS[j])}'] = why if why != 'other' \
                else cause_now(cc, j)
    # the bond purchases the decision kept (reporting): with a gap left for the margin room
    # there are none -- they were held back for it (``hold_back``)
    krs['bond_purchases_kept'] = float(sum(u * c['price'][i] * fx[int(c['ccy'][i])]
                                           for i, u in bought))
    B.kr_rebalance = krs
    B.trace = trace
    return _plan(B, D, p, state, mkt, sale_mode)


def _forward(c, fwd, f, rep, side):
    """The forward (by its legs' value by currency) that is long (``side`` > 0) or short
    currency ``f`` against the reporting currency and nothing else; ties by the terms hash."""
    v = c['vccy'][fwd]
    others = np.delete(v, [f, rep], axis=1) if v.shape[1] > 2 else np.zeros((len(fwd), 0))
    ok = (np.sign(v[:, f]) == side) & (np.sign(v[:, rep]) == -side) & \
        (np.abs(others).sum(axis=1) <= 1e-12 * np.abs(v[:, f]))
    if not ok.any():
        return None
    cand = fwd[ok]
    return int(cand[np.lexsort((c['hash'][cand],))][0])


def _fx_fill(B, target, C):
    for cc in range(C):
        short = target[cc] - B.cash[cc]
        for o in range(C):
            if short <= 0 or o == cc:
                continue
            surplus = B.cash[o] - target[o]
            if surplus > 0:
                B.convert(o, cc, min(surplus, short * B.fx[cc] / B.fx[o] / (1 - B.p.fx_cost)))
                short = target[cc] - B.cash[cc]


def _held_hash(h):
    """Tie-break of held units by their stable origin id (cohort and row where created), so
    that merging cohorts does not change the plan."""
    oc = h['origin_cohort'] if 'origin_cohort' in h.attrs else h['cohort']
    orow = h['origin_row'] if 'origin_row' in h.attrs else h['row']
    hv = (oc.astype(np.uint64) * np.uint64(1000003)) ^ orow.astype(np.uint64)
    hv = (hv * np.uint64(1099511628211)) ^ (hv >> np.uint64(17))
    return hv


def _plan(B, D, p, state, mkt, sale_mode):
    h, c = D.held, D.cand
    keys = np.array(sorted(i for i, u in B.buys.items() if u > 1e-12), np.int64)
    rows = c['row'][keys] if len(keys) else np.zeros(0, np.int64)
    o = np.argsort(rows, kind='stable')
    keys, rows = keys[o], rows[o]
    bu = np.array([B.buys[i] for i in keys])
    bought = np.zeros(c.n)
    for i, u in B.buys.items():
        bought[i] += u
    hs = np.nonzero(B.sold > 1e-12)[0]
    ff = np.array([f[0] for f in B.fxconv], np.int64)
    ft = np.array([f[1] for f in B.fxconv], np.int64)
    fa = np.array([f[2] for f in B.fxconv])
    fr = D.fx[ff] / D.fx[ft] if len(ff) else np.zeros(0)
    plan = TradePlan(as_of=D.as_of, status='rule', method='rule', ncur=D.C, buy_rows=rows,
                     buy_units=bu, buy_price=c['v'][keys], buy_cash=c['vcash'][keys],
                     buy_ccy=c['ccy'][keys], sell_cohort=h['cohort'][hs], sell_row=h['row'][hs],
                     sell_units=B.sold[hs], sell_dq=-h['sgn'][hs] * B.sold[hs],
                     sell_price=h['v'][hs], sell_cash=h['vcash'][hs], sell_ccy=h['ccy'][hs],
                     fx_from=ff, fx_to=ft, fx_amount=fa, fx_rate=fr, fx_cost_rate=p.fx_cost,
                     cost=B.cost, cash_delta=B.cash - D.ccys['cash0'],
                     diagnostics=dict(n_buy=len(rows), n_sell=len(hs), sale_mode=sale_mode,
                                      buy_keys=keys, sold=B.sold, trace=B.trace,
                                      # one definition of forced sales for the rule and
                                      # the LP: min(sales, forced_need) (fourth review m6)
                                      turnover=turnover_report(D, B.sold, bought),
                                      kr_rebalance=getattr(B, 'kr_rebalance', {})),
                     inputs_digest=digest(state.q, state.cash, D.cands.ev.v, np.asarray(mkt.fx)))
    return plan


def plan_values(plan, D):
    """Any TradePlan as values of the per-unit mandate's blocks (buy over candidates, sell over
    sellable held units, fx over pairs) and units sold per held unit."""
    pos = np.searchsorted(D.cand['row'], plan.buy_rows)
    if len(pos) and not np.array_equal(D.cand['row'][np.minimum(pos, D.cand.n - 1)], plan.buy_rows):
        raise ValueError('plan buys a candidate that is not offered')
    xb = np.zeros(D.cand.n)
    np.add.at(xb, pos, plan.buy_units)
    h = D.held
    key = {(int(c), int(r)): i for i, (c, r) in enumerate(zip(h['cohort'], h['row']))}
    sold = np.zeros(h.n)
    for c, r, u in zip(plan.sell_cohort, plan.sell_row, plan.sell_units):
        sold[key[(int(c), int(r))]] += u
    sidx = h['sidx']
    ok = sidx >= 0
    if np.any(sold[~ok] > 1e-12):
        raise ValueError('the plan sells an unsellable unit')
    xs = np.zeros(D.sells.n)
    xs[sidx[ok]] = sold[ok]
    fxv = np.zeros(D.fxp.n)
    for f, t, a in zip(plan.fx_from, plan.fx_to, plan.fx_amount):
        k = int(np.nonzero((D.fxp['from'] == f) & (D.fxp['to'] == t))[0][0])
        fxv[k] += a
    return dict(buy=xb, sell=xs, fx=fxv), sold


def check(mandate, plan, D):
    """A plan against the mandate's named rows (per-unit sells; ``D`` = decision data of the
    per-unit mandate): Check object plus the key-rate gap left (sum over keys of |assets -
    liabilities|, scaled units) and the traded value."""
    md = mandate.with_params(sell_granularity='unit')
    m, V = md.build(D)
    vals, sold = plan_values(plan, D)
    chk = m.check(vals)
    h = D.held
    kr = h['q'] @ h['kr'] - (h['sgn'] * sold) @ h['kr'] + vals['buy'] @ D.cand['kr']
    chk.kr_gap = float(np.abs(D.L_kr - kr).sum())
    chk.traded = float(vals['buy'] @ D.cand['absinv'] + sold @ h['absinv'])
    return chk
