# X-DERIV — floaters, swaps, FX and collateral as legs + packages (REPORT)

Run alone on a 4-core machine (load 0.1-0.6), CPython 3.13.18, Cython 3.3.2, QuantLib 1.44 (PyPI), numpy 2.5.5,
owner's modelx / modelx-cython branches. Kernel timings: compiled, `taskset -c 0`, fresh process, min of 9
repeats after a reported warm-up, a fresh market (cold memo) in every repeat. Record of numbers:
`results/rerun_20261201_232922/`. `rerun.sh` reproduces all of them (45 s with cached books, ~3 min cold).

## What was built

| Piece | Where | Size (sloc) |
|---|---|---|
| Schedule layer: BondPortfolio's `Legs` generates every leg's accrual/payment dates; its `Dates.advance`/`year_fraction` give fixing and index dates | `xd/sched.py` | 109 |
| Leg books: CSR flows per unit notional, signed; packages = CSR legs with fixed ratios; families BOND, FRN, IRS, FXFWD, FXSWAP, XCCY, PKG; `take`, `reprice` | `xd/legbook.py` | 323 |
| One Cython kernel for all families: value + all shocks in one pass, receipts on a path, package aggregation (FX at spot parity) | `xd/legkern.py` | 618 (incl. the v1 reference) |
| Minimal market (swappable for X-MKT): curve roles, FX quote, fixing history with cutoff | `xd/mkt.py` | 111 |
| QuantLib oracles, risk oracle, C15 test, pytest | `tests/` | — |
| Portfolio (live modelx, reduced x-skel): packages, netting sets, per-currency cash, FX conversions, cash VM, identity Cells, decision cohorts from candidate pools, independent replay | `portfolio/` | 613 |

Floating coupons: a fixing dated on or before the valuation date is read from the history (QuantLib reads
today's fixing if present); a later one is forecast `(P(s)/P(e) - 1)/tau` on the projection curve. Receipts
`R[leg, month]` use the path's fixings (a fixing dated in month u is the forward on the curve observed at the end of
month u-1). Each leg discounts on its own curve role (currency x CSA). Shocks: 5 key rates (2/5/10/20/30y, per
currency or all currencies), basis (EUR.USDcsa), spread (credit legs), FX (relative bump of the spot quote).

## H13 — oracle parity (holds, far inside 1e-10)

QuantLib builds its own schedules and coupons (`FloatingRateBond`, `VanillaSwap`, `Swap` of `FixedRateLeg`/`IborLeg`
with payment lag, `FxForward` + `DiscountingFxForwardEngine`, `ConstNotionalCrossCurrencyBasisSwap` +
`DiscountingConstNotionalCrossCurrencySwapEngine`); it shares only terms, curve nodes, the FX quote and fixings.

| Check | Cases | Worst |
|---|---|---|
| Value per unit notional: FRN; IRS payer single-curve, receiver dual-curve, payer with 2-day payment lag, EUR receiver; FX forward with/without basis; FX swap; XCCY — at t0 and at a later date that is itself a fixing date (2-4 fixed coupons live), par and indexed IborCoupons | 36 | **1.25e-16** (rel. to gross leg PV 1.0e-15); pure Python identical |
| Risk: every shock (5 KR x 2 ccy, basis, spread, FX) vs QuantLib curves rebuilt with `PiecewiseZeroSpreadedTermStructure` / `ZeroSpreadedTermStructure` / bumped quote | 224 | **9.1e-16** per unit |
| XCCY par basis vs `fairRecSpread` | 1 | 1.5e-18 |
| No look-ahead: value and risk with fixings after the date added (and corrupted) | all | 0.0 |
| Compiled vs pure-Python kernel | all | ≤ 1e-12 rel. (test) |

### Conventions needed to match (C15 evidence)

| Convention | Value used | BondPortfolio provides? |
|---|---|---|
| Schedule: Backward, TARGET / US Settlement, MF, EOM; accrual Act/360, 30/360 BB; fixed coupon amounts; pay date = adjusted accrual end | as QuantLib | **yes** (`Legs`) |
| Flow inclusion: pay date > valuation date | as QuantLib | yes (R/T/F flags) |
| Payment lag (business days on payment calendar, from accrual end) | IRS lag 2 tested | no — added with `Dates.advance` |
| Fixing date = accrual start − fixing days (index calendar); index value date | +2 business days | no (engine yes) |
| Index end date: par coupons (QuantLib default: next fixing's value date) or indexed (value date + tenor, MF) | both tested | no |
| Forecast `(P(s)/P(e)-1)/τ`, τ Act/360 on index dates; amount `(g·F+s)·accrual·nominal` | — | no |
| Fixing on the valuation date read from history | QuantLib default | no |
| XCCY exchanges on min accrual start / max accrual end of *both* legs, adjusted per leg calendar | found in QuantLib source | no |
| FX: quote for spot date (T+2, joint calendar); foreign leg value carried to spot on its own discount curve, converted, discounted on USD.OIS | as QuantLib FX engines | no (single currency) |
| Curves: log-linear DF on Act/365F node times (whole days) | `DiscountCurve` | different (ZeroCurve) — market's choice |
| Overnight compounded coupons, resetting XCCY, stubs | **not built** | no |

Without the spot-parity convention an FX forward discounted on EUR.ESTR missed QuantLib by 2.3e-6 per unit. With
dates moved to month ends (integer months) values move by **3.5e-5 to 2.1e-3 per unit** (`c15_dates.txt`).

## Performance (compiled, one thread)

Unit cost, ns per live flow (2,000 instruments per family; W2 shocks = base + 5 KR + spread + FX):

| Family | Live flows | Value | Value + W2 risk | + 13 shocks | Snapshot incl. packages | v1: value / W2 risk | Prep ms/instr |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed bond | 35,378 | 17.9 | 42.3 | 41.6 | 41.4 | 24.3 / 57.3 | 5.9 |
| FRN | 32,758 | 17.9 | 76.9 | 83.1 | 78.8 | 55.8 / 128.5 | 4.4 |
| IRS | 136,829 | 10.3 | 57.4 | 63.9 | 60.2 | 46.6 / 106.1 | 15.2 |
| FX forward | 4,000 | 21.9 | 43.7 | 48.8 | 70.9 | 34.9 / 67.5 | 0.02 |
| XCCY | 66,187 | 12.2 | 62.3 | 68.5 | 64.6 | 54.5 / 126.4 | 8.7 |

Baselines on the same flows: X-UNIT's fixed kernel 10.7 (value) / 29.4 (14 shocks); a dedicated IRS kernel
(`bench/dedicated.py`, same mathematics) 7.8 / 52.5 vs the leg kernel 10.3 / 56.8 for 5 key rates.
v2 = per-day DF memo (exact: flows fall on whole days), sparse shock deltas; v1 kept for reference.

**W2: 10,000 mixed instruments** (3,948 bonds, 2,024 FRN, 2,006 IRS, 983 FX forwards, 1,039 XCCY; 14,028 legs,
274,391 live flows): base + 7 shocks **15.4 ms** (median 15.9); base + 13 shocks 16.2 ms; value only 3.5 ms;
peak RSS 163 MB. **Budget 25 ms: met.** Generated C of `_logdf`, `_df`, `_sparse`, `leg_value_risk`,
`leg_receipts`, `pkg_value_risk`: zero Python C-API calls (`audit_c.json`).

## Portfolio: hedges, cash accounts, collateral (72 months, one path, stress in month 30)

Opening book: three USD bonds, a USD FRN, **EUR bond + EUR payer IRS + XCCY** (asset-level FX hedge, one tradable
unit, synthetic USD FRN) and **USD bond + payer IRS** (asset swap), both in netting set CPTY1. Annual decisions:
candidate pool = 10y par bond + receiver par swaps 2-30y; par rates set inside the Cell; swaps sized in signed
units on the 5-key gap (a negative receiver is a payer), netting set CPTY2; selected rows become the cohort. EUR
swept to USD every month (explicit conversion, 3 bp). Cash VM per netting set at the step, USD CSA at the OIS rate.

| | No buffer | Buffer = linear stressed VM (+150 bp) |
|---|---:|---:|
| Identities, max abs (balance ~127): cash by currency / value / parts incl. collateral / collateral = MTM | 1.3e-15 / 2.4e-14 / 4.3e-14 / 8.9e-16 | 1.8e-15 / 2.8e-14 / 4.3e-14 / 8.9e-16 |
| Independent replay (cash, units, collateral) | 5e-17 / 0 / 0 | 6e-17 / 0 / 0 |
| Stress month: margin call (CPTY1 receives 3.86, CPTY2 pays 9.31) | 5.45 | 5.92 |
| USD liquidity before sales | −4.17 | +2.98 |
| Forced sales | FRN 2.80 units, **EUR package 1.43 units (partial, legs at fixed ratios)** | none |
| FX delta per 1% EUR before / after the sale | −0.0027 / −0.0021 | −0.0026 / −0.0021 |
| Months with sales / total costs | 45 / 0.124 | 15 / 0.097 |

**Buffer the mandate needed: 4.17 (3.3% of assets)**; the ex-ante estimate from netting-set key rates was 9.58
(gross per netting set, ignoring CPTY1's inflow; realized CPTY2 call 9.31). The asset swap matures (month 47) as
one unit. Model run 0.13 s live; instrument preparation 1.7 s.

## Decisions

**C9 — legs + packages.** One kernel (≈350 lines of hot code) values six families at 1e-16 of QuantLib; a new
family costs 3-17 lines of leg construction and no kernel code (FXSWAP 6, FRN 8, IRS 15, XCCY 17). A dedicated
IRS book saved 24% (value) and 8% (risk) of time for 138 lines that cover one family and duplicate the market and shock code.
Packages make asset-level hedges tradable units (partial sale, maturity, netting set per package) for free.

**C10 — cash VM at the step: adequate for v1** (identities exact, liquidity stress visible, buffer sizable from
key-rate risk). It misses intra-month peaks (daily VM), thresholds/MTA/independent amounts, initial margin, non-cash
collateral and haircuts, settlement lag, CSA rate ≠ OIS, collateral in a currency other than the cash need, and
counterparty default. Needed buffer must be set on per-netting-set gross calls.

**C15 — exact dates in contracts, month index only for R.** Legs keep payment, fixing, index start/end dates
(serials) and precomputed accrual and index fractions; month indices alone cost 1e-4-1e-3 per unit.

**Cohorts (§4.2a) need:** candidate *schedules* prepared before the run (dates are path-determined) and rates set
in the run by `reprice` (array work); `take(candidates, selection)` on packages; signed units for derivative
packages; per-leg `deriv` flags (net liquidity of a sale = cash-instrument part; derivative part returns its
collateral); an append-only path fixing history.

**R1 / SBA needs:** path-dependent floating receipts per path; collateral calls per path inside each trial and a
liquidity test on them (E8.3f); monthly hedge replacement at most (the monthly step matches); D&D haircuts on
cash legs only (package's bond leg), never on swap legs; an FX path along prescribed paths (R1 open question 3).

## Platform gaps

* **modelx:** assigning an input Cells of another model inside a formula is refused, and the refusal surfaces as
  `TypeError: not enough arguments for format string` (`"... %s" % key` with key `()` in
  `cells.py:set_value_from_key`). Reproducer: `repro/repro_assign_in_formula.py`. Consequence: a Cell cannot
  drive BondPortfolio (its `Data.input_path` is such a Cells) to create instruments during a run.
* **BondPortfolio (live modelx) flow generation: ~6 ms per schedule**, plus ~0.2 ms per new fixing date;
  10,000 mixed instruments take 75 s. Needs export/compiled flow generation from a contract table without a
  CSV directory (D-UPSTREAM question 2).
* The per-day DF memo is written by the kernel: one market per worker thread.

## What failed, what was not run, uncertainties

* First FX-forward oracle missed by 2.3e-6 (one market-wide "FX today"); fixed by the spot-parity convention.
* Not built: overnight-compounded (SOFR/ESTR) coupons, resetting XCCY (QuantLib's `MtMCrossCurrencyBasisSwap`
  is available as its oracle), caps/floors, stubs, amortising notionals, hedge rolling, initial margin.
* Not run: multi-worker timings; export/compiled portfolio; W1-size portfolio with derivatives; intra-month VM.
* The path market is synthetic and simple; the margin numbers illustrate the mechanism, not a calibrated stress.
* Decision months can end with cash −0.0016 (1e-5 of assets): hedge costs are paid after reinvestment is sized.
