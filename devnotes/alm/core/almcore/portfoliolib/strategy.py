"""The strategy interface: one call returning a ``TradePlan``, implementations behind it.

    s = make(StrategySpec('rule' | 'mandate' | 'none', params), defaults)
    plan = s.decide(inputs, trial=0, k=0)    # at a decision date (DecisionInputs)
    plan = s.fund(q, enc, books, vals, need, haircuts, as_of, C, rep)   # any other month

* ``MandateStrategy`` (kinds 'mandate' and 'rule'): the mandate layer's decisions
  (``almcore.mandate.Decisions``, X-OPT4's inner loop).  Which decisions use the optimiser is
  the parameter ``use_optimiser``: a preset name -- 'optimiser' (every decision; the default of
  kind 'mandate'), 'rule' (never; the default of kind 'rule'), 'first_of_trial' (the first
  decision of each run or trial, the rule after it) -- or a predicate
  ``(trial, k, as_of) -> bool``.  ``trial`` is the run's id (``Run.trial_id()``), ``k`` the
  decision's index within the run (``Run.decision_index(t)``, 0 for the first), ``as_of`` the
  decision month.  ``reproducibility`` ('fast' default, 'exact') is passed to the optimiser
  (``xmandate.Decider``).  The rule: rebalancing sales to limits and key-rate bands,
  shortfall sales by fixed priority or pro rata, ladder purchases, FX hedge of foreign assets,
  par-swap overlay (predetermined, deterministic).  The optimiser: an LP on units of tradable
  units with grouped (pro rata) sells by default, per-unit sells as an option.
* ``NoTrades`` (kind 'none'): holds; only the funding rule trades.

Between decisions every strategy uses the generic funding rule (``portfoliolib.funding_sale``):
sell free units by fixed priority or pro rata until liquidity is back at the floor, net of
costs and haircuts on sale proceeds.  Eligibility and limits are the mandate's
(``Params.limits``) and the candidates' ``eligible`` column; the rule and the optimiser read
the same ones.
"""
from __future__ import annotations

import numpy as np

from .tradeplan import TradePlan, empty_plan

# The mandate's parameters a strategy passes through.  Not among them (the floor contract,
# ``decision.DecisionInputs``): X-OPT's ``min_cash_share`` (the floor is the inputs'),
# ``vm_buffer`` (the buffer mode is the inputs') and ``vm_stress_bp`` (the buffer is the
# inputs': named stresses revalued, or the model's fixed buffer -- linear x multiplier).
MANDATE_KEYS = ('kr_match', 'kr_tol_rel', 'kr_tol_abs', 'kr_penalty', 'ladder_buffer',
                'ladder_buckets', 'ladder_by_ccy', 'limits', 'fx_exposure_max',
                'deriv_notional_max', 'turnover_max', 'allow_sales', 'sell_granularity',
                'allow_derivatives', 'fx_conversion', 'fx_cost', 'cost_weight', 'carry_weight',
                'tiebreak', 'tiebreak_eps', 'buy_names', 'rest_tenor', 'cash_drag',
                'sell_pro_rata', 'tenor_max_share', 'tenor_bands', 'bidoffer_mult',
                'kr_rebalance', 'tiebreak_lex', 'overlay_rounds')

REPRODUCIBILITY = ('exact', 'fast')     # passed to the optimiser (xmandate.Decider)


class Strategy:
    kind = 'none'

    def __init__(self, params=None):
        self.params = dict(params or {})

    def decide(self, inputs, trial=0, k=0):
        """The plan at a decision (``trial``: the run's id; ``k``: the decision's index)."""
        return empty_plan(inputs.as_of, len(inputs.fx), status='none', method='none')

    def mandate(self, codes=None):
        """The mandate (X-OPT Params) from the strategy parameters.  Limits may name their
        keys and exemptions (ratings, sectors, the fixed issuers of ``Codes``): converted to
        the decision's codes here."""
        from ..mandate import Mandate, Params
        from .decision import Codes
        codes = codes or Codes()
        kw = {k: v for k, v in self.params.items() if k in MANDATE_KEYS}
        kw['vm_stress_bp'] = 0.0          # the buffer is the decision inputs' (floor contract)
        if 'limits' in kw:
            kw['limits'] = tuple(_coded(l, codes) for l in kw['limits'])
        return Mandate(params=Params(**kw))

    def reinvest(self, as_of, amount, saa, keys, price, cash_price, ccy, eligible, C, rep,
                 last_pay=None, *, labels=None, held_inv=None, base=None, fx=None, cash=None,
                 costs=None, posting=None, codes=None):
        """Monthly reinvestment (owner, 2026-12-02): ``amount`` of liquidity above the cash
        target bought in the SAA proportions from the month's small pool (``portfoliolib.saa``),
        spread over the pool's issuers in each bucket and clipped by the mandate's maximum
        shares (``limits``) on the current holdings (second review N2).  Parameters
        ``bond_cost``, ``fx_cost``, ``limits``, ``reinvest_skipped``
        ('renormalise' | 'cash'), ``reinvest_turnover`` (False: investing received cash is
        not turnover; True: at most ``turnover_max`` x base a month).  ``codes``: the
        decision's ``Codes`` (limits given by codes are matched to the labels by name).  A
        TradePlan with ``method='reinvest'``."""
        from .saa import reinvest_plan
        cap = None
        if self.params.get('reinvest_turnover', False) and base is not None:
            cap = self.params.get('turnover_max', 0.25) * base
        return reinvest_plan(as_of, amount, saa, keys, price, cash_price, ccy, eligible,
                             self.params.get('bond_cost', 0.001) if costs is None else costs,
                             C, rep,
                             last_pay=last_pay, labels=labels,
                             limits=limits_by_name(self.params.get('limits', ()),
                                                   codes if codes is not None else _codes()),
                             held_inv=held_inv, base=base,
                             turnover_cap=cap, fx=fx, fx_cost=self.params.get('fx_cost', 0.0),
                             cash=cash, skipped=self.params.get('reinvest_skipped', 'renormalise'),
                             posting=posting)

    def half_spreads(self, books, q, vals=None, fx=None, as_of=None, on='pvc', ctx=None):
        """{cohort: per-package half-spread on price}: each instrument's bid-offer (by rating;
        a contract's own ``half_spread``; ``bond_cost`` where unrated).  With ``vals`` (unit
        values), ``fx`` and ``as_of`` the derivative part's bid-offer (``decision.deriv_cost``:
        an asset swap's swap, a hedged bond's FX forward or cross-currency swap) is added as a
        rate on the value ``on`` ('pvc' for sales, 'pv' for purchases at par)."""
        from types import SimpleNamespace
        from .decision import bond_half_spread, deriv_cost, deriv_notional, deriv_annuity_cost
        st = SimpleNamespace(bond_cost=self.params.get('bond_cost', 0.001),
                             bond_half_spread=tuple(self.params.get('bond_half_spread', ())),
                             swap_cost_bp_yr=self.params.get('swap_cost_bp_yr', 0.2),
                             fx_cost=self.params.get('fx_cost', 0.0003),
                             xccy_cost_bp_yr=self.params.get('xccy_cost_bp_yr', 0.5))
        out = {}
        for d in q:
            b = books[d]
            hs = bond_half_spread(b, st)
            if vals is not None and fx is not None and as_of is not None \
                    and getattr(b, 'kind', 'legs') == 'legs' and b.npkg:
                if ctx is not None:                 # the one measure (fourth review m2)
                    cd = deriv_annuity_cost(b, ctx, st)
                else:
                    bk = getattr(b, 'book', b)
                    ten = np.asarray(bk.pk_last_month) - int(as_of) + 1
                    cd = deriv_cost(b, deriv_notional(b, fx), ten, st)
                base = np.abs(np.asarray(getattr(vals[d], on), float))
                hs = hs + np.divide(cd, base, out=np.zeros(len(cd)), where=base > 0)
            out[d] = hs
        return out

    def fund(self, q, enc, books, vals, need, haircuts, as_of, C, rep, relief=None, fx=None,
             ctx=None, relief_free=0.0):
        """Sales to raise ``need`` (reporting): a TradePlan.  ``relief``: per-unit window
        receipts given up by a sale (after a decision, the cash-flow buffer's).  ``fx``
        [C] (reporting per unit): with it a package's derivative part is unwound at its
        bid-offer too (``half_spreads``)."""
        from . import funding_sale
        hs = self.half_spreads(books, q, vals, fx, as_of, ctx=ctx)
        dq, raised, cost, hl = funding_sale(q, enc, books, vals, need, hs,
                                            self.params.get('sale_mode', 'priority'), haircuts,
                                            fx_cost=self.params.get('fx_cost', 0.0), rep=rep,
                                            relief=relief, relief_free=relief_free)
        return plan_from_dq(dq, books, vals, as_of, C, rep, cost, status='fund',
                            diagnostics=dict(need=float(need), raised=float(raised),
                                             proceeds=float(funding_sale.last_proceeds),
                                             haircut=float(hl)))


def _codes():
    from .decision import Codes
    return Codes()


def _coded(lim, codes):
    from ..mandate import Limit
    table = {'rating': codes.ratings, 'sector': codes.sectors, 'issuer': codes.issuers}.get(lim.attr)

    def c(k):
        if isinstance(k, str):
            if table is None or k not in table:
                raise KeyError(f'limit {lim.name}: no code for {k!r}')
            return table.index(k)
        return int(k)
    return Limit(lim.name, lim.attr, lim.max_share, lim.min_share,
                 tuple((c(k), lo, hi) for k, lo, hi in lim.per_key),
                 tuple(c(k) for k in lim.exempt))


def cash_relaxed(plan):
    """Whether a relaxed plan's relaxation names a row of the cash requirement (the floor and
    the buffer: ``mincash``, ``vm.*``) -- not only limits, key rates, ladders."""
    return any(str(n) == 'mincash' or str(n).startswith(('mincash[', 'mincash.', 'vm.', 'vm['))
               for n, _, _ in plan.diagnostics.get('relaxation', []))


def limits_by_name(limits, codes):
    """The limits with their keys and exemptions as names (the inverse of ``_coded``: an
    integer rating / sector / fixed-issuer code becomes its name in ``codes``; names and
    currency codes stay), for the code that matches limits to the contracts' labels -- the
    reinvestment's caps (fifth review F8: a limit given by codes clipped nothing there)."""
    from ..mandate import Limit
    out = []
    for lim in limits or ():
        table = {'rating': codes.ratings, 'sector': codes.sectors,
                 'issuer': codes.issuers}.get(lim.attr)

        def n(k, table=table):
            if table is not None and isinstance(k, (int, np.integer)) and 0 <= int(k) < len(table):
                return table[int(k)]
            return k
        out.append(Limit(lim.name, lim.attr, lim.max_share, lim.min_share,
                         tuple((n(k), lo, hi) for k, lo, hi in lim.per_key),
                         tuple(n(k) for k in lim.exempt)))
    return tuple(out)


class MandateStrategy(Strategy):
    """The mandate layer's decisions: the optimiser or the rule per decision, as the policy
    ``use_optimiser`` says (default by kind).  One ``mandate.Decisions`` per strategy object
    (that is, per run): in 'fast' reproducibility it carries the optimiser's basis from one
    decision of the run to the next."""
    kind = 'mandate'
    default_policy = 'optimiser'

    def __init__(self, params=None):
        super().__init__(params)
        self._loops = {}

    def use_optimiser(self):
        return self.params.get('use_optimiser', self.default_policy)

    def reproducibility(self):
        v = self.params.get('reproducibility', 'fast')
        if v not in REPRODUCIBILITY:
            raise ValueError(f'reproducibility must be one of {REPRODUCIBILITY}, not {v!r}')
        return v

    def decisions(self, codes=None):
        from ..mandate import Decisions
        from .decision import Codes
        codes = codes or Codes()
        d = self._loops.get(codes)
        if d is None:
            d = self._loops[codes] = Decisions(
                self.mandate(codes), self.use_optimiser(),
                reproducibility=self.reproducibility(), pricing=self.params.get('pricing', 300),
                sale_mode=self.params.get('sale_mode', 'priority'),
                rebalance=self.params.get('rebalance', True))
        return d

    def decide(self, inputs, trial=0, k=0):
        codes = inputs.settings.codes if inputs.settings is not None else None
        plan = self.decisions(codes).decide(inputs, trial=trial, k=k)
        # fourth review M1 (a setting, pending the owner): a relaxed decision measures its
        # buffer rows with purchased gains counting, so it may buy derivatives gaining under
        # every stress to shrink its measured violation.  'clip' re-decides a decision relaxed
        # on the cash requirement (rows ``mincash`` / ``vm.*``; fifth review F3a: one relaxed
        # only on limits is left as it is) with the post-trade book's stressed term capped at
        # no gain (``cap_gains``; F3b: not per unit -- a purchased hedge still offsets a held
        # derivative's loss, up to zero, and no further)
        how = self.params.get('relaxed_purchase_gains', 'count')
        if how not in ('count', 'clip'):
            raise ValueError(f"relaxed_purchase_gains must be 'count' or 'clip', not {how!r}")
        if how == 'clip' and plan.status == 'relaxed' and cash_relaxed(plan) \
                and not getattr(inputs, 'cap_gains', False):
            from dataclasses import replace
            first = plan
            plan = self.decisions(codes).decide(replace(inputs, cap_gains=True),
                                                trial=trial, k=k)
            plan.diagnostics['relaxed_clip'] = dict(
                floor_gap_counting=float(first.diagnostics.get('floor_gap', 0.0)),
                relaxation_counting=first.diagnostics.get('relaxation', []))
        return plan


class RuleStrategy(MandateStrategy):
    """Kind 'rule': the same strategy with the rule at every decision by default."""
    kind = 'rule'
    default_policy = 'rule'


class NoTrades(Strategy):
    kind = 'none'


IMPLEMENTATIONS = {'rule': RuleStrategy, 'mandate': MandateStrategy, 'none': NoTrades}


class Registry:
    """Strategy kinds by name: the core's (``IMPLEMENTATIONS``) plus those a framework
    registers, {kind: class (params) -> Strategy}.  A model holds one (``Strategy.registry``)
    and makes every run's strategy through it; nothing global is changed, so two models (or
    two frameworks) can register different kinds side by side."""

    def __init__(self, kinds=None):
        self.kinds = dict(IMPLEMENTATIONS)
        self.kinds.update(dict(kinds or {}))

    def make(self, spec, defaults=None):
        return make(spec, defaults, registry=self)

    def __repr__(self):
        return f'Registry({sorted(self.kinds)})'


def make(spec, defaults=None, registry=None):
    """A strategy object from a ``StrategySpec`` and the model's default parameters;
    ``registry``: a ``Registry`` (or {kind: class}) of the kinds known, default the core's."""
    params = dict(defaults or {})
    params.update(dict(spec.params))
    kinds = IMPLEMENTATIONS if registry is None else getattr(registry, 'kinds', registry)
    try:
        cls = kinds[spec.kind]
    except KeyError:
        raise ValueError(f'unknown strategy {spec.kind!r} (known: {tuple(kinds)})') from None
    return cls(params)


def plan_from_dq(dq, books, vals, as_of, C, rep, cost, status='fund', diagnostics=None):
    """A sales-only TradePlan from signed unit changes by cohort."""
    co, ro, su, sd, sp, sc, sccy = [], [], [], [], [], [], []
    for d in sorted(dq):
        x = dq[d]
        b = books[d]
        for p in np.nonzero(x)[0]:
            co.append(d)
            ro.append(p)
            sd.append(x[p])
            su.append(abs(x[p]))
            sp.append(vals[d].pv[p])
            sc.append(vals[d].pvc[p])
            sccy.append(int(b.pk_ccy[p]))
    c = np.zeros(C)
    c[rep] = cost
    z = np.zeros(0)
    zi = np.zeros(0, np.int64)
    return TradePlan(as_of=int(as_of), status=status, method='fund' if status == 'fund' else status,
                     ncur=C, buy_rows=zi, buy_units=z, buy_price=z, buy_cash=z, buy_ccy=zi,
                     sell_cohort=np.array(co, np.int64), sell_row=np.array(ro, np.int64),
                     sell_units=np.array(su), sell_dq=np.array(sd), sell_price=np.array(sp),
                     sell_cash=np.array(sc), sell_ccy=np.array(sccy, np.int64), fx_from=zi,
                     fx_to=zi, fx_amount=z, fx_rate=z, fx_cost_rate=0.0, cost=c,
                     cash_delta=np.zeros(C), diagnostics=diagnostics or {})
