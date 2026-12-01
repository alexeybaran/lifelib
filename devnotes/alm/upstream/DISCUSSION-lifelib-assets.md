# Proposal for discussion: aligning the ALM asset layer with lifelib-assets

*Working input, **not to be sent**: the owner has decided that the whole architecture will be proposed to fumitoh after the research is finished, structured around asset, derivative, cash and portfolio interactions (see `PLAN.md` §10). Prepared 2026-12-01. Evidence and scripts:
`devnotes/alm/experiments/x-upstream/` and `devnotes/alm/decisions/D-UPSTREAM-lifelib-assets.md`
on branch `claude/lifelib-asset-alm-library-s3l80l` of `alexeybaran/lifelib`.*

## Why we are writing

We are designing an asset, derivative and ALM library for lifelib: fixed and floating bonds in
several currencies, swaps, FX forwards and swaps, ABS, a portfolio that is rebalanced against
lifelib liabilities, and Bermuda EBS (scenario-based BEL, risk margin, capital) on top. You have
started `lifelib-assets` (`BondPortfolio`). We want the two to be **one line of work, not two**,
and we would like to agree early on where the common ground is.

## What we propose

1. **`lifelib-assets` is the source of truth for contracts, conventions and cash flows.** We
   adopt its `bonds.csv` schema, date serials, enum codes, flow-inclusion flags, the
   `market_value = npv` policy, and its prepared flow arrays (`Legs`) as the layout of our
   fixed-income books. We do not write a second schedule, calendar or day-count implementation.
2. **Its tests are our tests.** Exact agreement with the oracle, 1e-12 against QuantLib, and
   compiled == export == modelx are the acceptance criteria for our valuation code as well.
3. **A batch valuation path on `Legs`, as an optional fast path beside the Cells.** For
   repeated valuation (many scenarios, dates, shocks, funding trials) we value the same prepared
   flows with a small kernel written in Cython's pure-Python mode. We would like to contribute
   it to `lifelib-assets` if you want it there.
4. **The ALM layers live outside `lifelib-assets`**: portfolio state and actions, instruments
   created during a run, liabilities, strategy, regulatory calculations.

## The evidence behind point 3

Same machine, same process, your generated portfolio (10,000 bonds, 13 dates, 1 scenario,
408,290 flows), CPython 3.13, one core, idle machine:

| | µs per bond valuation (`npv`) |
|---|---:|
| BondPortfolio compiled, modelx-cython 0.1.0 | 19.3 |
| BondPortfolio compiled, `bondportfolio/mx2cy-improvements` | 15.4 (12.4 with `infer_types` + `use_libm`) |
| BondPortfolio compiled, the `pr/collect` compiler series | 10.6 |
| Batch kernel on BondPortfolio's own `Legs` and curve inputs | 0.6-0.7 |

* The kernel's result is **bit-identical** to `Valuation.npv(b)` on all 130,000 bond-points,
  on all four builds. It keeps your operation order and conventions (zero-curve interpolation,
  the spread round trip, compoundings, occurrence flags); it is therefore derived from the same
  QuantLib code and carries the same notice.
* So the remaining 17-28x is not arithmetic: it is the cost of evaluating each formula as a
  cached scalar Cell (cache checks, per-flow and per-date reads, building each item). Our
  compiler work halved it relative to the released version, and BondPortfolio builds and passes
  its mode-parity tests on that compiler, but an order of magnitude remains.
* For the ALM this matters because valuation is repeated: a single Bermuda BEL is 9 prescribed
  paths x 5-25 funding trials x up to 600 months, and key-rate risk multiplies valuations by
  the number of shocks.

We are not suggesting the Cells are the wrong design for what BondPortfolio is for:
transparency and exact traceability to QuantLib are its point, and we rely on both.

## Where our needs go beyond BondPortfolio's current contract

| Need | Today in BondPortfolio | What we would build around it |
|---|---|---|
| Value per unit held, holdings elsewhere | `face_amount` is an input of the bond | flows per unit; quantities in the portfolio |
| Instruments created during a run (reinvestment, hedges), large candidate pools of which a few are bought | `Legs` built once from `bonds.csv`; compiled sizes fixed | `Legs` blocks per creation date ("cohorts") |
| Curve shocks and key-rate risk | one curve per `(scen_id, t)`; yield-based risk measures | a shock dimension; curve risk in one pass over the flows |
| Several curves at one date (currency, CSA, spread roles) | one curve and spread set per `(scen_id, t)` | curve roles |
| Floating coupons, swap and FX legs | not in scope of pureql | separate leg books until an oracle exists |

## Questions

1. Will `lifelib-assets` stay a separate repository or merge into lifelib? How should Python
   >= 3.13 and the BSD-3-Clause files be handled if it merges?
2. Can `Legs` be a stable public contract? Can flows be generated from a contract table
   in memory, without a fresh model instance and a CSV directory (needed for instruments
   created during a run)?
3. Would you accept the batch path for NPV and curve risk on `Legs` as an optional fast path?
4. Is "bit-exact" meant per platform? On Linux, pureql itself differs from 8 frozen golden
   values by 1-3 ulp while the model equals live pureql.
5. Are per-unit valuation, a shock dimension and several curves per date within the scope you
   want for `lifelib-assets`, or should they stay on our side of the `Legs` interface?
6. Does quantlib-migration plan floating coupons and indices?
7. How would you like `bondportfolio/mx2cy-improvements` reconciled with the `pr/collect`
   series? They conflict in 8 files; the series already covers typed uncached Cells and native
   math; `compiler_directives`, `param_type` and the reserved-name check are only on your branch.
8. Is an adapter from `lifelib-economic` scenarios to BondPortfolio's curve inputs planned? We
   are defining a scenario array schema and would rather share one.

## What we can offer now

* The kernel and its comparison harness (`kernel/bpkernel.py`, `kernel/compare.py`, `rerun.sh`).
* Results of building and testing BondPortfolio on the `pr/collect` compiler (fastest and
  smallest of the four builds here; one memory test skips because items are freed without the
  cyclic collector).
* A list of twelve modelx / modelx-cython defects found in our experiments, each with a
  reproducer, several with fixes in progress.
