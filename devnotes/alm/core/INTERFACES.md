# CORE-1 — block interfaces as built

Every signature below is code in `almcore/` and `model/` of this directory. "Cell" means a
modelx Cell; everything else is a plain Python / Cython function. Conventions are
ARCHITECTURE §2.1: cash received > 0; asset value > 0; liability value > 0 for an obligation;
sensitivity = value(shocked) − value(base); gap = assets − liabilities. Names: `s` path id,
`v` valuation node / close, `t` month (Cell argument), `r` run id, `dm` decision month (a
Space parameter is never `t` or `u`).

## 0. Calendar

| Concept | Definition | Where |
|---|---|---|
| node `m` | last day of calendar month `m` after `base_date` (2024-12-31) | `scenariolib.node_date` |
| model month `t` | the period from node `t` to node `t + 1`; its close is node `t + 1` | portfolio, liabilities |
| `cf_month` of a flow | `u` with `node u < date ≤ node u + 1` | assetlib |
| decision at close `t` | trades at node `t + 1` | `RunSpec.is_decision(t)` |

## 1. scenariolib → marketlib (market data and derived sets)

```python
ScenarioSet(base_date, months, grid, roles: tuple[CurveRole], currencies, reporting_ccy, n_scen,
            source: s -> ScenarioPath, interp, extrap, fixings, credit_labels, meta)
monthly_grid(n)            # model-generated sets: every month, generated per path on demand
short_dense_grid()         # stored / imported sets: 107 nodes (monthly to 2y, ... annual to 50y)
derived.conditional(base, s, v, H, spread_view) / shifted(...) / shocked(...) / stressed(...)
SpreadView(mode='auto'|'graded'|'flat'|'forward'|'scenario', long_term, grade_months)
```

`SpreadView('auto')` (the model's default): the scenario's own spread paths when the set
supplies them (`meta['spread_paths']`), otherwise graded linearly to `long_term[bucket]` over
`grade_months`; flat and forward-implied are settings (owner's decision). Levels and grading
period are inputs (`build_model(scen_params=dict(spread_view=...))`).

```python
SetInfo(sset, spot_days, memo_days, fx=None, indices=(IndexDef, ...))
info.key   # (role names, currencies, index names, base date, reporting): what books attach to
make_context(info, path, as_of, shock, n_table, fix) -> MarketContext
Shock(kind, size, key, keys=(2,5,10,20,30), ccy, roles, bucket, compounding='continuous'|'annual',
      parts, label)        # key rates per currency; compounding is an attribute of the shock
```

`MarketContext` members are those of X-INT (INTERFACES §2 there): `df`, `df_month`, `df_day`,
`df_spread`, `fxq` (quoted spot, **held fixed under rate shocks**), `fx_today`, `fixing_at`
(no look-ahead), curve attributes.

## 2. assetlib: contracts → books (names) → attached books → unit economics

```python
conv = Conventions(indices, base_date)          # what preparing a book needs: no set labels
book = prepare(contracts, conv) -> LegBook      # BondPortfolio schedules (cached)
att  = attach(book, info, csa=None, label='') -> Attached   # names -> set codes, once; cached
take(book, rows) / concat(books) / reprice(book, rates[, spreads]) / merge([(book, rows), ...])
book.with_origin(cohort) / book.with_cost(price) / book.deriv_view() / book.pk_last_month
values(att, ctx) -> UnitValues(lv, pv, pvc, pvd)
value_risk(att, ctx, RiskPlan(shocks, info), shocked=lambda j: ctx_j) -> UnitValues(+ lk, pk, pkd)
receipts(att, fix, m0, nm) -> R[leg, month]
```

**Names on books (owner's decision).** A `LegBook` stores codes into its *own* name tables
`book.names[kind]` (`ccy`, `curve`, `index`, `netting`); contracts carry `netting_set`,
`issuer`, `rating`, `sector` as names. `attach` looks each name up in `info` (currencies, curve
roles, the set's index order) and in the CSA table, checks that a discount curve is in the
leg's currency and a projection curve is a `proj` role, and raises `LabelError` naming the book,
the kind and the name when one is missing. The attachment is cached per (set labels, CSA table)
on the book, so a book attached to a derived set with the same labels costs nothing; an
`Attached` used on a context with other labels raises. Valuation without a CSA table resolves
everything except netting sets (`pk_netting is None`; portfolio functions then refuse).
Cohorts created during a run are attached when created (`Decision.new_cohort`, `Run.merged`),
so a candidate pool with an unknown name fails at the decision that creates it.

`LegBook` package columns added in CORE-1: `pk_origin [npkg, 2]` = (cohort, row) where the
package was created (a stable id kept by `take`, `concat`, `merge`), `pk_cost` = price paid
per unit (reserved book-value column, NaN unknown), `pk_last_month`.

### Rows supplied by a Cell-modelled asset (`FlowBook`) — the hand-off contract

```python
FlowBook(contracts, ccy_names, R[row, month], V[row, node], conv, K=None[row, node, j],
         k_labels=(shock labels of K's columns), source='', E=None[row, node, month],
         last=None[row], L=None[row, node])
```

* `L[row, node]` (float): the model month of the row's **last expected receipt as of node**
  `node`, stated by the supplier (NaN where not stated). It is the row's tenor at a decision
  (`expected_last(node)`, read by `unit_table` and `saa.bucket_keys`) and must not depend on
  the run's horizon. Where `L` is not stated, the tenor falls back to E's last month with a
  receipt larger than `E_RTOL` (1e-12) x the row's largest expected receipt, which is
  truncated at the horizon when the row outlives it (ABS-3 change 3, the 11th check's M1).

* `R`: **realised** receipts per unit in model month `month` on the path, local currency of
  the row: read only month by month, as they are received. `E`: receipts per unit in month
  `month >= node` **expected as of node** `node` (the supplier's projection on the market
  observed at the node); required at every node a decision reads the row (the liquidity
  ladder reads `E`, never `R`; a missing node raises). `V`: value per unit at node `node`
  (the supplier's conditional value at that node; NaN where not supplied); `K`: value(shock)
  − value(base) per unit for the shocks named in `k_labels` (needed at decision nodes).
  Nothing supplied at a node may depend on the path after it (review finding 7; the toy
  supplier's prepayment depends on the realised rate and projects every Cell as of a node).
* Through `attach` / `values` / `value_risk` / `receipts` a FlowBook behaves as a book of
  one-leg packages, ratio 1, no netting set: the portfolio never knows the source. FX columns
  are computed from the row's value; rate shocks of another currency are zero; any other plan
  column the supplier does not provide raises.
* A FlowBook enters a run as **opening holdings** (`Position(books=((cid, 'supplier'), ...))`,
  resolved to `Path[s].Supplier.opening_rows()`) or as **candidates**
  (`Path[s].Supplier.candidates(dm)` when `Universe.flow_candidates`; bought rows become cohort
  `FLOW_BASE + dm + 1`). The toy supplier is `model/cells_supplier.py` (loan pool, two
  sequential tranches in Cells). The rebuilt ABS model (experiments/abs2) hands over the same
  object.

## 3. portfoliolib (stateless) and the run specification

```python
CSA(name, ccy, rate_ccy='', threshold, mta, eligible, haircuts, settlement_lag_days, reuse)
CSATable(rows).names / .key / .ccy(currencies) / .rate_ccy(currencies)
CollateralUnits(units)                    # reserved: posted / received instrument units
coll_matrix(by_ns, csa_ccy, C) -> [NS, C]; buffer(stressed_dmtm[S, NS] or [NS], 'net'|'gross')
HaircutRule(on='receipts'|'sales', attr, value|'*', rate, max_months_held=-1); Haircuts(rules)
receipts_ccy(att, R, q, m, C, haircut) -> (received[C], lost[C])
trade_cash(att, dq, uv, C, haircut) -> (cash[C], lost[C])
mtm_by_netting(att, q, pvd, NS); apply(prev, dq, books, date); merge_candidates(q, threshold, keep)
funding_sale(q, enc, books, vals, need, cost, 'priority'|'pro_rata', haircuts) -> dq, raised, cost, lost
Position(books=((cid, book|'supplier'), ...), units, cash=((ccy, amt),), collateral=((ns, amt),),
         encumbered=(...))
Scaled(ratio=1.05, amount=0.0, cash=0.0); FromRun(s, r, t)
MergePolicy(at_decisions=False, threshold=0); StrategySpec(kind='rule'|'mandate'|'none'|registered, params)
RunSpec(v0, opening, strategy, horizon, decision_every=12, valuation='all'|'selective',
        report_months, merge, haircuts=None, label)
TradePlan(as_of, status, method, buy_rows, buy_units, ..., sell_cohort, sell_row, sell_units,
          sell_dq, ..., fx_from, fx_to, fx_amount, fx_rate, fx_cost_rate, cost[C], cash_delta[C])
```

**Opening value (review finding 2).** The net opening value — positions + cash − collateral
owed — equals the stated amount. Collateral held is cash received for which the collateral is
owed back: it adds equally to cash and to collateral owed. `Scaled`: positions scaled to
`amount − cash` (`amount`, or `ratio` × the liability value at the opening close), `cash` held
in the reporting currency, collateral = the opening derivative MTM with its cash.
`Position`: `cash` is free cash (collateral cash is added to it); collateral as stated or the
MTM. `FromRun` carries the state. `Run.id_opening()` checks it; the replay rebuilds it.

Haircuts are run data (a regulatory projection applies default and downgrade costs; the outer
projection none): a share of the scheduled receipts of the matched packages' cash legs is not
received; a share of the value of cash legs sold is not received. The largest matching rule
applies; `max_months_held` makes a rule depend on the time since purchase (`pk_origin`).

## 4. The strategy interface (one call; the mandate layer behind it)

```python
from almcore.portfoliolib import strategy as pfs, decision as dec
s = pfs.make(StrategySpec('rule' | 'mandate' | 'none' | <registered>, params), defaults, registry)
plan = s.decide(inputs: dec.DecisionInputs, trial=0, k=0) -> TradePlan   # at a decision
plan = s.fund(q, enc, books, vals, need, haircuts, as_of, C, rep) -> TradePlan   # other months
```

**Decision inputs.** `DecisionInputs(as_of, held, cand, cash[C], fx[C], liab_value_ccy[C],
liab_kr[C*J], liab_lad[C, B], floor, buffer, buffer_mode, stresses, currencies, keys,
settings, reporting, window, cap_gains, sweep_cost)`. `held` and `cand` are unit tables (`dec.unit_table(att, uv, ctx,
Settings, ...)`, stacked with `dec.stack`): `cohort, row, origin_cohort, origin_row, q, free,
ccy, issuer, rating, sector, kind, deriv, netting, last, tenor, v, vcash, vccy[n, C], kr / krd
[n, C*J], lad [n, C, B], carry, vd, notional, cost, live, dvd [n, S]` (each unit's margin
change under each stress column: the named stresses revalued -- for a CSA in a foreign
currency the change in that currency at the stressed rate, `V_s − V·fx_s/fx`, the translation
of the existing value excluded (second review N7) -- or the linear estimate up / down)`,
wcf` (each unit's expected receipts in the buffer window, reporting; non-derivative legs)`,
haircut, eligible, lot, min`. Attribute codes come
from `Settings.codes` (`Codes`: ratings, sectors, fixed issuers -- the model's
`Universe.codes`; the core assumes no issuer names). `reporting` is the reporting currency's
index (fx = 1); nothing assumes it is 0 or that there are two currencies.

**The floor contract** (finding 6). `cash` is cash by currency **after the month's margin call
on the held positions** (the model supplies it). `floor` is the minimum liquidity after the
plan (reporting; foreign cash at `fx × (1 − sweep_cost)`, the model's sweep rate), **excluding**
the buffer; the model's is the run's one cash floor, the operating cash `max(min_cash,
operating_cash x total portfolio)` (`Run.cash_floor`, §6). The buffer comes on top and is
always that of the **post-plan** positions (`dec.post_buffer`; second review N1): with
`window` (the cash-flow bracket, the model's default) `max(0, −[window + Σ wcf·q + min_k
agg_k(Σ dvd_k·q)])` -- `window` the constant part (minus the window's liability payments),
`agg` net or gross by netting set (`buffer_mode`), a stressed gain offsetting unless
`cap_gains`; a gain of units **bought** at the decision offsets like any other
(`purchase_gains=True`, model `buffer_purchase_gains=True`; owner, 2026-12-03: no clip by
default -- the bid-offer penalty restrains such purchases). The clip remains a setting
(`purchase_gains=False`: each candidate's column enters as `min(0, dvd)`, `dec.cand_dvd`;
losses of purchases count in full). A relaxed (infeasible) decision measures its buffer rows
with purchased gains counting, so its least relaxation may buy derivatives gaining under every
stress (fourth review M1, the owner's choice pending): `relaxed_purchase_gains` 'count'
(default) or 'clip' (a decision relaxed on a cash-requirement row -- `mincash`, `vm.*`;
`strategy.cash_relaxed` -- re-decided with the post-trade book's stressed term capped at no
gain, `cap_gains`: a purchased hedge still offsets a held loss up to zero; fifth review F3; the
first result in `diagnostics['relaxed_clip']`; `solve.relaxed_range` gives a term's range over
the minimisers of the relaxation); without `window` the stressed margin alone; with neither the fixed `buffer`. All
of it is linear in the units, so both strategies size it on the book they end with: the LP
rows `mincash`, `vm.b{k}` (`vm.n{k}` + calls when gross), `vm.cf`; the rule's running
`_Margin` (cash targets, repeated shortfall sales sized on proceeds less the window receipts
given up, then other currencies' cash instruments; its FX hedge and swap overlay capped by
their stressed contribution). When they cannot, they sell every free
unit that raises cash (the rule: cash instruments of every currency; the LP: its least
relaxation) and report the gap in `plan.diagnostics['floor_gap']` (with `liquidity_after`,
`buffer_after`; `dec.liquidity_after(inputs, plan)` checks any plan). No strategy applies
another cash floor: X-OPT's `min_cash_share`, `vm_buffer` and `vm_stress_bp` are no longer
strategy parameters (the linear setting reaches the plan as the fixed buffer).

**Implementations.** Kinds 'mandate' and 'rule' are one strategy over the mandate layer
(`almcore.mandate.Decisions`, X-OPT4's `InnerLoop` on `DecisionInputs`); kind 'none' holds.

* the **rule** (`rules.decide`): rebalancing sales to group limits; **key rates by swaps**
  (fourth round, owner: "key rates are cheap to match with rate swaps"; `kr_rebalance`
  'swaps', default): where the assets' key-rate risk exceeds the liabilities' beyond the band,
  par swaps at the key tenor close the gap before any purchase, within the derivative
  notional limit and the margin room -- the cash above the floor, the ladders held (cash
  instruments of the reporting currency sold, once and exactly, for the swaps' stressed
  margin where the room is short: `margin_sales`; the margin the overlay after the
  purchases needs is held back from them -- the decision's own bond purchases undone, the
  last first, until that overlay fits (`purchases_held_back`, `hold_back_rounds`, and
  `hold_back_capped` should its safety cap of 40 rounds end it; seventh check M1), and what the
  re-made overlay no longer needs is bought again (`purchases_given_back`; eighth check m-6);
  the overlay is repeated while it still trades: at most `overlay_rounds` (6) rounds, and a
  round that trades less than 1e-8 of the base in swap notional, gross, ends it
  (`overlay_rounds`, `overlay_capped` reported; ninth check m2); no margin sale ever follows
  a bond purchase); before a swap is struck at a key, held
  swaps there whose risk runs the other way are unwound (`swap_unwound`), before the
  liquidity sales are sized (fifth review F1b; 'swaps' only); the risk left beyond the band by
  key in `gap_left` (also `Run.kr_gap_left`) and why in `gap_cause` ('ladder', 'notional',
  'no swap', 'margin room' -- only where no bond purchase is kept, `bond_purchases_kept`; a key
  the last plan closed on its simulated book through swaps at other keys, which the execution
  then cut for the margin room, is 'margin room' too (`closed_by_cut_keys`; ninth check); a
  key the last plan gave no reason for otherwise gets the cap that binds the par swap there on
  the final book, eighth check m-4); every swap action -- strikes, unwinds of held swaps, undoing this
  decision's own trades -- is capped by the cash ladder on the simulated book of the plan
  (`ladder_short`: what the decision leaves the ladder short); a key whose own trade the ladder
  holds gets no trade against it (one direction a key); bonds nearest the key are
  sold only for what the swaps cannot close (`bond_sales`, by key); `'bonds'` is the earlier
  rule (bonds sold first). Reported per decision in `plan.diagnostics['kr_rebalance']`
  (swap notional and bid-offer, bond and margin sales and their bid-offer). Then shortfall
  sales by fixed priority or pro rata; purchases by key-rate ladder (spread over `buy_names`
  names; remainder window `rest_tenor`); FX hedge of each foreign currency with the forward
  selected by its legs (long / short that currency against the reporting currency); par-swap
  overlay for the gaps left, within the margin room (a swap matched to the key within six
  months -- it matched none before: candidates start at the node's spot date);
* the **optimiser** (`xmandate.Decider`): LP on units of tradable units, grouped (pro rata
  within each group) sells by default, `sell_granularity='unit'` per unit; `cash_drag`
  (strategy parameter, model default 0.005) charges liquidity kept after the plan, so the LP
  reinvests above floor + buffer instead of holding cash (W1, question 1); `buy_names` > 1
  binds the LP as it does the rule (no purchase above 1 / buy_names of the decision's
  purchases; one auxiliary purchase total, three non-zeros per candidate, a hard row the
  relaxation never loosens -- `relax=inf`, third review m6); settings
  `sell_pro_rata` (every cash-instrument sell group at one share) and `tenor_max_share` /
  `tenor_bands` (each tenor band at most that share of the purchases), off by default.
* **turnover** (owner, 2026-12-03): **no cap by default**, in the LP or the rule
  (`turnover_max` = no limit; the bid-offer below restrains trading instead). Turnover is
  **reported**, one definition for both strategies (`xmandate.turnover_report`): per
  decision, sales and purchases of cash instruments (invested value, reporting) and
  **turnover = min(sales, purchases)** -- the matched part ("20$ sales with 15$ purchases
  means $15 turnover"); the sales forced by floor + buffer (min(sales, `forced_need`), one
  definition for both strategies -- fourth review m6; `forced_need`: what liquidity
  needs to reach floor + the buffer of the book held) and the discretionary rest; the
  derivative notional traded; the bid-offer paid (bonds, derivatives); each also as a share
  of the base (assets + liquidity), in `plan.diagnostics['turnover']`. A cap remains an
  **optional setting, default off**, in the linear 'traded' form only: `turnover_max` < inf
  bounds discretionary sales + purchases by `turnover_max` × base (the LP row `turnover`,
  cap + `forced_need`; the rule's rebalancing sales and purchases share the room, its
  shortfall sales exempt). The earlier 'net' basis and the free-cash settings
  (`turnover_basis`, `free_cash_basis`) are removed; min(S, P) is reported, not capped (its
  disjunction is not solved).
* **bid-offer** (owner, 2026-12-03: "all trading incurs penalty", both directions, bonds and
  derivatives). Data per instrument (`dec.Settings`, model `STRATEGY`): a cash instrument's
  half-spread on its price by rating (`bond_half_spread`: GOV 2bp, AAA 5, AA 10, A 15, BBB 25,
  BB 50, B 75, NR 50; a contract's own `half_spread` overrides; `bond_cost` where unrated); a
  package's derivative part by type, **one measure** at entry, unwind and funding (fourth
  review m2: `dec.deriv_annuity_cost`, from the remaining flows -- the sensitivity the level
  is quoted on): an interest-rate swap `swap_cost_bp_yr` (0.2) bp × its fixed leg's annuity,
  a cross-currency swap `xccy_cost_bp_yr` (0.5) bp × its quoted floating leg's annuity, an FX
  forward `fx_cost` (3bp) × the reporting-currency amount delivered × its DF (the strike's
  amount: a fixed point). Levels as the data give them: REPORT (`bench/levels.py`).
  Unit tables carry `cost_cash` (bond) and `cost_deriv` per unit; the LP objective has two
  named terms, `bidoffer_bonds` = k Σ cost_cash·|traded| and `bidoffer_derivs` = k Σ
  cost_deriv·|traded|, k = `cost_weight` × `bidoffer_mult` (one multiplier, default 1.0;
  `fx_cost` of conversions is its own term, scaled by k too -- a conversion is a trade;
  fourth review m5). No charge on notional merely held. Counted
  once: a **bond's** bid-offer is real cash at the trade -- the plan's fee `cost[C]` is the
  same Σ cost_cash·|units| the objective charges. **Every derivative** -- standalone or a
  package's part (fourth round: a package is two trades, the bond for cash at the dealer's
  price, the derivative with its bid-offer in its terms) -- pays no fee: it is **struck
  off-mid** (`helpers.struck_pool`: a swap's fixed rate, a forward's rate, and for a
  package's derivative part its quoted floating spread -- an asset swap's spread, a
  cross-currency swap's basis, `assetlib.shift_float_spread` -- set against us, so its value
  at mid on the trade date is −cost); only the cash part's bid-offer is in a package's cash
  price; its day-one MTM is posted as variation margin in
  its CSA currency in the decision month (`trade_cash(entry=True)` books no upfront cash;
  the month's VM posts −MTM; the optimiser's cash row carries the posting, `cost_deriv` of
  the candidate = the strike's exact cost; the plan's fee holds `cost_cash` of purchases
  only); `Run.trades(t)['entry_cost']` (−Σ units × the new derivative parts' value) enters
  the value identity; the monthly reinvestment's pool is struck alike (its posting sized in
  the amount, `reinvest_plan(posting=)`). **Unwinds**: a held derivative sold terminates at MTM less its half-spread (the
  fee); a funding sale of a package unwinds its derivative part at that cost
  (`Strategy.half_spreads(ctx=)`, the same measure as a rate on the cash value). The rule
  pays the same costs but does not weigh them (`bidoffer_mult` does not reach it): its
  discretionary trades are bounded by its rules (above; REPORT, fourth review M3).

**Selection policy** (owner, 2026-12-02; X-OPT4's interface). Parameter `use_optimiser`: a
preset -- 'optimiser' (default of kind 'mandate'), 'rule' (default of kind 'rule'),
'first_of_trial' -- or a predicate `(trial, k, as_of) -> bool` (importable, so that an export
can pickle it). The model supplies `trial = Run.trial_id()` (`r`; in a Space made by
`build.derive_run` its item key, e.g. `b` of `Trial[b]`, overridable there like `run_spec`) and
`k = Run.decision_index(t)` (0 for the run's first decision); `Decision.plan` calls
`R.strategy().decide(inputs(), trial=R.trial_id(), k=R.decision_index(dm))`. Parameter
`reproducibility` is passed to the optimiser: 'fast' (default; the run's decisions update one
model in place, warm from the previous basis and active columns: plans equal the cold ones to
~1e-8 and repeat bit for bit for the same sequence) or 'exact' (every decision solved cold:
bit-equal to the one-shot `lp_decide` on any rerun). One `Decisions` lives on the run's
strategy object (`Run.strategy()`), so warm state never crosses runs or trials. In both, the
plan does not depend on noise below the solver's tolerance (sixth check): the LP is solved to
primal / dual feasibility tolerances 1e-9 / 1e-10 (`mandate.lp.DEFAULT_OPTIONS`; 1e-10 is
HiGHS's least) -- reproducibility rests on these first: on the fixture and W1 the plans are as
stable without the pass -- and its exact optimal face -- columns whose reduced cost, rows whose
dual is within `solve.LEX_TOL` = 2e-10, twice the dual tolerance (`LEX_RTOL`, a part relative
to the column's cost, is 0: eighth check m-3) -- is ordered by stable keys of
the units (`Model.lexkey`; candidates by issuer, kind, currency, term, netting set and pool row,
sales by group id, FX by pair; `solve.lex_pass`, in place on column generation's HiGHS
instance), so HiGHS's seed, a 1e-12 change of an input, exported against compiled or another
machine give the same plan. The keyed plan is kept only if the first objective is within
`LEX_ACCEPT` |z| + `LEX_TOL` x (units moved) of the first solve's (absolute and relative); a
rejected pass keeps the first solve's plan (`diag['lex']['rejected']`; ninth check m1: a retry
on a narrower face fell below the solver's tolerance and was seed-dependent). A relaxed decision is solved in phases, each over the previous phase's
optimal face (the least weighted relaxation, then the objective, then the keys; eighth check
m-2: a row capping the relaxation at its solved value moved the plan with the solver's
noise); a presolve retry gets the pass; a model with lexicographic tiers is not passed. Mandate parameter `tiebreak_lex`
(default True); the perturbation `tiebreak_eps` is kept for the first solve.

**Registry** (finding 8). `make(spec, defaults, registry=None)` looks the kind up in
`registry` (a `pfs.Registry`: the core's kinds plus a framework's, `{kind: class}`), default
the core's `IMPLEMENTATIONS`, which is never changed. The model holds one registry
(`build_model(strategies={...})` -> `Strategy.registry`, a Strategy-space Reference) and the
runs make their strategy through it (it is their `pfs` Reference, so `Run.strategy()` is
unchanged). Why not a module global: two models, or two frameworks, can register different
kinds side by side; an exported model pickles its registry with it (classes by import path);
nothing a framework does leaks into the core or into another model. Example:
`frameworks/bermuda_sba.STRATEGIES` registers 'llsba' (the rule, sale mode from the LLSBA code).

* The **mandate layer boundary**: the core calls `Decisions(mandate, use_optimiser,
  reproducibility=, pricing=, sale_mode=, rebalance=).decide(inputs, trial=, k=)`, and the
  one-shot `lp_decide` / `rule_decide`, all `DecisionInputs -> TradePlan`; a library
  implementing these on the same inputs can replace `almcore.mandate` (X-OPT4's `almopt` with
  CORE-1's additions: per-stress margin rows, the floor contract, the sale haircut, origin
  ids, presolve retry, `buy_names` / `rest_tenor`, `cash_drag`). `dec.to_mandate_objects` is
  the only adapter into the layer's shapes.
* Eligibility (`eligible` = ((attribute, allowed names), ...)) masks candidates for both;
  limits are `mandate.Limit` rows (keys and exemptions may be names, coded with the decision's
  `Codes`) read by both (the LP as constraints, the rule as rebalancing caps and headroom).
* Determinism: held units are in the order of their stable origin ids (`stack(...,
  canonical=True)`) and identified by them in the LP (`Index(id=)`, the sells' tie-break);
  issuer codes are assigned fixed issuers first, then sorted names; the candidates' tie-break
  hashes names. A plan therefore does not depend on how cohorts are blocked (merging) or on
  the order books were met. The LP retries with presolve when HiGHS leaves the status
  undecided and explains an infeasible mandate by elastic relaxation, naming the rows
  (`plan.diagnostics['relaxation']`). The relaxation is **lexicographic** (fourth round):
  the least weighted relaxation (`relax` weights by group), then -- with it held at its
  optimum and the rows it left unrelaxed hard -- the ordinary objective, so the bid-offer
  still orders equally relaxed plans (one LP with the slacks at 1e3 × the largest cost
  before).
* Hedges: asset-level hedges are packages (bond + asset swap; EUR bond + cross-currency swap);
  portfolio-level hedges are candidate par swaps (payer and receiver, key tenors, each
  currency); FX hedging with one-year forwards (buy and sell).

### 4a. Write your own strategy (eighth and ninth checks; owner: a prototype flexible enough for other strategies)

A strategy is a class with a `kind` and one method. Three examples are in
`tests/example_strategy.py`, run as fixture runs 68-70 and parity runs 4-5 (exported and
compiled):
* `EqualWeight` (30 lines): hold floor + buffer, invest the rest equally over the eligible
  pool, sell pro rata on a shortfall;
* `Barbell`: the shortest and the longest bond;
* `BarbellSwap`: plus par swaps closing part of each key-rate gap.

```python
from almcore.portfoliolib import plan_from_units, liquidity, post_buffer
from almcore.portfoliolib.strategy import Strategy

class MyStrategy(Strategy):
    kind = 'mine'
    def decide(self, inp, trial=0, k=0):          # inp: DecisionInputs
        ...                                       # choose units
        return plan_from_units(inp, buy, sell, status='rule', method='mine')

m = build.build_model(..., strategies={'mine': MyStrategy},
                      specs={0: RunSpec(strategy=StrategySpec('mine', (('param', 1.0),)))})
```

**The call.** `decide(inp, trial, k)` runs at each decision month of a run:
* `trial`: the run's id (`Run.trial_id()`: `r`, or a funding trial's key);
* `k`: the decision's index within the run (0 for the first).
* The decision months are the closes `t` with `v0 <= t < horizon - 1` and `(t + 1 - v0)` a
  positive multiple of `RunSpec.decision_every` (12 by default: months 11, 23, ... from `v0 =
  0`); `RunSpec.is_decision(t)`. The last month of the horizon is never a decision.

**The object's lifecycle.**
* `Run.strategy()` makes one strategy object per (path, run) when the run first needs it:
  `make(spec, Strategy.defaults, registry)`, with `self.params` = the model's defaults updated
  by `StrategySpec.params`.
* The object lives while that run is evaluated on that path. State a strategy keeps on `self`
  carries from one decision of the run to the next on the same path, and nowhere else.
* Every path -- in a worker, every path the worker evaluates -- and every run has its own
  object. It is released with the path's items (`Path.collect` releases a path after reading
  it).
* A strategy must be deterministic given its inputs and its own state: exported and compiled
  runs, and replay, compare plans.

**What `decide` may read** (`portfoliolib.decision.DecisionInputs`, all framework-neutral):
* `held` and `cand`: unit tables (namespaces of arrays, length `.n`). `held` is None when
  nothing is held. Per unit:
  * `q`: held units, signed (a payer swap negative). `free`: units that may be sold, the
    holding less encumbrance.
  * `v`: value, reporting. `vcash`: the cash part, settlement currency. `ccy`: an index into
    `currencies`.
  * `cost`: bid-offer per unit, reporting, = `cost_cash` (the cash part, paid as a fee) +
    `cost_deriv` (a derivative part: struck off-mid, posted through the margin). The core
    charges it itself (below).
  * `haircut`: the share of sale proceeds not received.
  * Cash a sale of one unit raises, in its settlement currency: `vcash x (1 - haircut) -
    cost_cash / fx[ccy]` (and its derivative part unwound at value, settled through its
    margin). A purchase of one unit takes `vcash + cost_cash / fx[ccy]` (its derivative part
    struck off-mid: no cash, its bid-offer `cost_deriv` posted as margin).
  * `deriv` (a derivative or a package with one).
  * `eligible`: the mandate's eligibility (`params['eligible']`) of a candidate. On held units
    it is True throughout: what is held is held; a strategy that wants to sell what it may no
    longer buy reads the attributes (`rating`, `sector`, ...).
  * `live`: the unit still pays after the decision date (`last payment > as_of's date`); a
    unit that does not is worth its last receipt only.
  * `kind`: `decision.KIND_CASH` 0, `KIND_SWAP` 1, `KIND_XCCY` 2, `KIND_FXFWD` 3.
  * `kr` [n, C x J]: the value change, reporting, for +1 bp on each key rate. Column
    `c x J + j`: currency `c` of `currencies`, key `j` of `keys` ('2y', '5y', '10y', '20y',
    '30y'). A long bond's entries are negative.
  * `lad`: the expected cash-flow ladder. `wcf`: the cash flow in the buffer's window. `dvd`
    [n, S]: the derivative value change under each named stress (`stresses`).
  * `tenor`: months from the decision to the last payment. `last`: that month.
  * `rating`: an index into `settings.codes.ratings`, ('GOV', 'AAA', 'AA', 'A', 'BBB', 'BB', 'B',
    'NR'), higher is worse. `sector`: an index into `settings.codes.sectors`, ('GOV', 'CORP',
    'FIN', 'SPV', 'DERIV'): 'GOV' is a code of both (a government bond has rating 0 and sector
    0). Also `issuer_name` (`issuer` coded per decision), `notional`, `carry`.
  * `cohort` / `row` identify a held unit; `row` a candidate.
* `cash` [C] (local) after the month's margin call, and `fx` [C] (the value of one unit,
  reporting).
* `floor`: liquidity to keep after the plan, excluding the buffer.
* `liab_value_ccy` [C]; `liab_kr` [C x J], the liabilities' key rates in the same convention.
  The gap a key-rate overlay closes is `liab_kr - (q @ held.kr + bought @ cand.kr)`: positive
  where the assets are more sensitive.
* `liab_lad`; `settings` (codes; the mandate's units); `as_of`, `reporting`.
* Helpers:
  * `liquidity(inp, cash)`: the model's liquidity measure;
  * `post_buffer(inp, q_held, q_cand)`: the margin buffer of a book given as unit LEVELS
    after the trades -- `q_held` [held.n] the held units left (signed), `q_cand` [cand.n] the
    units bought -- not as changes. The buffer depends on what is bought, so a strategy that
    spends 'liquidity above floor + buffer' must allow for the buffer its purchases add:
    iterate, or keep a margin. The examples spend `liquidity - (floor + buffer of the held
    book) x (1 + 1e-3)`: one pass, a 0.1% margin for the buffer of the bonds bought (no
    derivatives: a bond's buffer is its stressed window receipts, small); `BarbellSwap`'s swaps
    add margin the model's funding rule tops up after the plan (``floor_gap`` if it cannot);
  * `liquidity_after(inp, plan)`: the floor contract checked on a plan.
* Limits: `self.params['limits']`, a tuple of `mandate.Limit(name, attr, max_share=...,
  per_key=((key, min, max), ...), exempt=(...))`. Keys and exemptions are by name (ratings,
  issuers) or code.

**What it returns.** A `TradePlan`. `plan_from_units(inp, buy[n_cand], sell[n_held])` builds
one from units bought (>= 0) and sold (>= 0, at most `free`):
* it fills prices, settlement cash, currencies and the cash change from the unit tables;
* it records `buffer_after` and `floor_gap`;
* it makes no FX conversion: a purchase settles in its own currency.

A strategy may build a TradePlan itself. The model reads only:
* `buy_rows` / `buy_units` (a new cohort of the candidates bought);
* `sell_cohort` / `sell_row` / `sell_dq`;
* `fx_from` / `fx_to` / `fx_amount` / `fx_rate` / `fx_cost_rate`;
* not `cost`, `fx_rate` / `fx_cost_rate` as given (checked below), nor
  `diagnostics['buffer_after']`: the post-plan buffer the model holds is the core's
  (`post_buffer` of the plan's post-trade units; a different number supplied is kept in
  `diagnostics['buffer_after_supplied']`; tenth check m-4).

`method` and `status` are reported strings. 'reinvest' and 'fund' are the core's monthly
plans.

**What the model checks** (`portfoliolib.plancheck`; ninth check M2), on every plan it takes --
a decision's (the rule's, the optimiser's, a user strategy's), a funding sale, a reinvestment
-- before anything changes:
* errors (`PlanError`, naming the strategy, run, month, unit and amount), the plan would
  corrupt the state:
  * misaligned or non-vector fields; a non-finite number;
  * a row outside the pool or bought twice; negative units;
  * a sale of a unit not held, beyond its free (unencumbered) units, or a `sell_dq` that does
    not reduce the holding (amounts beyond 1e-9 of the units, at least 1e-9: a whole holding
    sold with a solver's rounding passes);
  * an FX conversion between unknown currencies, with a negative amount, at a rate that is
    not the market's `fx[from] / fx[to]` (1e-12 relative) or a cost rate that is not the
    model's `fx_cost` (tenth check MAJOR-1(a));
  * a funding or reinvestment plan (the base class's or an override's `fund` / `reinvest`)
    whose cost is not the core's (1e-9 relative: units x cash-part value x the core's
    half-spread), or a reinvestment row outside its pool (tenth check MAJOR-1(b, c), m-5);
  * `plan_from_units` given vectors of the wrong length, non-finite or negative units, or a
    sale beyond the free units (tenth check m-1; the model names the strategy, run and month);
* a decision's bid-offer cost is the core's, from the unit tables: a purchase pays
  `cost_cash`, a sale `cost`. A strategy's own `cost` is ignored (kept in
  `diagnostics['cost_supplied']` where it differs). One tolerance for units,
  `plancheck.TOL` = 1e-9 x max(1, units): `plan_from_units` and the checks agree, and a sale of
  a whole holding within it leaves no units (tenth check m-2);
* reported, not raised, because a strategy may be bad but may not corrupt the state:
  * liquidity below floor + buffer after the plan: the funding rule tops it up, the rest is
    `floor_gap`;
  * the mandate's limit breaches (`Run.limit_breaches`); limits are not enforced on a custom
    plan;
  * turnover and bid-offer.

**What the core does around it**, for every strategy alike:
* it values every trade with its own valuation and cost; sale haircuts apply;
* it settles margin calls and collateral;
* it tops up liquidity after the plan;
* between decisions it runs the funding rule and, with `between='reinvest'`, the monthly
  reinvestment (the base class's `fund` and `reinvest`; override them to change those -- their
  plans are checked as well: shapes, rows, units where applied, each sale's `sell_dq` =
  -sign(holding) x `sell_units` (the units its bid-offer is priced on; final review M-1), FX,
  and the cost; a reinvestment's `buy_units` are both the new cohort's units and the units its
  cost is priced on. A `fund` plan may sell more than `need`: the core sets no upper bound, the
  proceeds stay in cash and the bid-offer is charged):
  * `fund(self, q, enc, books, vals, need, haircuts, as_of, C, rep, relief=None, fx=None,
    ctx=None, relief_free=0.0) -> TradePlan` (sales only: `{cohort: units}` held `q` and
    encumbered `enc`, attached `books` and unit values `vals` by cohort, `need` reporting);
  * `reinvest(self, as_of, amount, saa, keys, price, cash_price, ccy, eligible, C, rep,
    last_pay=None, *, labels=None, held_inv=None, base=None, fx=None, cash=None, costs=None,
    posting=None, codes=None) -> TradePlan` (purchases of rows of the month's pool; `costs`
    the core's half-spread per row);
* it merges cohorts, and checks identities and replay. The tests and replay fail on a
  non-finite number; the model's `id_*` Cells return numbers and NaN where a month is not
  valued (`valuation='selective'`), so they are read by `test_identities`, not alone. A
  non-finite number cannot enter through a plan: the checks refuse it.
* The optimiser's tie-break reports a rejected pass per decision:
  `Run.decision(t)['plan'].diagnostics['lex']['rejected']` (LP decisions).

**What it leaves to the strategy:** which units to trade; the mandate's limits; key-rate
matching; turnover; FX conversions.

**Registration.**
* Pass `build_model(strategies={kind: class})`, or `export(..., strategies=)` and
  `compile_model(..., strategies=)`.
* The class is pickled by reference, so its module must import where the model is loaded:
  a class defined in `__main__` (a script) cannot be exported or compiled -- `export` and
  `compile.strategy_env` raise naming it; put it in a module.
* The compiler's subprocess gets the directory its dotted module name imports from on its
  path (`compile.strategy_env`; a module in a package as well).

**Where writing the examples touched the core:**
* `portfoliolib.plan_from_units` is new: a strategy had to fill twenty TradePlan fields.
* `compile.strategy_env` is new: the compiler could not import a strategy module outside the
  core tree.
* The checks and the core's cost (ninth check) are new.

## 5. The model (levels)

| Level | Space | Key Cells / References |
|---|---|---|
| static | `Scenarios` | `g2_set`, `det_set`, `stress_set`, `set_info`, `source(s)` (the model's own sets), `shock_index(label)`, `liab_curve`; `path(s)` / `fixings(s)` / `context_for(s, v, shock)` serve only the compression calibration (`CalibMarket`); Refs `shock_list` (risk columns then named stresses), `views`, `spread_view`, `liab_disc_role`, `liab_rate_role` |
| static | `Universe` | Refs `opening_book`, `opening_weights`, `templates`, `csas`, `par_rates`, `flow_candidates`, `codes` (decision attribute codes, fixed issuers); Cell `template(t)` |
| static | `Strategy`, `Runs`, `Compression` | `Strategy.defaults`, `Strategy.registry` (strategy kinds, §4); `Runs.specs` {r: RunSpec}, `Runs.state(s, r, t)`; compression (§7) |
| per path | `Path[s]` | `scen_source()`, `scen_path()`, `fixings()`, `ctx(t)`, `ctx_shock(t, j)`, `acc(t)`, `fxv(t)`, `risk_plan()`, `opening_book()`, `opening_R()`, `opening_val(t)`, `opening_dval(t)`, `opening_risk(t)`, `liab_payment(t)`, `liab_value(c)`, `liab_kr(c)`, `liab_ladder(c, edges)` |
| per path | `Path[s].Market[v, shock]` | `context()`, `price(m)` (liability discount role), `rate(tenor, fwd)` |
| per path | `Path[s].Liabilities` (children `Actual[idx]`, `Valuation[valuation_month, idx, shock]`) | `payment(t)`, `value(c, shock)`, `sensitivity(c, j)`, `sensitivities(c)`, `expected_flows(c)`, `compression_error()` |
| per path | `Path[s].Supplier` | `flowbook(i)`, `opening_rows()`, `candidates(dm)` |
| per run | `Path[s].Run[r]` | input `run_spec()`; `trial_id()`, `decision_index(t)` (the selection policy's `trial`, `k`); see §6 |
| per decision | `Path[s].Run[r].Decision[dm]` | `pool()`, `pool_values()`, `pool_risk()`, `pool_dvd()`, `flow_pool()`, `held()`, `cands()`, `inputs()`, `plan()`, `new_cohort()`, `new_units()`, `buffer()`, `floor()`, `gap_pre()`, `gap_post()` |
| across paths | `Path.collect()` (everything per path is below the path item and released with it: review finding 3) | declared outputs (`agg_runs`, `agg_months`, `agg_closes`): per path, per run cash / shortfall / value by month, min cash, liability value; summed shortfall |

## 6. A projection that can start anywhere (`Path[s].Run[r]`)

Inputs: `run_spec()` → `RunSpec` (default: `Runs.specs[r]`; a derived Space overrides the Cell:
`build.derive_run(model, 'Trial', lambda b: None, lambda: RunSpec(..., opening=Scaled(amount=b)))`).
The opening position is `Scaled` (the model's opening book at a ratio of the liability value or
at an amount), an explicit `Position`, or `FromRun(s, r, t)` (the closing state of another run:
the forward view from a node; `t` must be `v0 − 1`, else it raises). The path is any id
`Path[s].scen_source()` knows: the outer paths,
`views.forward_id(s, v)` (forward view from node v of path s, generated on demand),
registered sets (`views.register`, `views.shifted_views` for a framework's prescribed paths),
the stressed path.

Read-backs by month: `cash(t)` [C], `shortfall(t)`, `value(t)` (NaN in a month the selective
mode does not value), `mv(t)`, `qty(t)`, `enc(t)`, `coll(t)` [NS, C], `vm(t)`, `trades(t)`,
`plan(t)`, `position(t)` (books, units, encumbered, cash, collateral), `month_row(t)`.
State: `qty(t)` {cohort: units}; cohort ids: opening ids ≤ v0, purchases `t + 1`, flow-book
purchases `FLOW_BASE + t + 1`, merged cohorts `MERGE_BASE + t + 1`.

Policies (Cells, replaceable): `buffer(t)` / `buffer_after(t)` (named stresses revalued,
default; `buffer_method='linear'` × `buffer_mult`; `buffer_mode` 'net' default or 'gross'),
`held_buffer(t)` (the buffer sized at the latest decision), `cash_floor(t)` (**the one cash floor**, the operating cash
`max(min_cash, operating_cash × operating_base(t))`, the decision's `DecisionInputs.floor`, the level the
funding rule restores after a decision and keeps in other months), `funding_need(t)` (per `buffer_use`,
below), `merge_ids(t)`, `haircut_rates(d, t, on)`,
`valued(t)`. Identities: `id_opening`, `id_cash` (bookkeeping recomposition), `id_units`,
`id_value`; the independent check is `model/replay.py` (it recomputes margin and collateral).

**The cash buffer** (owner, 2026-12-02; `buffer_method='cashflow'`, the default):
`operating cash + max(0, -[Σ_{h=1..H} CF(h) + min_s agg(MTM_s(v) − MTM(v))])`, as of
node v. `CF(h)`: the expected cash flow of month v + h -- the assets' expected receipts (the
held book's non-derivative legs; floating coupons forward-projected; supplied rows'
expectations as of the node) less the liability payments expected at the latest valuation
close, shifted to the window (`buffer_cf`); derivative settlements are not included.
`MTM_s(v) − MTM(v)`: the change of the derivatives' value per netting set under an
instantaneous named stress at v (`stress_dmtm`; `buffer_margin='linear'`: the parallel
estimate × `buffer_mult`); the worst (most negative) stress counts, and a gain under every
stress counts too: it offsets a cash-flow shortfall (owner's amendment, 2026-12-02;
`buffer_cap_gains=True` restores the earlier cap at 0). Cash flows and the stressed change
offset inside the bracket, floored once at 0; `agg` is 'net' across netting sets (default) or 'gross'
(`buffer_mode`); H = `buffer_months` = 12. Unshocked cash flows: **the stress acts on the
derivatives' value only**.
**Operating cash** = `operating_cash` (2%) × the **total portfolio value, cash included**
(owner's amendment, 2026-12-02; `operating_base(t)` = `value_pre(t)`, after the month's flows,
before its trades): the positions at market value (cash instruments and the derivatives' MTM)
+ cash in every currency at spot (cash collateral received included, as it sits in cash) − the
collateral held (owed back; posted collateral, < 0, adds back as a claim). Each item counts
once; the month's margin call moves cash and collateral equally and leaves the total
unchanged. Between decisions (`operating_base`): `'current'` (default; second review N5)
recomputes the total every month -- under selective valuation this values the book monthly,
so selective and full valuation give the same run; `'decision'` holds the total at the latest
decision (after its trades; before the first decision the opening value), for a selective
run that must not value monthly (W1 run 1); `'auto'` picks by the valuation mode; it replaces
`cash_floor_ratio` (× liability value) and `reinvest_cash_share` (× assets), and is the cash
floor (`cash_floor`, with the absolute `min_cash`). The decision receives the bracket's parts
per unit (`DecisionInputs.window`, `wcf`, `dvd`) and holds it on its post-trade book; the
model's own `Run.buffer_after(t)` (the post-trade cohorts revalued) agrees with the
strategy's `buffer_after` when purchased gains count (by default the strategy's is the
larger), and the funding rule after a decision raises floor + that buffer, **sized exactly**
(third review F1, fourth review m1): each sale gives up its window receipts and its derivative
part's change under the worst stress (`dec.post_bracket`), by which the buffer rises once the
bracket binds -- the bracket's slack after the decision absorbs that relief first
(`funding_sale(relief_free=)`: the row where it runs out is split, pro rata solved in closed
form), and each pass re-measures the requirement on the book left and sells what is still
missing (at most three passes; the stressed-margin method alike, with no window). What cannot
be raised is reported:
`Run.floor_gap(t)` (in the month's row), the requirement left after the month on the
combined plan, positive only when no free unit can add relief.
**A known property of the net-sum window** (third review m4; the owner's definition, not
changed): the bracket sums the window's cash flows without regard to timing, so a redemption
late in the window offsets outflows earlier in it. Path 0, run 29: at month 24 a 267,828
redemption in month 36 enters the window, the bracket falls from 94,749 to 0, 118,544 is
reinvested, and months 25-33 then sell 1-30k a month (127k in all) to pay outflows the
redemption arrives too late for. A cumulative-ladder worst point would not do this.
Recomputed every month on the positions held, it is the reinvestment target's buffer. Settings: `buffer_method='stress'`
(the instantaneous call under the named stresses, net / gross; the LP then reads the stress
columns), `'linear'` (× `buffer_mult`), `'none'`.

**Buffer between decisions** (owner, 2026-12-02; strategy parameter `buffer_use`): `'cash'`
(default, option B) -- the buffer sized at a decision is ordinary cash afterwards, usable for
margin calls and liability payments alike; between decisions there is one liquidity measure
and one floor, and the funding rule sells only when liquidity after the month's flows and
margin call is below the cash floor; the buffer is **rebuilt at the next decision** (the
strategy leaves liquidity >= floor + the post-trade buffer, as far as free units allow; the
gap is reported in `plan.diagnostics['floor_gap']`). `'margin'` -- the buffer is reserved for
margin calls (liability flows must leave it intact; the funding rule restores it in any
month). No buffer: `buffer_method='none'`.

**Monthly reinvestment in the SAA** (owner, 2026-12-02; `between='reinvest'`, default
`'fund'` = no reinvestment, results unchanged). At every decision the run stores the **SAA**
`Run.saa(dm)`: the post-trade allocation of the cash-instrument value by bucket (buckets: a
declared grouping, `saa_attrs` = currency × asset class (family) × tenor bucket (`saa_edges`,
remaining months) by default; cash excluded; a derivative-only package has no weight). In a
month without a decision, liquidity after the month's flows and margin call above
`Run.cash_target(t)` = cash floor + the buffer (with the default 'cashflow' buffer recomputed
every month; with the other methods the buffer set at the latest decision). The decision's
requirement and the target are one function, the floor + the cash-flow bracket on the book
held; **the target reserves the next decision's** (fourth review M2,
`reinvest_target='next_decision'`, default): with the month's information, the requirement of
every month u up to the next decision -- `max_k [bracket(cf[k:k+H]) − Σ cf[:k]]`, cf the
expected flows of the months ahead (`Run.cf_extended`) -- so the window rolling onto liability
payments between decisions does not leave the reinvestment to spend cash the decision then
raises by selling what it bought; 'current' (the earlier target) and 'at_next_decision' (only
the next decision's requirement as projected now, `max(0, bracket(cf[K:K+H]) − Σ cf[:K])`;
fifth review F5) are settings
--
beyond `reinvest_tol` × target and `reinvest_min_ticket` -- is invested that month in the SAA
proportions, from a small pool (`Run.reinvest_pool(t)`: per bucket the median-term row of
each of the `reinvest_issuers` (4) issuers with most room under the issuer limit on the
current holdings, exempt issuers first, from the latest decision's template, repriced to par
on the month's market -- not the decision's full pool); a bucket's amount is spread equally
over its rows (`reinvest_issuers`; the earlier `reinvest_mode` / `reinvest_pool_per_bucket`
are removed). `reinvest_source` (fourth round, a setting; default 'hybrid' -- owner, 2026-12-03;
'saa' the default before): 'saa' -- the SAA representatives above; 'decision' -- the
latest decision's own purchases (its pool rows, repriced and struck) instead of the
representatives, spread and clipped alike (the SAA pool when it bought none); 'hybrid' -- the
decision's purchases first, the SAA representatives for what their clips leave unplaced (one
merged plan, `Run.reinvest_pool_ndec`). **'decision' is not recommended** (eighth check): the
pool a decision chose feeds the next decision, so a difference between two optimal plans
propagates and grows -- on the fixture 10-50x more than under 'saa' (end value 1.0e-4 vs
1.9e-6 relative; month-17 turnover 2.04% vs 1.06%), and on W1 run 11 a 2.2k-unit difference at
the first decision took the run's turnover from 4.33% to 7.85% (the turnover per decision is
bimodal, about 0 or 22-39%, and the mode flips on state differences of order 1e-6). A run
total under 'decision' is not reproducible to the precision of its inputs; report it with a
spread, not as one figure. Proportional
cost: each row's half-spread (`bond_half_spread`); derivatives are not bought
(`reinvest_derivatives`). **Limits** (second review N2): every purchase is clipped by the
mandate's maximum shares (`limits`: issuer, rating, sector by name; `Run.holdings_by_label`
the current holdings, the base their value plus liquidity); what a clip leaves is spread again
over the bucket's rows with room and what none can take stays in cash
(`diagnostics['unplaced']` = the amount less the reporting cash actually spent, so clips,
skipped buckets, a turnover cap and the FX sizing's leftover all show; third review m7; run 38
has positive amounts). Breaches that arise from drift between decisions (the base shrinks with
liability outflows) are reported monthly, never sold for: `Run.limit_breaches(t)`
{'attr:name': share} (maxima) and {'attr:name:min': share} (minima) of every mandate limit --
issuer, rating, sector, currency -- on the mandate's base (cash-instrument value + cash at
spot), in the month's row (third review m3, fourth review m7); a limit may name its keys or
give their codes (rating BBB = 4): both sides are coded as the constraint builder codes them,
the label is the name, and the reinvestment's caps read limits given by codes by name (fifth
review F8). A limit row the LP cannot
meet because its units are all pledged and nothing can be bought is kept for the relaxation
to name, not raised (fourth review m8). Investing received cash is not turnover
(`reinvest_turnover=False`; True caps a month at `turnover_max` × assets when a cap is set). A bucket the pool
does not offer: its weight spread over the offered ones (`reinvest_skipped='renormalise'`) or
kept in cash (`'cash'`). Foreign rows are paid from foreign cash, the rest converted from
reporting cash in the plan at `fx_cost`, sized in (N9). With supplied rows (held or offered)
and a supplier whose expectations exist only every `node_every` > 1 months, the build refuses
`between='reinvest'` (`build.check_reinvest_supplier`, N8; a run opening from another run's
state -- `FromRun`, forward views -- inherits what that run holds, third review m5). Below the floor:
the funding rule, unchanged. `Strategy.reinvest(...)` returns a `TradePlan` with
`method='reinvest'`; the purchases are cohort `t + 1`. `Run.saa_drift(t)` reports the drift
from the SAA (a read-back: it values the book). It runs in the months between decisions; at a
decision the selection policy (`use_optimiser`) still chooses between the LP and the rule
(wiring reinvestment in as the predicate's non-optimiser action at a decision is not done).

Month t, in order: accrual; receipts (less haircuts); the liability payment; the margin call
on the held positions (`vm_pre`, `cash_call`: what the decision sees); trades — a decision's
plan, then the funding rule if liquidity after it and the margin is below the cash floor +
the post-trade buffer (review finding 1, second review N1, third review F1), or the funding
rule alone (trade cash: cash legs at value in their currencies, a derivative's value in its
CSA's currency, where the margin returns it -- third review m1: so the strategies' cash and
the model's agree per currency); variation margin on the positions after the
trades; **the sweep of foreign cash to the reporting currency after the margin** (`sweep(t)`:
a call in a foreign CSA currency is met at one FX cost, review finding 5); merging. Valuation modes: `RunSpec.valuation='all'` values every cohort every month;
`'selective'` values derivative legs monthly (`dval`, through `book.deriv_view()`) and cash
instruments only in sale months, at decisions and at `report_months`.

## 7. Liabilities

`Path[s].Liabilities` is the adapter over dv01_sec's MYGA model through collect (unchanged
formulas; only its two `market` Cells read the path's `Market[t, shock]`; the product Spaces
are its children, so a path's liabilities are released with it); a close is `c` (month c,
node c + 1); shocks are indices of
the market library's one list (`Scenarios.shock_list`, USD key rates 0..4, continuous). The
discount curve is a named role (`build_model(scen_params=dict(liab_disc_role=...))`, default
`USD.OIS`, resolved once; a missing role raises); a framework's adjusted curve is a role of its
scenario set. Valuation closes are a build input (`closes`); a value asked at another close
raises.

Compression (option, off by default): `build_model(compression=ratio)`. `Compression.selection()`
= k-means on each policy's expected net cash flows from t0 (annual buckets; `calib_flows()`,
one full-precision projection per policy on `CalibActual` / `CalibValuation`) within strata
(renewal architecture × guarantee period × issued / not), representative nearest the centre
scaled by the cluster's premium × count (calibrated on path 0 at t0 on `CalibMarket`).
`Path[s].Liabilities.compression_error()` reports value and
key-rate errors against full precision at close −1.

`build_model(liabilities='annuity')` replaces the adapter by a run-off annuity valued on the
same contexts (same Cells): used to measure the asset / portfolio core in isolation.

## 8. What a framework layer calls (ARCHITECTURE §4.6a)

| # | Call | Offered by | Status |
|---|---|---|---|
| 1 | Build a scenario set from the market at a node | `views.forward_id(s, v)` (forward view, spreads per `SpreadView`, generated on demand); `views.shifted_views(views, first_id, base_id, v, H, shift, n)` and `views.register(views, s, fn)` for prescribed / any derived sets; `scenariolib.conditional / shifted / stressed / shocked`; instantaneous shocks as `Shock` lists in `Scenarios.shock_list` | **Offered** for deterministic, prescribed, stressed and shocked sets. **Not:** a stochastic set re-simulated from (s, v); relative rate shocks |
| 2 | Run a joint projection on a path from a given opening portfolio under a given strategy; read back cash, shortfalls, values and state by month | `Path[s].Run[r]` with `run_spec()` (`RunSpec`: `v0`, `Position` / `Scaled` / `FromRun`, `StrategySpec`, horizon, haircuts); `build.derive_run` for a framework's own run Space (e.g. `Trial[b]`); read-backs `cash`, `shortfall`, `value`, `position`, `month_row` | **Offered** |
| 3 | Revalue assets and liabilities at a node under a shock | assets: `assetlib.values / value_risk(att, Path[s].Market[v, j].context(), plan)` for any `Shock`; liabilities: `Path[s].Liabilities.value(c, j)` (close c = node c + 1) for any shock in `Scenarios.shock_list` on the named discount role | **Offered**; liabilities only for shocks registered in the list at build time |
| 4 | Solve for a scalar over (2) or (3) | `solverlib.root / least_feasible / root_affine` over e.g. `lambda b: Path[s].Trial[b].min cash`; release of finished trials with `del Trial[b]` in a collect item | **Offered** (FW-1 builds the funding solve on it) |
| 5 | Aggregate across paths, shocks and blocks | `Path.collect()` with declared outputs (individual by path, sums); `almcore.aggregate.reduce(individual, name, 'mean'/'max'/'min'/'sum'/('quantile', q)/callable, blocks=)`; workers when `_mx_collect_workers` > 1 on free-threaded Python | **Offered** (no regulatory reductions in the core) |

Generic mechanisms a framework plugs data into:

| Mechanism | Status | Where |
|---|---|---|
| derived scenario sets, spread views, path registry | built; on `shifted` paths each currency's cash rate follows its shifted curve (C1), FX forwards those of the unshifted curves (`fx='flat'` holds spot) | `scenariolib.derived`, `model/views.py` |
| shocks (`Shock`, compounding attribute, `RiskPlan`), named combined stresses | built | `marketlib.shocks`, `universe.shock_list / stresses` |
| haircuts on receipts and on sale proceeds (by attribute, by time since purchase) | built | `portfoliolib.haircuts`, `RunSpec.haircuts`, `Run.haircut_rates` |
| eligibility and limit constraints for both strategies | built | strategy params `eligible`, `limits` |
| a framework's own strategy kinds; selection policy predicates | built | `build_model(strategies=)` -> `Strategy.registry`; `use_optimiser` (§4) |
| discount-curve role for liabilities | built (per build, not per call) | `liab_disc_role` |
| book-value columns | reserved: `pk_cost` (price paid) carried on cohorts; no amortised-cost accounting | `LegBook.pk_cost` |
| separate CSAs, thresholds, MTA, non-cash collateral | structure reserved (`CSA` fields, `CollateralUnits`, encumbered units); v1 is cash VM | `portfoliolib.csa` |
| one compiled model per model structure: compiled once from a small model (the designed trace sample) with the ranges declared for the largest case; a large model's inputs bound at load | built (owner, 2026-12-03) | `model.compile.compile_model(folder, T, ranges_T=600)`, `bind(target, source)`, `load_bound(compiled_dir, export_dir)`; `model.export.load(DIR, 'core_model_cy')` binds when DIR has no compiled package (`$ALM_COMPILED`, default `~/alm_build/core1/small`) |

## 9. What changed relative to X-INT, and why

| X-INT | CORE-1 | Why |
|---|---|---|
| `Market[as_of_month, scen_id, shock]` (dv01 key order) | `Path[s].Market[v, shock]` (§2.1 names s, v, shock; a child of the path) | owner: ARCHITECTURE §2.1 names; review finding 3 (released with the path) |
| `Labels` with integer codes tied to the set's role order | names on books; `attach` resolves once, checks, raises | owner's decision; X-INT finding 6 |
| `Portfolio[scen_id]` with References to the opening book and `Strategy` | `Path[s].Run[r]` with input `run_spec()`; opening position, node and strategy are data | item 3: any node, any portfolio, any strategy; framework trials derive from it |
| uncached `candidate_eval(t)` returning a tuple (pool evaluated 2-3 times) | child Space `Decision[dm]` with cached `pool`, `pool_values`, `pool_risk`; released after use | owner's decision; platform defect 12 |
| NNLS rule inside the model | strategy interface returning a `TradePlan`; rule and LP from X-OPT2 behind it | item 10; one interface |
| every cohort valued every month | `valuation='all'` or `'selective'` | owner's decision |
| linear rates-only buffer × multiplier | named combined stresses revalued (default), linear × multiplier as setting; net default, gross setting; buffer held between decisions | owner's decision; X-INT found the linear estimate a third short |
| collateral `[NS]` in USD | `[NS, C]` cash position by currency; CSA table by name | owner's requirement (separate CSAs, non-cash later) |
| no haircuts, eligibility, aggregation | built (§8) | ARCHITECTURE §4.6a |
| liabilities on curve 0 | named discount role; compression option; annuity option | items 9, 11 |

## 10. Where the code still assumes something specific

* The model: one reporting currency (the strategies take its index and any number of
  currencies); monthly steps; flows bucketed by calendar month; cash variation
  margin only (fully collateralised at the step); liabilities one-way coupled and in the
  reporting currency; market-value accounting (book value reserved).
* One cash floor (`cash_floor`) plus the margin buffer; the only liquidity test beyond it is
  "no negative cash" (`shortfall`). A EUR CSA (CPTY3) is in the test universe; its swaps keep
  their contract discount role (EUR collateralised in USD): the CSA currency moves the margin
  cash, it does not re-select the discount curve.
* Shocks a liability valuation can use are fixed at build time (`shock_list`).
