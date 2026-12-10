# Single precision without double variables: why double was needed, and the ways around it

Measured with a copy of the reference interpreter (`xinterp.py`; nothing under `backends/` or `looptool/` was
changed), on the shipped and timing books (MYGA, ULSG, VA) and the shipped and twins1050 books (DV01). "Measured" means
a number produced by a script in this folder; "estimate" means a cost on the RTX 3070 or an argument. Every test is
the unchanged one (`checks/`, a snapshot of `backends/precision`), except DV01, which uses the owner's new target:
**total DV01 and total CS01 at the first close, each within 0.5% of float64** (`runlib.dv01_scored`). A **score** is
the largest (worst value / limit) over all tests and both books: below 1 passes, below 0.5 has the factor-2 margin.

## Summary

Single precision (float32) keeps about 7 significant digits: every operation may be off by up to 6e-8 of its result.
That is plenty for almost every quantity in these models. Double was needed in a few places only because of
**four mechanisms that magnify those tiny errors**:

1. **Forming a number near 1 and then removing the 1.** `(1 + 3%) ** (1/12) - 1` computes 1.00247 and keeps only
   the 0.00247: the error of the big number lands on the small one, 400 times larger (measured: 2.1e-5 instead of
   6e-8). The same happens in `1 - (1 - q) ** (1/12)` for decrements and, more quietly, in `av * (1 + r)`, where
   rounding `1 + r` loses part of `r`.
2. **Compounding.** That rate error repeats every month, so after 495 to 731 months the account value is off by
   the per-month error times the number of months (MYGA: 2.5e-5 at maturity).
3. **A small net of large amounts** (ULSG's shadow account): the error of the gross amounts becomes a large share of
   the net.
4. **Bump and revalue (DV01, CS01)**: the answer is the small difference of two large present values that are each
   rounded on their own, so their relative error is multiplied by PV / DV01 (about 1,200 at 1 bp, 48 at 25 bp).

The fixes are cheap and mostly mechanical. **Measured result: every model passes in all-single, with no double
variable in the month loop:**

| model | all-single today | with the fix | the fix |
|---|---|---|---|
| MYGA | 0.818 (passes, thin) | **0.127** | two formula forms the converter can apply: rates via `expm1`/`log1p`, growth as `av + av*r` |
| ULSG | **4.82 (fails)** | **0.129** | the same; the decisive part is folding `1.055 ** (1/12) - 1` once in float64 |
| VA | 0.439 | 0.291 | the same (not needed to pass) |
| DV01 25 bp, new target | 0.137 | **0.012** | CS01 computed in the report from one route (no model change) |
| DV01 1 bp, new target | **3.42 (fails)** | **0.070** | tangent (derivative) mode in single precision; or 0.35 with a Kahan accumulator |

The published double sets (MYGA 2 names, ULSG 1, DV01 at the start of this study 9) scored 0.299, 0.298 and 0.137
(the DV01 set has since been emptied by the coordinator, consistent with the 0.137 measured here).

## Part 1: why, by measurement

**Method** (`part1_trace.py`, `out/part1_*.json`). For every floating variable, three runs: float64; all float32;
and a *replay*, in which each body computes in float32 from the float64 values of its inputs. Replay minus float64 is
the error **injected** at that variable; float32 minus float64 is the **total** error, the rest being **inherited**.
Separately, for every variable X, the model was run in float64 with only X's own formula in float32 (`*_sites`
groups): the score that one site causes. u = 6e-8 is float32's rounding unit.

**MYGA** (injected error relative to the value, median over policy-months; site score):

| variable | injected | total at maturity | site score | class |
|---|---|---|---|---|
| `credit_rate_mth` = (1+i)^(1/12) - 1 | 7.9e-6 (130 u) | 7.9e-6 | **0.889** | (a) cancellation, ×400 at 3% |
| `av_pp` = (...) * (1 + credit_rate_mth) | 3e-8 per month | 1.5e-5 | **0.826** | (b) compounding of the rounding of 1 + r (absorption) |
| `mort_rate_mth` = 1 - (1-q)^(1/12) | 2.5e-6 (max 2.2e-5) | same | 0.226 | (a), ×1/q |
| `lapse_rate_mth` | 1.1e-5 (max 3.5e-5) | same | 0.187 | (a) |
| `mva_rate` = (locked yield - current yield) × term | 7.6e-6 (max 1.3e-4) | same | 0.127 | (a) difference of two market yields; the floor that remains |
| `pols_if_at_BEF_NB` = pols × (1-q)(1-l)... | 3e-8 per month | 1e-6 | 0.116 | (b), mild |
| every other variable | 1 to 3 u | ≤ 2.6e-5, inherited | ≤ 0.02 | none |

The chain: the monthly rate is wrong by 7.9e-6 of itself, which is 2e-8 of the account per month; rounding `1 + r`
adds up to 6e-8 per month, the same every month. Over 495 months they add to 1.5e-5 of the account (synthetic check,
`ff_study.py`: 2.45e-5 after 495 months at 3%). The maturity benefit is that account, so test (ii) on
`claims_maturity` reads 8.2e-6 of 1e-5. **Fixing the rate alone makes it worse (0.943)**: the two errors had partly
cancelled; both must go (0.127).

**ULSG.** One site decides: `sg_rate_mth = 1.055 ** (1/12) - 1` alone in float32 scores **4.69**; the next is 0.253.
Its float32 relative error is 8.8e-6 (×150 by cancellation). Per month that is 3.9e-8 of the shadow account,
compounded over 731 months (×731), and the shadow account is a net of premiums against charges whose final error
reaches 4.8e-3 of the policy's largest value: a further factor of about 150 from (c) (inferred from the two measured
ends). ULSG's account already uses the good form `sg + sg * r`.

**VA** passes in float32 (0.439); the largest injections are again `lapse_rate_mth` (3.9e-6) and `mort_rate_mth`
(8.1e-7); the binding test is (ii) `net_cf` at 4.4e-6.

**DV01 by bump and revalue** (close −1, 25 bp; `out/part1_dv01_25bp.json`). The error of a difference is (error of
each level that is not shared) × (level / difference):

| variable | level error (total, median) | level / (base − shocked) | bitwise equal in base and shocked item | error of the difference |
|---|---|---|---|---|
| `credit_rate_mth` | 1.0e-5 | 6 | 88% | 1.1e-4 |
| `av_pp` | 3.3e-6 | 82 | 65% | 1.3e-4 |
| `lapse_rate_mth` | 1.1e-5 | 7,200 | 96% | 22% |
| `pols_if_at_BEF_NB` | 1.1e-6 | 45,000 | 30% | 2.0% |
| `net_cf` | 2.9e-6 | 10,000 | 20% | 0.6% |
| `pv_acc` | 1.8e-5 | 1,600 | 13% | 7.4e-4 |
| `mort_rate_mth`, premiums, expenses rates | — | not shock-dependent | 100% | 0 |

Why a **whole chain**: the shock moves the market rate, hence the credited rate at renewal and the dynamic lapse,
hence the account, the in-force, every claim and the net cash flow. Each of these differs between the base and the
shocked item, so from the first difference on the two are rounded independently (13 to 30% of values still
bitwise equal). A variable the shock does not touch costs nothing: its rounding is identical in both and cancels.
The in-force changes by only 1/45,000 of itself, so its ordinary 1e-6 rounding is a 2% error of its own change. Making
one link double does not help while its neighbours stay single; that is why five searches needed 21 names at 1 bp.

**What matters for the new target** is only the total over 12 keys at time 0: total DV01 is 8.4e-4 of the PV at
1 bp and 2.1% at 25 bp, so the PV's unshared error (about 1e-6 of the book PV) is magnified about 1,200 times at 1 bp
and 48 at 25 bp. Measured float32 total DV01 error: 1.3e-3 to 1.8e-3 at 1 bp, 3.7e-5 to 6.0e-5 at 25 bp: both inside
0.5%. Per key the ratio is 25 times worse again, hence the 7 to 12% key-rate errors of the earlier tests.

**CS01 fails at 1 bp for a different reason (measured, `cs01_mechanism.py`):** the report computes
`cs01_k = base + Σ cf · P_k`, with `base` from the float32 accumulator inside the loop and the shocked sum in
float64 in the report. The two routes differ by 1.47e-6 of the PV in float32 (4e-16 in float64), and `base` enters
**each of the 12 keys**, so the total CS01 (1.03e-3 of the PV) is off by 12 × 1.47e-6 / 1.03e-3 = **1.7%**
(measured 1.71%). At 25 bp the same 1.76e-5 is 0.07% of a CS01 25 times larger.

## Part 2: ways around it, each measured

### 2.1 Stable formula forms (`transforms.py`; converter-recognisable patterns)

| pattern (original) | stable form | where |
|---|---|---|
| `(1 + i) ** (1/12) - 1` | `expm1(log1p(i) / 12)` | credit_rate_mth, inv_return_mth, mgsv_rate_mth |
| same with a literal i | folded once in float64 at conversion | ULSG sg_rate_mth, guar/loan rates |
| `1 - (1 - q) ** (1/12)` | `-expm1(log1p(-q) / 12)` | mort_rate_mth, lapse_rate_mth |
| `A * (1 + r)` | `A + A * r` | av_pp, mgsv_pp, loan balances, VA fund growth |
| `A * (1 - q)` | `A - A * q` | in-force chain |
| DV01 `(P ** (-12/n) + b) ** (-n/12)` | `P * exp(-(n/12) * log1p(b * P ** (12/n)))` | mkt_price (hand-written) |

Monthly-rate error, float32 (measured): 2.1e-5 → 9.3e-8 at 3%; 8.8e-6 → 7.3e-8 at 5.5%. Account after 495 months:
2.45e-5 → 2.3e-7 (`out/ff_study.json`).
**Float64 results:** the rewritten models pass their own checkers (`out/f64_rewrites_checker.txt`; largest
difference 1.4e-6 absolute in ULSG, all within 1e-6 + 1e-10·|ref|); DV01 totals move by ≤ 4e-12.

| model (float32) | as written | stable rates only | growth only | both | smallest pair |
|---|---|---|---|---|---|
| MYGA | 0.818 | 0.943 | 0.808 | **0.127** | credit_rate_mth + av_pp: 0.299 |
| ULSG | 4.82 | 0.129 | 4.82 | **0.129** | sg_rate_mth folded: 0.298 |
| VA | 0.439 | 0.593 | 0.291 | **0.291** | unit_growth_any: 0.299 |

Cost (measured, floating node evaluations per policy-month): MYGA 141.5 → 165 (the interpreter evaluates `A` twice
in `A + A*r`; a compiler shares it), `pow` 6.1 → 3.1 plus 3 `expm1` and 3 `log1p`. On a GPU `powf` is itself a log
and an exp, so the transcendental cost is about equal (estimate). Against mixed: MYGA's published set costs 7.0 double
operations per policy-month including one double `pow` (about 64 single-op slots each on the RTX 3070, estimate);
the rewrite costs none. Risk: low; the forms are exact identities and the float64 results are unchanged.

### 2.2 Compensated accumulation

In the DV01 valuation loop (Kahan on `pv_acc`: 3 extra float32 operations per item-month; Neumaier: 6):

| DV01, float32 | total DV01 | total CS01 | score |
|---|---|---|---|
| 1 bp, plain | 1.3e-3 / 1.8e-3 | 1.7e-2 / 3.2e-3 | 3.42 |
| 1 bp, Kahan | 1.6e-3 / 1.7e-3 | 5.6e-4 / 5.8e-4 | **0.347** |
| 25 bp, plain | 3.7e-5 / 6.0e-5 | 6.8e-4 / 1.2e-4 | 0.137 |
| 25 bp, Kahan | 6.1e-5 / 6.5e-5 | 2.7e-5 / 2.9e-5 | **0.013** |

(shipped / twins1050.) Kahan removes the accumulator's error (CS01 ×30 better) but not DV01's, which comes from the
independently rounded chains. Synthetic 495-term present values (`ff_study.py`): sequential 7.4e-7 of Σ|terms|,
pairwise 1.6e-7, Kahan 1.5e-8, Neumaier 1.3e-8. Pairwise needs the terms stored or a log2(n) stack of partials, a
poor fit for a month loop; Kahan is the one to use. MYGA's `interest_credited_pp` with Kahan: no change (0.818):
it is not the binding chain. Monthly book totals are already float64.

### 2.3 Difference by derivative: tangent (forward) mode

Each floating value carries 12 tangents d/ds_k for the 12 key-rate shocks at zero; one item per close replaces 13.
The only model-specific line is the seed in `mkt_price`, dP/ds_k = −(n/12)·P^(1+12/n)·w_k(n); the rest is the
chain rule applied by the interpreter (`xinterp.Dual`). DV01_k = h·Σ dPV/ds_k, CS01_k = h·Σ cf·dP_k/ds_k.

| | total DV01 | total CS01 |
|---|---|---|
| tangent float32 against tangent float64 (precision only) | 1.0e-6 / 1.5e-6 | 1.6e-6 / 1.8e-6 |
| tangent float32 against bump-and-revalue float64 at 1 bp | 3.3e-4 / 3.5e-4 | 2.8e-4 / 2.8e-4 |
| tangent float32 against bump-and-revalue float64 at 25 bp | 0.83% / 0.87% | 0.70% / 0.71% |

Single precision is no longer the issue: the float32 tangent equals the float64 tangent to 1e-6, and key rates to
1e-5. What remains is the difference between a derivative and a 25 bp finite difference (curvature, §2.6). Against
the 1 bp target the score is **0.070**. Cost (measured, interpreter counts per projection-month): bump and revalue
1,562 operations of which 93.5 transcendental (13 items); tangent 98 value operations + 832 tangent element
operations, 6.2 transcendental: 0.6 times the operations and 1/15 of the `pow` calls. Risks: kinks (floors, `max`,
the dynamic-lapse branches) are differentiated on the branch taken; a finite shock that crosses one differs (it is
visible above 25 bp, §2.6). A converter can generate it from a declared shock; registers grow by 12 floats per live
shock-dependent value (estimate: a register-pressure risk on the GPU, which already limits VA).

### 2.4 Common rounding and the order in which the shock enters

Identical code on identical inputs rounds identically, so shock-independent variables (mortality, premiums,
expenses) are already bitwise equal in base and shocked items (100%, table in Part 1) and contribute no error. The
avoidable loss is in the **report**: CS01 subtracts a PV obtained by another route. Computing
`cs01_k = Σ cf·(P_k − P_base)` from the same cash flows (exact in exact arithmetic) gives **3.0e-5 at 1 bp and
6e-6 at 25 bp** (score 0.012 at 25 bp), with no model change and no extra loop work. With the price difference itself
from the stable form (`P_base · expm1(−(n/12)·log1p(b·P^(12/n)))`) the price-difference error falls from 4.8e-4
(median, 1 bp) to a few u. For DV01 the shock enters at the market rate, early in the chain; it cannot be moved later
without changing the model, hence §2.3.

### 2.5 Double-single (float-float)

A value is hi + lo, two float32 (`ff_study.py`, algorithms of Joldes, Muller and Popescu 2017, FMA emulated
exactly). Measured accuracy: add 5.9e-15, multiply 1.0e-14 relative (46.5 to 47.3 bits). Cost per operation, in
float32 operations: add 20 (accurate) or 10 (one float32 operand), multiply 9 with FMA (6 with one float32 operand);
exp, log, pow 100 or more. An account value carried as float-float with the rate split once from float64: error
1e-14 after 495 months. **On the RTX 3070** (float64 at 1/64 of the float32 rate; estimate, not run): a float64 add
or multiply costs about 64 float32 slots, float-float 9 to 20, so float-float is about 3 to 7 times cheaper per
operation when throughput-bound; less if the kernel is memory- or latency-bound. With the stable forms no variable
here needs it; keep it for a genuine >24-bit need (for example, a balance whose net is 1e-4 of its gross).

### 2.6 Re-centring, integers, and the shock size

Re-centring is what 2.1 and 2.4 do: carry the rate (not 1 + rate), the price change (not the shocked price), the
growth `A·r` (not `A·(1+r)`). Integer or fixed-point counts and money are not needed: no discrete outcome changed in
any float32 run (test iv), and the remaining errors are in rates. Shock size, f32 bump and revalue against f64 at the
same shock, and the curvature (f64 tangent against f64 bump), totals at time 0, worst book (`out/exp_shock_sweep.json`):

| shock bp | f32 DV01 | f32 CS01 | f32 CS01 one-route | curvature DV01 | curvature CS01 |
|---|---|---|---|---|---|
| 1 | 1.8e-3 | **1.7e-2** | 4.6e-5 | 3.5e-4 | 2.8e-4 |
| 2 | 2.8e-4 | **8.6e-3** | 7.2e-5 | 7.0e-4 | 5.7e-4 |
| 5 | 5.4e-4 | 3.4e-3 | 3.9e-5 | 1.8e-3 | 1.4e-3 |
| 10 | 5.4e-5 | 1.7e-3 | 2.4e-5 | 3.5e-3 | 2.8e-3 |
| 25 | 6.0e-5 | 6.8e-4 | 5.9e-6 | **8.7e-3** | **7.1e-3** |
| 50 | 7.0e-5 | 3.4e-4 | 5.0e-6 | **5.6e-2** | **1.4e-2** |
| 100 | 3.1e-5 | 1.7e-4 | 5.3e-6 | **1.4e-1** | **2.8e-2** |

Rounding error falls as 1/shock; the bias of a finite shock grows with it (DV01 by 5.6% at 50 bp: the credited-rate
floor and the dynamic lapse respond non-linearly). With the one-route CS01, **1 to 10 bp passes in float32 with the
least bias**; 25 bp carries 0.87% of curvature relative to the derivative, which is larger than the owner's 0.5%.

### 2.7 Hoisting and tabulation

Market prices and rates depend on (close, curve, maturity), not on the policy: tabulate them once per run in
float64 and read float32 values in the loop. Measured as "every body single except the market functions":
[TABULATE]. Monthly mortality and lapse rates by age or policy year can likewise be tabulated in float64 at data
preparation (removes 2 transcendental calls per policy-month, estimate). Hoisting the rate alone into double outside
the loop is not enough for MYGA: with `credit_rate_mth` exact, `av_pp`'s `1 + r` still scores 0.826 (site scan).

[DV01SITES]

## Part 3: recommendation

| model | no double in the month loop | margin | next best |
|---|---|---|---|
| MYGA | stable rates + growth form (4 + 11 automatic rewrites) | **0.127 (×7.9)** | the two rewrites credit_rate_mth + av_pp: 0.299 (×3.3) |
| ULSG | same; minimum: fold sg_rate_mth (a literal expression) in float64 | **0.129 (×7.8)** | fold only: 0.298 (×3.4) |
| VA | none needed; rewrites optional | 0.439 → 0.291 | — |
| DV01 25 bp | one-route CS01 in the report (no model change); optional Kahan pv_acc | **0.012 (×80)** | all-single as is: 0.137 |
| DV01 1 bp (or the analytic DV01) | tangent mode, float32 | **0.070 (×14)** | bump at 1 bp + Kahan pv_acc: 0.347 (×2.9) |

**From the owner:** agree that CS01 is reported as Σ cf·(P_k − P_base) (a report change, exact in exact
arithmetic); decide whether DV01 is the derivative (tangent mode, 1 bp-equivalent) or the 25 bp difference (0.87%
apart, which exceeds the 0.5% target if the two are compared).

**Automatic in the converter (from the schedule, no model change):** `(1 + x) ** c - 1` and `1 - (1 - q) ** c`
(pattern on the node tree, `transforms.stable_rates`); constant folding of literal expressions in float64;
`A * (1 ± r)` → `A ± A*r` when r is a variable (`excess_growth`); Kahan for a carried `prev + x` accumulator
(`compensate`); tangent mode given a declared shock and its seed. **Needs the writer:** the shocked-price form (a
model formula), the one-route CS01 (the report), market tables, and any difference of two market yields (MYGA
`mva_rate`, the remaining floor at 1.3e-4).

### Writing rules for single-precision models

1. Never form `1 + small` or `1 - small` and keep it: write monthly rates as `expm1(log1p(i) / 12)`, decrements as
   `-expm1(log1p(-q) / 12)`, growth as `A + A*r`, survival as `A - A*q`.
2. Compute constants made only of literals once, in float64, when the model is converted.
3. Keep rates as rates and changes as changes: carry `P_k − P_base`, not two prices to subtract later.
4. A running sum over months in the loop (`pv_acc`) uses a compensated add.
5. Compute a sensitivity from one route: never subtract a number computed by a different summation order or
   precision from another.
6. For sensitivities to small shocks, use the derivative (tangent mode) or shocks of 5 bp or more; state the
   curvature bias of the size chosen.
7. Tabulate in float64 whatever does not depend on the policy (market curves, shocked prices, rate tables) and read
   it as float32.
8. Thresholds and branches compare quantities, not quantities formed by the subtractions of rule 1.
9. Test every new model with `find_double_set.py`'s f32 run and the site scan (`experiments.py <model>_sites`); a
   site scoring above 0.1 alone is the place to apply rules 1 to 5.

### Not verified here

No GPU: float32 arithmetic was run in NumPy on the CPU (IEEE binary32, bit-equal to the interpreter's f32 build);
`expm1f`/`log1pf` of CUDA may differ in the last bit (covered by the margins above, but run each model's test on the
device). Costs on the RTX 3070 (64× for float64, 3 to 7× saving of float-float, transcendental parity of
expm1/log1p with powf, tangent register pressure) are estimates from operation counts. FMA contraction on the device
changes rounding patterns; the DV01 bump-and-revalue totals vary by about a factor 2 between formulations, so a
platform's own run is the final word. Tangent mode was built in the interpreter, not in the converter.

## Files

`xinterp.py` (body-level precision, replay, new nodes, tangent mode), `runlib.py`, `transforms.py`, `experiments.py`
(all groups; `out/exp_*.json`), `part1_trace.py` + `show_part1.py` (`out/part1_*.json`), `show_sites.py`,
`show_dv01.py`, `cs01_mechanism.py`, `ff_study.py`, `dv01_ops.py`, `make_fragments.py` → `fragments/<model>/<body>.json`
(original and rewritten schedule bodies) and `fragments/dv01_25bp/pv_acc_and_report.py`; `rewrites/*.json` (every
rewrite site); `checks/` (snapshot of the four tests); `make_dv01_inputs.py` → `dv01-inputs/`; `logs/`.
