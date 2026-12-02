"""The strategy interface: one call returning a ``TradePlan``, two implementations behind it.

    s = make(StrategySpec('rule' | 'mandate' | 'none', params), defaults)
    plan = s.decide(inputs)              # at a decision date (DecisionInputs)
    plan = s.fund(q, enc, books, vals, need, haircuts, as_of, C, rep)   # any other month

* ``RuleStrategy``: the rule that sells (``almcore.mandate.rule_decide``): rebalancing sales to
  limits and key-rate bands, shortfall sales by fixed priority or pro rata, ladder purchases,
  FX hedge of foreign assets, par-swap overlay.  The form required inside regulatory
  projections (predetermined, deterministic).
* ``MandateStrategy``: the mandate optimiser (``almcore.mandate.lp_decide``): an LP on units
  of tradable units with grouped (pro rata) sells by default, per-unit sells as an option.

Between decisions both use the generic funding rule (``portfoliolib.funding_sale``): sell
free units by fixed priority or pro rata until liquidity is back at the floor, net of costs
and haircuts on sale proceeds.  Eligibility and limits are the mandate's (``Params.limits``)
and the candidates' ``eligible`` column; both implementations read the same ones.
"""
from __future__ import annotations

import numpy as np

from .tradeplan import TradePlan, empty_plan

MANDATE_KEYS = ('kr_match', 'kr_tol_rel', 'kr_tol_abs', 'kr_penalty', 'ladder_buffer',
                'ladder_buckets', 'ladder_by_ccy', 'min_cash_share', 'vm_stress_bp',
                'vm_buffer', 'limits', 'fx_exposure_max', 'deriv_notional_max', 'turnover_max',
                'allow_sales', 'sell_granularity', 'allow_derivatives', 'fx_conversion',
                'fx_cost', 'cost_weight', 'carry_weight', 'tiebreak', 'tiebreak_eps', 'buy_names', 'rest_tenor')


OPTIMISER_AT = ('every', 'never', 'first')      # which decisions use the optimiser
REPRODUCIBILITY = {'exact': 0, 'fast': 300}    # exact: a cold full LP (bit-equal on rerun);
                                               # fast: column pricing (equal to ~1e-8)


class Strategy:
    kind = 'none'

    def __init__(self, params=None):
        self.params = dict(params or {})

    def optimiser_at(self):
        """Policy: 'every' decision uses the optimiser, 'never' (the rule at every decision), or
        'first' (the optimiser at the first decision of a run, the rule after it).  Parameter
        ``optimiser_at``; default from the kind ('mandate' -> every, 'rule' -> never)."""
        v = self.params.get('optimiser_at', {'mandate': 'every'}.get(self.kind, 'never'))
        if v not in OPTIMISER_AT:
            raise ValueError(f'optimiser_at must be one of {OPTIMISER_AT}, not {v!r}')
        return v

    def uses_optimiser(self, first):
        """Whether a decision uses the optimiser (``first``: it is the run's first decision)."""
        at = self.optimiser_at()
        return at == 'every' or (at == 'first' and first)

    def decide_any(self, inputs, first=False):
        """The one decision call: the optimiser or the rule as the policy says; both return a
        TradePlan.  Reproducibility of the optimiser: parameter ``reproducibility``."""
        if self.kind == 'none':
            return self.decide(inputs)
        if self.uses_optimiser(first):
            from ..mandate import lp_decide
            mode = self.params.get('reproducibility', 'fast')
            if mode not in REPRODUCIBILITY:
                raise ValueError(f'reproducibility must be one of {tuple(REPRODUCIBILITY)}')
            pricing = self.params.get('pricing', 300) if mode == 'fast' else 0
            return lp_decide(self.mandate(), inputs, pricing=pricing)
        from ..mandate import rule_decide
        return rule_decide(self.mandate(), inputs,
                           sale_mode=self.params.get('sale_mode', 'priority'),
                           rebalance=self.params.get('rebalance', True))

    def mandate(self, codes=None):
        """The mandate (X-OPT2 Params) from the strategy parameters.  Limits may name their
        keys and exemptions (ratings, sectors, the fixed issuers of ``Codes``): converted to
        the decision's codes here."""
        from ..mandate import Mandate, Params, Limit
        from .decision import Codes
        codes = codes or Codes()
        kw = {k: v for k, v in self.params.items() if k in MANDATE_KEYS}
        # the margin buffer setting decides what the mandate's VM rows read: named stresses
        # (the decision inputs carry their columns), the linear estimate times the multiplier,
        # or nothing
        method = self.params.get('buffer_method', 'stress')
        if method == 'linear':
            kw['vm_stress_bp'] = self.params.get('stress_bp', 150.0) * self.params.get('buffer_mult', 1.0)
        elif method in ('none', 'stress'):
            kw['vm_stress_bp'] = 0.0
        if 'limits' in kw:
            kw['limits'] = tuple(_coded(l, codes) for l in kw['limits'])
        return Mandate(params=Params(**kw))

    def decide(self, inputs):
        return empty_plan(inputs.as_of, len(inputs.fx), status='none', method='none')

    def fund(self, q, enc, books, vals, need, haircuts, as_of, C, rep):
        """Sales to raise ``need`` (reporting) between decisions: a TradePlan."""
        from . import funding_sale
        dq, raised, cost, hl = funding_sale(q, enc, books, vals, need,
                                            self.params.get('bond_cost', 0.001),
                                            self.params.get('sale_mode', 'priority'), haircuts)
        return plan_from_dq(dq, books, vals, as_of, C, rep, cost, status='fund',
                            diagnostics=dict(need=float(need), raised=float(raised),
                                             haircut=float(hl)))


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


class RuleStrategy(Strategy):
    kind = 'rule'

    def decide(self, inputs):
        from ..mandate import rule_decide
        return rule_decide(self.mandate(), inputs,
                           sale_mode=self.params.get('sale_mode', 'priority'),
                           rebalance=self.params.get('rebalance', True))


class MandateStrategy(Strategy):
    kind = 'mandate'

    def decide(self, inputs):
        from ..mandate import lp_decide
        return lp_decide(self.mandate(), inputs, pricing=self.params.get('pricing', 300))


class NoTrades(Strategy):
    kind = 'none'

    def fund(self, *a, **k):
        return super().fund(*a, **k)


class SelectingStrategy(Strategy):
    """The rule and the optimiser behind one interface, the policy ``optimiser_at`` choosing
    per decision (owner, 2026-12-02: every / never / first decision of a run)."""
    kind = 'select'

    def decide(self, inputs):
        return self.decide_any(inputs, first=False)


IMPLEMENTATIONS = {'rule': RuleStrategy, 'mandate': MandateStrategy, 'none': NoTrades,
                   'select': SelectingStrategy}


def make(spec, defaults=None):
    """A strategy object from a ``StrategySpec`` and the model's default parameters."""
    params = dict(defaults or {})
    params.update(dict(spec.params))
    try:
        cls = IMPLEMENTATIONS[spec.kind]
    except KeyError:
        raise ValueError(f'unknown strategy {spec.kind!r} (known: {tuple(IMPLEMENTATIONS)})') from None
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
