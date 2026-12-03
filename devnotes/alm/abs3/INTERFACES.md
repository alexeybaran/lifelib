# ABS-3 — interfaces as built

ABS on the core through the core's supplied-rows contract (`core/INTERFACES.md` §2, "Rows
supplied by a Cell-modelled asset"). Conventions are the core's (ARCHITECTURE §2.1): cash
received > 0, value > 0, sensitivity = value(shocked) − value(base), names `s` path, `v`
node, `t` month.

## 1. What the portfolio sees: the hand-off (unchanged contract + core changes 2–5)

`Path[s].Supplier` is the only place the ABS lives. The portfolio calls three Cells and
reads one object type:

| Call | Returns |
|---|---|
| `Supplier.opening_rows()` | FlowBook of every opening deal's tranches (`Position(books=((cid, 'supplier'), ...))`) |
| `Supplier.candidates(dm)` | FlowBook of the deal issued at node dm + 1, or 0 (`Universe.flow_candidates`) |
| `Supplier.flowbook(i)` | FlowBook of deal i |
| `Supplier.resupply(keys)` | the rows named by `supply_key`s on this path (core change 4) |

A FlowBook row is one tranche per unit of its **original face**:

* `R[row, month]` realised receipts (the waterfall on the path), read month by month;
* `E[row, node, month]` receipts expected **as of the node** (the base view of the node),
  at every node of the deal's life;
* `V[row, node]` value as of the node: the leg kernel on the base view's expected flows;
* `K[row, node, k]` for `k_labels` = the five USD key rates and `par.USD` (flows
  re-projected under the shock: prepayment reacts) and the three credit-spread buckets
  (flows held: they do not depend on credit spreads), at every node where any run decides
  (`abs_params(...)['risk_nodes']`, from the run specs) and at the deal's cut-off; NaN
  elsewhere (a decision reading it there raises: core change 5);
* `last[row]` the legal final month (cut-off + 359): the row's maturity, never read from the
  realised path (core change 2);
* `L[row, node]` the model month of the row's last expected receipt as of the node, from the
  node's base view projected to the deal's end (not cut at the model's horizon: it may lie
  beyond it); node − 1 once nothing more is expected; NaN before the cut-off. Decisions read it
  as the row's tenor (`FlowBook.expected_last`).

Contract attributes: `family='ABS'`, `issuer='SPV<deal>'`, `rating` (A1, A2: AA; M: A; B:
BBB), `sector='SPV'` (the core's `Codes.sectors`: limits by asset class use it),
`half_spread` (bid-offer on price: **AA 15 bp, A 25 bp, BBB 40 bp**, 1.5x the core's
corporate levels of the same rating, rounded up), `liq_rank`, `zs`, `coupon`, `deal`,
`tranche`, `supply_key=(deal, tranche)`.

Nothing else: no ABS code in `almcore/portfoliolib`, `almcore/mandate`, `model/cells_run.py`
or `model/cells_decision.py`. The core changes made (REPORT) are about supplied rows in
general.

## 2. The model (`absmodel/build.py`)

`build_model(deals=make_deals(T, opening=..., offers=..., n_new=...), abs_params_=abs_params(T,
specs, ...), terms=None, **core_kwargs)`: the core's `build_model` unchanged, its toy
`Path.Supplier` deleted, the ABS built in its place:

```
AbsTerms               deal terms (References; abslib.params.DEAL)
AbsWaterfall           the waterfall as scalar Cells (ABS-2's, changes listed in cells_waterfall.py)
Path[s].Supplier       hand-off, observed rates per node, risk plans          (cells_supplier)
 `- Deal[i]            one deal; collect over the path's deals, released     (cells_deal)
     |- Wf             <- AbsWaterfall: the deal on the realised path
     `- Node[a]        the deal as of its month a = core node N0 + a; collect over the deal's
         |             nodes, released                                        (cells_node)
         `- View[x]    <- AbsWaterfall: view x of the node; released once read (cells_view)
```

Deals: opening deals (id < 0, cut-off node 0, a seasoned pool, a price per tranche) and new
deals (id dm, cut-off node dm + 1, a new pool on the market at issue, par). `abs_params`:
`market` (roles, mortgage-rate tenor and spread), `tranche` (ratings, roles, bid-offer),
`spread_mode` ('bucket' | 'held'), behaviour coefficients (ABS-2's standard model), labels,
`risk_nodes`, `threads` (the loan library's).

## 3. Market: read from the core only (`abslib/market.py`)

Every rate the ABS reads comes from `Path[s].Market[v, shock].context()`:

| ABS input | definition on the core's context |
|---|---|
| index `idx[w]` (floating loans, floating tranches) | one-month zero rate of `USD.IDX3M`, continuous |
| mortgage rate `mr[w]` (refinancing incentive) | 120-month zero rate of `USD.OIS` + 1.5 % |
| view from node v = N0 + a under shock j | months < a observed on the path (unshocked nodes before v); months ≥ a the forward values of `Market[v, j]` |
| discounting | the tranche's role (`AA/A/BBB.CORP.USD`, 'bucket'; `USD.OIS`, 'held') + its z-spread, in the leg kernel |

The core's named and key-rate shocks are the risk columns; EUR rate shocks are zero
exposure (USD deals); FX is handled by the FlowBook at package level.

## 4. Valuation conventions (`abslib/tranches.py`)

* Value at node v = the leg kernel (`assetlib.values`) on a book of the base view's expected
  flows (`assetlib.dated_book`, core change 1: per tranche an interest leg and a principal leg
  of FIXED dated flows paid at node `N0 + w`).
* **Defaults and losses** are in the flows (expected defaults, recoveries after the lag,
  write-downs by the waterfall); the spread carries no loss.
* **Spread**: z-spread calibrated so that value = price, with `solverlib.root`, then held.
  Opening deals: once, on the base path's (path 0) market at node 0, at the stated price
  (`absmodel.build.calibrate_opening`), and carried as deal data (`spec['zs']`) to every
  path, so a path stressed from node 0 values them off their price. New issues: on their
  own path at their cut-off, at par (the price they are offered at there). 'bucket'
  (default): over the rating's credit role, so the value follows the scenario's spread bucket;
  'held': over OIS, the whole spread held.
* **Risk**: rate columns re-project the live loans and the waterfall under the shocked view
  and value on the shocked context (prepayment-adjusted, negative convexity visible); spread
  columns are the kernel's analytic risk on the base flows.

## 5. No look-ahead

A node reads: the loans' states at its month (the path projection saves them at every
month), the deal's waterfall state at its month (`Wf`), observed rates at nodes before it,
and the contexts at its node. Realised receipts R are read by the portfolio only as months
pass. The maturity is stated (legal final); the tenor at a node is L at the node (the node's own
projection). The opening z-spread is deal data (calibrated on the base market).
A run opening from another path's state re-supplies its rows on its own path (core change 4).

## 6. Reserved: balance-linked (amortising-with-the-pool) swaps — not built

A swap whose notional follows a tranche's (or the pool's) balance is the natural hedge of a
prepaying asset. Route, keeping the contract:

1. The supplier states the swap as **its own row**, not as a leg book: its notional schedule
   is the tranche balance *expected as of each node* (the base view's balances), so its
   expected settlements, value and risk as of node v are those of a swap on that schedule,
   priced by the leg kernel on a `dated_book` of the fixed and floating flows (floating
   coupons forward-projected on the node's context). Realised settlements follow the
   realised balance on the path. All four tables (R, E, V, K) are then as for a tranche.
2. What the contract lacks for it today: (a) a **derivative** flag per supplied row
   (`pk_has_deriv`, `pk_netting`, `pk_deriv_ratio` are fixed to "cash instrument, no netting
   set" in `FlowBook._init`), so its value is not collateralised, it enters no netting set's
   margin, and the buffer's stressed derivative change (`dvd`, zero for flow books in
   `Decision.unit_dvd`) ignores it; (b) the **stressed value** under the named stresses per
   node (the buffer's `dvd` columns), which the supplier would have to hand over (a fifth
   table, value under each named stress per node), since the stresses re-project the pool.
3. Package with the tranche (a hedged tranche as one unit, like the core's asset swaps) only
   once (a) exists: a package mixing a supplied cash row and a supplied derivative row needs
   the FlowBook to carry package structure (legs with ratios), which it does not.

Until then a tranche is hedged by the core's par swaps at the key tenors (tested:
`tests/test_hedge.py`), which the rule and the optimiser already trade.

## 7. Files

| | |
|---|---|
| `abs3_path.py`, `build_ext.py` | paths; builds named by source hash (`~/alm_build/abs3/core-<tag>-<hash>`, `loanlib-<tag>-<hash>`) |
| `abslib/` | `params`, `pool` (ABS-2's tapes, coupons from the core's market), `market` (rows from contexts), `tranches` (leg books, calibration) |
| `absmodel/` | `build`, Cells modules, `compile` (export, trace sample, declared ranges). Named `absmodel` (not `model`): the core's package is `model` and an export pickles by module path |
| ABS-2 (`experiments/abs2/loanlib`) | the loan library, by import, unchanged |
| `tests/`, `bench/`, `results/`, `rerun.sh` | see README / REPORT |
