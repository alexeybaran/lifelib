# Single precision without double variables

Measured with a copy of the reference interpreter (`xinterp.py`), both books of every model. **Measured** = produced by a script here; **estimate** = a GPU cost or an argument.
Tests: the unchanged four (`checks/`, a snapshot) for MYGA, ULSG, VA; for DV01 the owner's new target, **total DV01
and total CS01 at the first close, each within 0.5% of float64** (`runlib.dv01_scored`). A **score** is the largest
worst/limit over all tests and both books: below 1 passes, below 0.5 keeps a factor 2 of margin.

## Summary

Float32 holds about 7 digits: each operation may be off by up to 6e-8 of its result (u). That suffices almost
everywhere. Double was needed only where **four mechanisms magnify** that error:

1. **A number near 1, then the 1 removed.** `(1 + 3%) ** (1/12) - 1` computes 1.00247 and keeps 0.00247; the
   rounding of the large number lands on the small one, 400 times larger (measured 2.1e-5 instead of 6e-8). The
   same in `1 - (1 - q) ** (1/12)` and, quietly, in `av * (1 + r)`, where rounding `1 + r` loses part of r.
2. **Compounding.** The same rate error every month for 495 to 731 months (MYGA account: 1.5e-5 at maturity).
3. **A small net of large amounts** (ULSG's shadow account).
4. **Bump and revalue** (DV01, CS01): a small difference of two present values rounded separately; error × PV/DV01
   (about 1,200 at 1 bp, 48 at 25 bp).

The fixes are cheap and mostly mechanical. **Measured: every model passes all-single, no double in the month loop.**

| model | all-single now | with the fix | the fix |
|---|---|---|---|
| MYGA | 0.818 | **0.127** | rates via `expm1`/`log1p`; growth as `av + av*r` (converter can do both) |
| ULSG | **4.82 fails** | **0.129** | the same; decisive: fold `1.055 ** (1/12) - 1` in float64 |
| VA | 0.439 | 0.291 | the same (not needed to pass) |
| DV01 25 bp | 0.137 | **0.012** | CS01 computed by one route in the report (no model change) |
| DV01 1 bp | **3.42 fails** | **0.070** | tangent (derivative) mode in float32; or 0.347 with a Kahan accumulator |

The published double sets scored 0.299 (MYGA), 0.298 (ULSG); DV01's has meanwhile been emptied by the coordinator at
0.137, matching the all-single figure measured here.

## Part 1: why, by measurement

**Method** (`part1_trace.py`). For every floating variable: a float64 run, an all-float32 run, and a *replay* in
which each formula computes in float32 from the float64 values of its inputs. Replay − float64 is the error
**injected** there; float32 − float64 the **total**; the rest is **inherited**. Separately, a **site scan**
(`experiments.py *_sites`): float64 everywhere except one variable's own formula in float32, scored on the tests.

**MYGA** (injected: median relative error per policy-month):

| variable | injected | total | site score | class |
|---|---|---|---|---|
| `credit_rate_mth` = (1+i)^(1/12) − 1 | 7.9e-6 (130 u) | 7.9e-6 | **0.889** | (a) cancellation, ×400 at 3% |
| `av_pp` = (…) × (1 + credit_rate_mth) | 3e-8 / month | 1.5e-5 at maturity | **0.826** | (b) compounding of the rounded 1 + r |
| `mort_rate_mth` = 1 − (1−q)^(1/12) | 2.5e-6 (max 2.2e-5) | same | 0.226 | (a), ×1/q |
| `lapse_rate_mth` | 1.1e-5 (max 3.5e-5) | same | 0.187 | (a) |
| `mva_rate` = (locked − current yield) × term | 7.6e-6 (max 1.3e-4) | same | 0.127 | (a) difference of two yields: the floor left |
| `pols_if_at_BEF_NB` = pols × (1−q)(1−l)… | 3e-8 / month | 1e-6 | 0.116 | (b) mild |
| all others | 1 to 3 u | ≤ 2.6e-5, inherited | ≤ 0.02 | — |

Chain: the rate is wrong by 7.9e-6 of itself (2e-8 of the account per month), and rounding `1 + r` adds up to 6e-8
per month, identical each month. Over 495 months: 1.5e-5 of the account (synthetic check, `ff_study.py`: 2.45e-5).
The maturity claim is that account: test (ii) reads 8.2e-6 of 1e-5. **Fixing the rate alone is worse (0.943)**: the
two errors partly cancelled; both must go (0.127).

**ULSG.** One site decides: `sg_rate_mth = 1.055 ** (1/12) − 1` alone in float32 scores **4.69**; the next, 0.253.
Its relative error is 8.8e-6 (×150 cancellation), 3.9e-8 of the shadow account per month, compounded over 731
months, in an account that is premiums net of charges: 4.8e-3 of the policy's largest value at the end (the factor
of about 150 beyond 731 × 3.9e-8 is the netting, inferred from the measured ends).

**VA** passes (0.439); largest injections again in `lapse_rate_mth` and `mort_rate_mth`.

**DV01, bump and revalue** (close −1, 25 bp, `out/part1_dv01_25bp.json`). Error of a difference = unshared error of
each level × (level / difference):

| variable | level error | level / (base − shocked) | bitwise equal base vs shocked | error of the difference |
|---|---|---|---|---|
| `credit_rate_mth` | 1.0e-5 | 6 | 88% | 1.1e-4 |
| `av_pp` | 3.3e-6 | 82 | 65% | 1.3e-4 |
| `pols_if_at_BEF_NB` | 1.1e-6 | 45,000 | 30% | 2.0% |
| `net_cf` | 2.9e-6 | 10,000 | 20% | 0.6% |
| `pv_acc` | 1.8e-5 | 1,600 | 13% | 7.4e-4 |
| mortality, premiums, expenses | — | shock-independent | 100% | 0 |

Why a **whole chain**: the shock moves the market rate, hence the renewal credited rate and the dynamic lapse, the
account, the in-force, every claim, the net cash flow. From the first difference on, base and shocked items round
independently; a variable the shock does not reach is rounded identically in both and costs nothing. The in-force
moves by 1/45,000 of itself, so its ordinary 1e-6 rounding is 2% of its change. Doubling one link does not help while
its neighbours stay single: hence 21 names at 1 bp.
The 1 bp site scan (`out/exp_dv01_sites_1bp.json`, 77 sites) shows no single culprit for total DV01: `av_pp`
2.3e-3, `credit_rate_mth` 2.0e-3, `pols_if_at_BEF_NB` 1.5e-3, `pv_acc` 2.7e-4, the rest ≤ 1.3e-4. For CS01 one
site decides: `pv_acc` alone gives 1.4% (score 2.87). After the rewrites of §2.1 the all-single 1 bp DV01 error stays
at 1.7e-3 to 2.8e-3: the floor is the many independent roundings along the chain, removed only by §2.3.

**Under the new target** only the time-0 totals count: total DV01 is 8.4e-4 of PV at 1 bp and 2.1% at 25 bp, so the
unshared PV error (about 1e-6 of the book PV) is magnified about 1,200 and 48 times. Measured float32 total DV01
error: 1.3e-3 to 1.8e-3 at 1 bp, 3.7e-5 to 6.0e-5 at 25 bp; both pass. A key rate is 12 to 25 times smaller still,
hence the 7 to 12% key-rate errors of the old tests.

**CS01 fails at 1 bp for another reason** (`cs01_mechanism.py`): the report computes `cs01_k = base + Σ cf·P_k`, with
`base` from the float32 accumulator in the loop and the shocked sum in float64 in the report. The routes differ by
1.47e-6 of the PV in float32 (4e-16 in float64), and `base` enters **each of the 12 keys**: 12 × 1.47e-6 / (CS01/PV =
1.03e-3) = **1.7%** (measured 1.71%). At 25 bp, the same error is 0.07% of a 25 times larger CS01.

## Part 2: ways around it, measured

### 2.1 Stable formula forms (`transforms.py`, patterns on the schedule's node tree)

| original | stable form | sites |
|---|---|---|
| `(1 + i) ** (1/12) - 1` | `expm1(log1p(i) / 12)` | credit_rate_mth, inv_return_mth, mgsv_rate_mth |
| the same, i a literal | folded once in float64 | ULSG sg_rate_mth, guar/loan rates |
| `1 - (1 - q) ** (1/12)` | `-expm1(log1p(-q) / 12)` | mort_rate_mth, lapse_rate_mth |
| `A * (1 + r)` / `A * (1 - q)` | `A + A*r` / `A - A*q` | av_pp, mgsv_pp, loans, VA fund growth / in-force chain |
| `(P ** (-12/n) + b) ** (-n/12)` | `P * exp(-(n/12) * log1p(b * P ** (12/n)))` | DV01 mkt_price (by hand) |

Monthly rate error (measured): 2.1e-5 → 9.3e-8 at 3%; 8.8e-6 → 7.3e-8 at 5.5%. Account after 495 months: 2.45e-5 →
2.3e-7. **Float64 results unchanged**: the rewritten models pass their own checkers (`out/f64_rewrites_checker.txt`,
largest difference 1.4e-6 absolute); DV01 totals move ≤ 4e-12.

| float32 | as written | rates only | growth only | both | smallest change |
|---|---|---|---|---|---|
| MYGA | 0.818 | 0.943 | 0.808 | **0.127** | credit_rate_mth + av_pp: 0.299 |
| ULSG | 4.82 | 0.129 | 4.82 | **0.129** | sg_rate_mth folded: 0.298 |
| VA | 0.439 | 0.593 | 0.291 | **0.291** | unit_growth_any: 0.299 |

Cost (measured node evaluations per policy-month): MYGA 141.5 → 165 (the interpreter evaluates `A` twice in
`A + A*r`; compiled code shares it); `pow` 6.1 → 3.1 plus 3 `expm1` + 3 `log1p`. A GPU `powf` is itself a log and an
exp, so roughly cost-neutral (estimate). The published mixed set cost 7.0 double operations per policy-month incl.
one double `pow` (each about 64 float32 slots on the RTX 3070, estimate); the rewrite costs none. Risk: low (exact
identities).

### 2.2 Compensated accumulation

DV01, Kahan on `pv_acc` (+3 float32 operations per item-month; Neumaier +6, same result), shipped / twins1050:

| | total DV01 | total CS01 | score |
|---|---|---|---|
| 1 bp plain → Kahan | 1.3e-3 / 1.8e-3 → 1.6e-3 / 1.7e-3 | 1.7e-2 / 3.2e-3 → 5.6e-4 / 5.8e-4 | 3.42 → **0.347** |
| 25 bp plain → Kahan | 3.7e-5 / 6.0e-5 → 6.1e-5 / 6.5e-5 | 6.8e-4 / 1.2e-4 → 2.7e-5 / 2.9e-5 | 0.137 → **0.013** |

Kahan removes the accumulator error (CS01 30× better), not DV01's chain error. Synthetic 495-term PV (`ff_study.py`,
error / Σ|terms|): sequential 7.4e-7, pairwise 1.6e-7, Kahan 1.5e-8, Neumaier 1.3e-8. Pairwise needs the terms
stored or a log2(n) stack: a poor fit for a month loop. MYGA `interest_credited_pp` with Kahan: no change (not the
binding chain). Book totals are float64 already.

### 2.3 Tangent (forward) mode for DV01

Each floating value carries 12 tangents d/ds_k (key-rate shocks at zero); one item per close replaces 13. The only
model-specific line is the seed in `mkt_price`, dP/ds_k = −(n/12)·P^(1+12/n)·w_k(n); the interpreter applies the
chain rule (`xinterp.Dual`). DV01_k = h·Σ dPV/ds_k, CS01_k = h·Σ cf·dP_k/ds_k.

| tangent float32 against | total DV01 | total CS01 |
|---|---|---|
| tangent float64 (precision only) | 1.0e-6 / 1.5e-6 | 1.6e-6 / 1.8e-6 |
| bump and revalue float64, 1 bp | 3.3e-4 / 3.5e-4 | 2.8e-4 / 2.8e-4 |
| bump and revalue float64, 25 bp | 0.83% / 0.87% | 0.70% / 0.71% |

Precision is no longer the issue (key rates to 1e-5 too); what remains is curvature (§2.6). Cost (measured counts per projection-month): bump and revalue 1,562 operations, 93.5 transcendental; tangent
98 value + 832 tangent-element operations, 6.2 transcendental: 0.6× the operations, 1/15 of the `pow`s. Risks: kinks
(floors, `max`, lapse branches) take the branch at the base; 12 extra registers per live shock-dependent value
(estimate: GPU register pressure).

### 2.4 Common rounding; where the shock enters

Identical code on identical inputs rounds identically: shock-independent variables are 100% bitwise equal and cost
nothing. The avoidable loss is in the report: CS01 subtracts a PV from another route. **One route**,
`cs01_k = Σ cf·(P_k − P_base)` (identical in exact arithmetic): **3.0e-5 at 1 bp, 6e-6 at 25 bp** (score 0.012), no
model change, no loop work. With `P_k − P_base = P_base·expm1(−(n/12)·log1p(b·P^(12/n)))` the price-difference
error (4.8e-4 median at 1 bp, from `(a + b)` rounding) drops to a few u. For DV01 the shock enters early (market
rate); moving it later would change the model, hence §2.3.

### 2.5 Double-single (float-float)

hi + lo, two float32 (`ff_study.py`; Joldes–Muller–Popescu 2017). Measured: add 5.9e-15, multiply 1.0e-14 (46.5 to
47.3 bits); an account in float-float: 1e-14 after 495 months. Cost in float32
operations: add 20 (10 with a float32 operand), multiply 9 with FMA (6), exp/log/pow 100+. On the RTX 3070 a float64
operation costs about 64 float32 slots, so float-float is about 3 to 7× cheaper per add or multiply when
throughput-bound (estimate). After 2.1 no variable here needs it; keep it for a genuine >24-bit need.

### 2.6 Re-centring and the shock size

Re-centring is what 2.1 and 2.4 do. Integer or fixed-point money is unnecessary: no discrete outcome changed in any
float32 run. Shock size, float32 bump against float64 at the same shock, and the
curvature (float64 derivative against float64 bump), time-0 totals, worse book:

| bp | f32 DV01 | f32 CS01 | f32 CS01 one-route | curvature DV01 | curvature CS01 |
|---|---|---|---|---|---|
| 1 | 1.8e-3 | **1.7e-2** | 4.6e-5 | 3.5e-4 | 2.8e-4 |
| 2 | 2.8e-4 | **8.6e-3** | 7.2e-5 | 7.0e-4 | 5.7e-4 |
| 5 | 5.4e-4 | 3.4e-3 | 3.9e-5 | 1.8e-3 | 1.4e-3 |
| 10 | 5.4e-5 | 1.7e-3 | 2.4e-5 | 3.5e-3 | 2.8e-3 |
| 25 | 6.0e-5 | 6.8e-4 | 5.9e-6 | **8.7e-3** | **7.1e-3** |
| 50 | 7.0e-5 | 3.4e-4 | 5.0e-6 | **5.6e-2** | **1.4e-2** |
| 100 | 3.1e-5 | 1.7e-4 | 5.3e-6 | **1.4e-1** | **2.8e-2** |

Rounding error falls about as 1/shock; bias grows with it (DV01 5.6% at 50 bp: the credited-rate floor and dynamic
lapse are non-linear). With one-route CS01, 1 to 10 bp passes in float32 with the least bias; 25 bp is 0.87% from
the derivative.

### 2.7 Hoisting and tabulation

Market prices and rates depend on (close, curve, maturity), not the policy. Tabulating them in float64 and reading
float32 (measured as "every formula float32 except the market's"): total DV01 and plain CS01 unchanged (1 bp score
3.44, 25 bp 0.138), so the market arithmetic is not where the error is; but with one-route CS01 the CS01 error falls
to 1.6e-6 (exact price differences). Hoisting `credit_rate_mth` into double outside the loop is not enough for MYGA: `av_pp`'s `1 + r` alone still
scores 0.826. Tabulating monthly decrement rates in float64 at data preparation removes the transcendental calls
(estimate) and their cancellation.

## Part 3: recommendation

| model | no double in the month loop | measured score (margin) | next best |
|---|---|---|---|
| MYGA | stable rates + growth form (15 automatic rewrites) | **0.127 (×7.9)** | 2 rewrites: 0.299 (×3.3) |
| ULSG | the same; minimum: fold sg_rate_mth in float64 | **0.129 (×7.8)** | fold only: 0.298 (×3.4) |
| VA | nothing needed | 0.439 (×2.3); 0.291 with rewrites | — |
| DV01 25 bp | one-route CS01 in the report | **0.012 (×80)** | as is: 0.137 (×7.3) |
| DV01 1 bp / derivative | tangent mode in float32 | **0.070 (×14)** | 1 bp bump + Kahan `pv_acc`: 0.347 (×2.9) |

**Owner decisions:** accept CS01 reported as Σ cf·(P_k − P_base) (exact in exact arithmetic); decide whether DV01 is
the derivative (tangent mode, within 0.035% of 1 bp) or the 25 bp difference: they differ by 0.87%, more than the
0.5% target.

**Automatic in the converter:** `(1 + x) ** c - 1` and `1 - (1 - q) ** c` (tree patterns); folding literal
expressions in float64; `A * (1 ± r)` → `A ± A*r` for a variable r; Kahan for a carried `prev + x`; tangent mode given a
declared shock and its seed. **Needs the writer:** the shocked-price form, the one-route CS01 (report), market tables,
and differences of two market yields (MYGA `mva_rate`, now the binding 1.3e-4).

### Writing rules for single-precision models

1. Never form `1 ± small` and keep it: monthly rates `expm1(log1p(i)/12)`, decrements `-expm1(log1p(-q)/12)`,
   growth `A + A*r`, survival `A - A*q`.
2. Compute expressions of literals once, in float64, at conversion.
3. Carry changes, not two levels to subtract: rates rather than factors, `P_k − P_base` rather than two prices.
4. A running sum in the loop (`pv_acc`) uses a compensated (Kahan) add.
5. Compute a sensitivity by one route; never subtract numbers produced by different summation orders or precisions.
6. For small shocks use the derivative (tangent mode), or shocks of 5 to 10 bp with one-route CS01; state the
   curvature bias of the size chosen.
7. Tabulate policy-independent quantities (curves, shocked prices, decrement tables) in float64; read float32.
8. Do not branch on a quantity formed by the subtractions of rule 1.
9. For a new model: run all-float32 and the site scan (`experiments.py <model>_sites`); a site scoring above 0.1 alone
   is where rules 1 to 5 apply.

### Not verified here

No GPU. Float32 ran in NumPy on the CPU (IEEE binary32, bit-equal to the interpreter's f32 build; FMA emulated
exactly in float-float); a device's `expm1f`, `log1pf`, `powf` and FMA contraction may differ in the last bit, and DV01
bump totals move by about 2× between formulations, so each platform must rerun the tests. Device costs (64× for float64, 3 to 7× for float-float,
transcendental parity, tangent register pressure) are estimates from operation counts. Tangent mode exists only in
this interpreter, not in the converter.

## Files

Scripts: `xinterp.py` (extends the copied `interp.py` and `precision.py`), `runlib.py`, `transforms.py`, `experiments.py` (all groups), `part1_trace.py`,
`cs01_mechanism.py`, `ff_study.py`, `dv01_ops.py`, `show_*.py`. Raw outputs: `out/`, `logs/`. Changed formulas: `fragments/`
(original and rewritten schedule bodies), `rewrites/` (every site). `exp_dv01_sites.json` (25 bp site scan) is partial: stopped,
not needed. `work/<model>/<run>/check.json`: each run's four-test output (the binary results were deleted to save 470 MB;
`experiments.py <group>` regenerates them).
