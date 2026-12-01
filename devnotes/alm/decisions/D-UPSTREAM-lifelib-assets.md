# D-UPSTREAM — how the ALM asset layer relates to `lifelib-dev/lifelib-assets`

**Status:** proposed by the orchestrator, 2026-12-01; for the owner's confirmation and for
discussion with fumitoh. Evidence: [`experiments/x-upstream/REPORT.md`](../experiments/x-upstream/REPORT.md),
re-run by the orchestrator (below).

## Decision

**Align on contracts, conventions and tests; deviate on the valuation engine and on everything
around it that the ALM needs.** Concretely (option B of the report):

1. **Adopt** BondPortfolio as the convention-exact layer from *contract terms to dated cash
   flows*, and as the test oracle. Its prepared flow arrays (`Legs`: `cf_lo`, `cf_date`,
   `cf_amount`, notional schedule, per-bond fields) become the field names of our `FixedBook`.
   Adopt its `bonds.csv` schema, integer date serials, enum codes, flow-inclusion flags, the
   `market_value = npv` policy, and its test discipline (exact match against an oracle, 1e-12
   against QuantLib, compiled == export == modelx).
2. **Deviate** for repeated valuation and risk: batch kernels over the prepared flows, not one
   model item per (scenario, date) with scalar Cells per bond and flow.
3. **Deviate** on what BondPortfolio does not have and does not plan: quantities per unit held
   with holdings in a portfolio, instruments created during a run (cohorts, candidate pools),
   a shock dimension and key-rate risk, several curves per date (currency, CSA, spread roles),
   floating and derivative legs, portfolio actions, liabilities.
4. **Offer upstream** the batch NPV kernel as an optional fast path on `Legs` (option D), since
   it is bit-exact; do not make our plan depend on its acceptance.

## Evidence

| Fact | Number | Source |
|---|---|---|
| A batch kernel on BondPortfolio's own flows and curves reproduces `npv(b)` bit for bit | 130,000 of 130,000 bond-points, on all four compiled builds | agent; **reproduced by the orchestrator** |
| Cost of one bond valuation, compiled model, released modelx-cython 0.1.0 | 17.6 µs | orchestrator re-run (agent: 18.0) |
| Same, upstream `bondportfolio/mx2cy-improvements` branch | 15.4 µs (13.1 with its extra spec keys) | orchestrator re-run |
| Same, the owner's baseline (`pr/collect-10`) | 9.7 µs | orchestrator re-run (agent: 9.0) |
| Batch kernel, same process, same inputs | 0.58-0.70 µs (about 20 ns per live flow) | orchestrator re-run |
| **Ratio model : kernel** | **13.9x on the baseline, 30x on the released compiler** | orchestrator re-run |
| Key-rate risk, 10,000 bonds x 15 shocks | ~1.35 s on the model (best build) vs ~90 ms on the kernel; budget 25 ms | agent, derived from the above; not re-run |
| Fixed per-item cost, compiled sizes fixed at build (<= 12,000 bonds), universe fixed once flows are built, one curve per (scenario, date) | — | agent, from the source and docs |
| BondPortfolio builds and passes its mode-parity tests on the owner's baseline, where it is also fastest and uses least memory | 16 passed, 1 skipped | agent; not re-run |
| Upstream scope: fixed and zero-coupon bonds; no floaters, swaps, FX, multi-currency, portfolio actions or liabilities planned | — | upstream `docs/plan.md` |

Orchestrator re-runs: first under load (figures in the table), then alone on the idle machine (load 1.2-1.5): 130,000 of 130,000 bit-equal; model 19.3 / 15.4 / 12.4 / 10.6 µs for released / branch / branch+keys / baseline; kernel 0.59-0.69 µs; ratios 28x / 26x / 18x / 17x. First run: `quiet-run bash rerun.sh kernel`, 10,000 bonds x 13 dates x 1 scenario,
CPython 3.13, pinned to one core, machine load 2.2-3.1 (other agents still running, so absolute
times are a little high; the bit-equality and the ratios are the result).

## Why not the alternatives

* **Build on BondPortfolio and extend it (A).** The gap is representation, not arithmetic: the
  answers are identical and the Cell-per-formula form is still 14x slower on the best compiler
  available. Funding trials and nested valuations repeat valuation millions of times; cohorts,
  shocks, units and several curves would each change its core contract. This path most likely
  ends as a fork of a project whose stated principle (every formula a Cell, transcribed from
  QuantLib) we would be breaking.
* **Ignore it and build independently (C).** We would re-implement and re-validate calendars,
  schedules, business-day adjustment and day counts that upstream has already tested against
  QuantLib, and create a second vocabulary for the same contracts.

## Consequences

* A kernel that reproduces BondPortfolio's curve, spread and compounding formulas bit for bit
  is derived from QuantLib through it and must carry the BSD-3-Clause notice and the
  non-endorsement clause in source and wheels. A textbook continuous-compounding kernel is not
  derived, but it is **not** an acceptable shortcut where spreads are quoted otherwise: it
  changed values by up to 57% in the comparison.
* Flow generation costs about 150 µs per bond in BondPortfolio. That is paid once per
  instrument created, which is acceptable for cohorts but should be measured for large
  candidate pools (evaluate candidates with the kernel on flows generated in batch).
* Its golden test values are Windows results and differ from a Linux run of the oracle itself
  by 1-3 ulp (agent's finding, not re-run): keep golden values per platform.
* Upstream's compiler branch conflicts with the owner's `pr/collect` series in 8 files (50
  hunks). The baseline already covers its typed uncached Cells and native math; its
  `compiler_directives`, `param_type` and reserved-name check are not in the baseline.

## What would reopen this decision

* The compiler closes the gap to within ~2x for scalar Cells over flows.
* fumitoh widens lifelib-assets' scope to cohorts, shocks and multi-curve valuation, or accepts
  the batch fast path as the main engine.
* Our batch kernels cannot keep exact agreement with the oracle once floaters and settlement
  conventions are added.

## Questions for fumitoh

1. Will lifelib-assets merge into lifelib or stay separate (Python >= 3.13, BSD-3 files)?
2. Can `Legs` be a stable public contract, and can flows be generated from a contract table
   without a fresh model instance and a CSV directory (needed for cohorts created during a run)?
3. Would an optional batch fast path for NPV and risk on `Legs` be accepted (bit-exact here)?
4. Is "bit-exact" meant per platform?
5. Are several curves per (scenario, date), a shock dimension and per-unit valuation in scope?
6. Does quantlib-migration plan floating coupons and indices?
7. How should the bondportfolio compiler branch be reconciled with the `pr/collect` series?
8. Is an adapter from lifelib-economic scenarios to BondPortfolio's curve inputs planned?
