# X4 The gap test: seven problems in PuLP syntax through the protocol (axis D)

| | |
|---|---|
| Plan reference | hypothesis H6, experiment X4, axis D (D1–D4); run through the protocol of X16 (H17); PLAN-M2 v9 §3 row 6 |
| Worker, dates | C, 2026-12-08/09 |
| Branches and commits | lifelib `claude/lifelib-asset-alm-library-s3l80l`: problems and CVXPY statements 819ff93, quadratic word 8013c49, protocol fixes 576720a / 77e7fc1; record this commit |
| State | done: pass on expressiveness and correctness; **build-time threshold missed marginally on one problem (P2, 10.25 ms against 10 ms)**; integer and mixed-integer quadratic problems solved but slow |

## Question

Can the seven problems of PLAN-M2 §6 D be stated in PuLP syntax (the owner's choice, "unless it
has performance implications") over the existing layer, extended to quadratic and integer
problems, without workarounds, solved through the back-end protocol? For each: the code a user
writes, build time, solve time, and whether the result equals an independent formulation.

## Pass condition (fixed before running)

H6 (PLAN-M2 §8, thresholds from `p0/X1-SPEC.md` §7): all seven stated without workarounds;
**linear build ≤ 10 ms per decision** at about 5,000 held and 1,000 candidates, **quadratic
and integer builds ≤ 20 ms**, **build always below solve time**; otherwise D3 or D4 must be
tried. Correctness (dispatch): each result equals an independent formulation. Timing (plan v9):
≥ 5 processes per configuration in turn; minimum, median, CPU; differences inside the
reference's spread are ties.

## Setup

- Problems: `m2opt/problems.py` (PuLP syntax: `almopt.pulp` of X-OPT5, unchanged, plus
  `lpSumSquares` from `m2opt.pulp`), on `m2opt/data.py`'s synthetic W1-size book (5,000 held
  lots, 1,000 candidates, 3 currencies, 400 issuers, 6 ratings, 4 classes, 8 sectors, 10 key
  rates, 40 years of expected cash flows). **Synthetic, not calibrated.** Measures use expected
  cash flows and today's (or rolled-down expected) prices, never realised values.
  - P1 cash-flow matching (LP): cheapest trades so that cumulative expected asset cash flows
    cover the liabilities' in each of 20 years.
  - P2 key-rate matching with limits (LP): carry net of costs; self-financing per currency
    with FX conversion; cash floor; 10 key-rate DV01s in a soft band; total DV01 within 2 %;
    limits by class, rating, currency, issuer (400), sector; turnover.
  - P3 maximum yield under rating and concentration limits (LP), with a high-grade floor.
  - P4 minimum turnover to restore limits the book breaches (LP).
  - P5 tracking a strategic allocation with a quadratic penalty (QP): class and currency
    weights and relative key-rate DV01s against targets.
  - P6 lot sizes and cardinality (MILP): purchases in whole lots, at most 25 names, a minimum
    ticket; 2,000 integer columns.
  - P7 two periods (LP): trades now and next year at expected prices, next year's expected
    liability outflow met from expected receipts and sales; 13,000 columns, 6,423 rows.
  - P5i: P5 with P6's lots (MIQP), the class HiGHS cannot take.
- Independent formulation: the same problems in CVXPY from the raw arrays
  (`cvx_problems.py`; no Table, no lpDot, no protocol), solved by CVXPY's own call (HiGHS for
  LP, Clarabel for QP, SCIP for MILP and MIQP). This is also the plan's D2/D3 statement.
- Lines: non-blank, non-comment lines between `# --- user code` markers; tokens by Python's
  tokenizer. Shared code counted once per problem family: PuLP `tables` 20 lines (the data as
  Tables, written once per portfolio) and `limits` 6 + limit tables; CVXPY `common` 7 and
  `limits` 11.
- Scripts: `bench_x04.py` (one process: lines, build, solve on two back ends, CVXPY, H6
  check), `../x16/timing_mp.py` (5-process protocol), `bench_x04.py threads`.

## Results

### Statement, correctness (`results/x04_<p>.json`, `log.txt`)

| | Class | Rows × cols (nnz) | PuLP lines / tokens | CVXPY lines / tokens | Status (back end) | Objective vs CVXPY's |
|---|---|---|---|---|---|---|
| P1 | LP | 21 × 6,000 (126,000) | 11 / 187 | 9 / 199 | optimal (HiGHS, SCIP) | 6e-15 |
| P2 | LP | 438 × 6,029 (98,433) | 25 / 467 | 22 / 517 | optimal (HiGHS, SCIP) | 1e-16 |
| P3 | LP | 424 × 6,000 (45,293) | 14 / 254 | 9 / 231 | optimal (HiGHS, SCIP) | 2e-16 |
| P4 | LP | 422 × 6,000 (36,000) | 9 / 155 | 7 / 161 | optimal (HiGHS, SCIP) | 1e-16 |
| P5 | QP | 419 × 6,034 (74,429; 34 squares) | 22 / 438 | 17 / 426 | optimal (Clarabel); HiGHS: inaccurate duals (X16) | **2.8e-5 — CVXPY's solve is the inaccurate one** (below) |
| P6 | MILP | 2,425 × 7,000 (53,000) | 17 / 269 | 13 / 270 | optimal (SCIP, HiGHS; gap 1e-4) | 1e-15 (CVXPY: `optimal_inaccurate`, same objective) |
| P7 | LP | 6,423 × 13,000 (60,880) | 26 / 451 | 19 / 446 | optimal (HiGHS, SCIP) | 0 |
| P5i | MIQP | 1,007 × 7,008 (8 squares) | 17 / 309 | 12 / 274 | SCIP: **time limit 120 s**, gap 3.5e-4 | our incumbent 4.7e-6 *better* than CVXPY+SCIP's "optimal" (49.8 s) |

P5: CVXPY + Clarabel reports `optimal` at −0.1542983; the layer's plan, set into CVXPY's own
statement, is feasible (all violations 0) and scores −0.1542698593 there — equal to the layer's
value to 2e-14 and better by 2.8e-5 (relative 1.8e-4). The two statements agree; CVXPY's
solve stopped short (checked by hand, command in Reproduce).

All seven are stated **without workarounds**: no per-element loops over instruments, no
auxiliary variables written by hand, no solver-specific code. Friction met while writing them:

1. A matrix column (key-rate DV01s, cash flows by year) times a per-row number (FX) needs
   NumPy's `[:, None]`; done once in the tables (base-currency matrix columns).
2. A keyed table cannot be sub-selected (first 20 years): a second table (`horizon`).
3. Held lots and candidates are two tables, so every post-trade measure is written as two
   `lpDot`s (`lpDot(held.x, held.q - sell) + lpDot(cand.x, buy)`): the main source of length
   in both syntaxes. A "position" helper over the two tables would shorten P2 by about a
   third [inferred; not built].
4. `lpSumSquares` is the one new word. `linear − lpSumSquares(...)` needs the linear classes to
   hand over to the quadratic one; done here by wrapping four operators of X-OPT5's classes
   (in the core: one `isinstance` test per operator).

Code a user writes, P5 (quadratic) and P6 (integer); the others are in `m2opt/problems.py`:

```python
# P5: tracking a strategic allocation with a quadratic penalty
saa = Table('saa', columns=dict(cls=np.arange(4), target=np.array([.40, .35, .15, .10])), key='cls', names=N)
ccy_t = Table('ccyt', columns=dict(ccy=np.arange(3), target=np.array([.65, .27, .08])), key='ccy', names=N)
prob = LpProblem('tracking', LpMaximize)
buy = prob.add_variable_dicts('buy', cand, lowBound=0)
sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)
def weight(attr):
    return (lpDot(held.price * held.fx, held.q - sell, by=held[attr])
            + lpDot(cand.price * cand.fx, buy, by=cand[attr])) / total
prob += (lpDot((cand.price + cand.cost) * cand.fx, buy)
         <= lpDot((held.price - held.cost) * held.fx, sell)), 'self-financing'
prob += (lpDot(held.price * held.fx, held.q - sell, by=held.issuer)
         + lpDot(cand.price * cand.fx, buy, by=cand.issuer) <= iss.hi), 'issuer'
prob += (lpDot(cand.price * cand.fx, buy) + lpDot(held.price * held.fx, sell)
         <= turnover * total), 'turnover'
kr_rel = (lpDot(held.kr, held.q - sell) + lpDot(cand.kr, buy)) / keys.target - 1.0
carry = (lpDot(held.carry * held.fx, held.q - sell) + lpDot(cand.carry * cand.fx, buy)) / total
prob += (carry - lam * lpSumSquares(weight('cls') - saa.target)
         - lam * lpSumSquares(weight('ccy') - ccy_t.target)
         - lam * lpSumSquares(kr_rel, weights=0.1)), 'carry less tracking'
prob.solve()                      # 'auto': Clarabel for a QP; prob.solve(backend='highs') etc.

# P6: lot sizes and cardinality
prob = LpProblem('lots and names', LpMaximize)
lots = prob.add_variable_dicts('lots', cand, lowBound=0, upBound=max_lots, cat='Integer')
pick = prob.add_variable_dicts('pick', cand, cat='Binary')
sell = prob.add_variable_dicts('sell', held, lowBound=0, upBound=held.q)
buy = lot * lots
prob += lots <= max_lots * pick, 'only picked'
prob += lots >= min_lots * pick, 'minimum ticket'
prob += lpSum(pick) <= K, 'names'
...                               # cash floor, duration band, limits, objective as in P2
```

The CVXPY statement of P5 (`cvx_problems.py`) is the same length; it needs a group-indicator
matrix helper (`G`) where the layer has `by=`, and names nothing: its duals and infeasibility
reports are by position.

### Build and solve time, five processes (`results/x04_timing_5proc.json`, `log_timing.txt`)

Build = the problem function (statement over the tables) + compile to the standard form.

| | Build min / median (spread of process minima) | Limit | Fastest solve min / median (back end) | Build < solve |
|---|---|---|---|---|
| P1 | 6.65 / 9.76 ms (6.65–7.82) | 10 | 17.9 / 25.3 ms (HiGHS) | yes |
| **P2** | **10.25 / 13.37 ms (10.25–13.76)** | **10** | 38.0 / 40.3 ms (HiGHS) | yes |
| P3 | 6.31 / 8.58 (6.31–9.07) | 10 | 24.7 / 25.6 (HiGHS) | yes |
| P4 | 5.25 / 7.15 (5.25–6.03) | 10 | 6.01 / 6.30 (HiGHS) | **min yes, median no** |
| P5 | 7.33 / 11.13 (7.33–10.44) | 20 | 477 / 607 (Clarabel) | yes |
| P6 | 6.41 / 10.30 (6.41–9.32) | 20 | 3,016 / 3,087 (SCIP); HiGHS 30,450 / 32,485 | yes |
| P7 | 7.95 / 11.87 (7.95–12.07) | 10 | 204 / 251 (HiGHS; CPU 563 ms: more than one thread used despite `threads=1`) | yes |
| P5i | 4.26 / 6.88 (4.26–5.51) | 20 | > 120 s (SCIP, time limit) | yes |

One-process figures of the same builds (`x04_<p>.json`, taken while the machine was slower)
are 8–14 ms; earlier one-process P2 builds in X16 9.6 ms. Where the build goes (P2, one
process): statement 7.5 ms of Python in the layer, compile to the standard form 4.8 ms.

CVXPY (one process): problem construction 3–10 ms, then canonicalisation inside `solve` 56–126
ms on the LPs and 487 ms on P6, before any solver work — 10–40x the layer's build.

Threads (`results/x04_threads.json`): 24 decisions of P2 (build + solve through the protocol),
4 threads against one: 2.64x; the build is 23 % of the serial time and holds the interpreter
lock (each thread's builds took 0.32–0.38 s for 6 decisions against 0.48 s for 24 serially).

## Result against the pass condition

- **Expressiveness: pass.** All seven (and P5i) stated in PuLP syntax plus one word,
  without workarounds. Against CVXPY the PuLP statements have 0–56 % more lines (P3: 14 against
  9; PuLP's named rows and `prob +=` lines) and −10 % to +13 % tokens.
- **Correctness: pass.** Objectives equal to the independent CVXPY statement to ≤ 7e-15 on
  six problems; on P5 the difference is CVXPY's solver stopping short, shown by evaluating the
  layer's plan in CVXPY's statement (equal to 2e-14, feasible).
- **Linear build ≤ 10 ms: fail by 0.25 ms on P2** (minimum over five processes 10.25 ms;
  median 13.4 ms); pass on P1, P3, P4, P7 at the minimum, though their medians are 7–12 ms.
- **Quadratic and integer builds ≤ 20 ms: pass** (≤ 7.3 ms minimum, ≤ 11.1 ms median).
- **Build below solve: pass at the minimum on all; fail at the median on P4** (7.15 against
  6.30 ms; P4 is the smallest problem, 36,000 nnz, solved in 6 ms).
- **Then D3 / D4 must be tried**: done. D3 (CVXPY as the statement): construction plus
  canonicalisation 60–130 ms per LP decision, slower than the layer by 10–40x, and its solve of
  P5 less accurate. D4 (the layer with a second solver behind it) is what the protocol does:
  Clarabel for QP, SCIP for MILP and MIQP. Neither alternative is faster to build.

## What this means

- **Axis D: choose D1 — the PuLP-syntax layer, extended by `lpSumSquares`, over the protocol
  with several back ends (which is D4 in the plan's terms).** It states every problem class the
  plan asks for, gives names to every row (duals, binding rows, infeasibility), and builds
  10–40x faster than CVXPY. The 10 ms threshold is missed by 2.5 % on one problem at the
  minimum and by 30 % at the median; the missing time is Python in the statement (7.5 of 12 ms
  on P2), which the owner's rule ("unless it has performance implications") should weigh
  against a solve of 38 ms: build + solve ≈ 50 ms per decision, ≈ 2.4 s per 49-decision run,
  1.2 s with warm starts (X16 B). The CVXPY alternative is 0.1–0.2 s per decision.
- Candidates to cut the build [inferred, not measured]: a position helper over held and
  candidate tables (one `lpDot` instead of two per measure), and building the tables once per
  path (the per-path instrument table of `p1/x17`) rather than per decision.
- **Integer problems are stated plainly but solved slowly** at W1 size: P6 3 s on SCIP and
  30 s on HiGHS per decision; the mixed-integer quadratic P5i does not finish in 120 s through
  the protocol's SCIP route (CVXPY's own SCIP formulation of it finished in 50 s with a slightly
  worse "optimal"). A strategy with integers at every decision of an inner loop is not
  practical with free solvers; the protocol's time limit returns the incumbent and its gap.

## Not done, limits

- Synthetic data; the 49 real decisions of the captured optimiser run are for a later worker:
  `m2opt/decision.py` takes a compiled core LP (`solve_lp`) or plain arrays (`decide`), with a
  runnable example (`python -m m2opt.decision`).
- One instance per problem; one MILP and one MIQP.
- The friction "a position helper" is a proposal, not built or measured.
- The CVXPY statements use CVXPY's default solver settings (no tuning either way); the
  CVXPY+SCIP solve of P6 is `optimal_inaccurate`.
- Free-threaded Python not tried.
- P7's HiGHS solve used more CPU than wall time with `threads=1`; not investigated.

## Failed or abandoned attempts

- First P5 statement capped every issuer at 2 %, sovereigns included: infeasible. Clarabel's
  certificate named it (issuer[0..5] and turnover); corrected to the limit table's caps.
- First P7 was unbounded: instruments maturing within the year could be bought next year at an
  expected price of about zero; bounded to zero for those.
- First P1 used a sub-selection of a keyed table that does not exist (`years.sel`); replaced by
  a second table (friction 2).
- P5's first HiGHS run returned "Solve error" (objective scaling, X16).

## Reproduce

```
cd devnotes/alm/experiments/m2/p1/x04
python bench_x04.py p1 p2 p3 p4 p5 p6 p7 p5i     # ~8 min; results/x04_<p>.json
python bench_x04.py threads
python ../x16/timing_mp.py run results/x04_timing_5proc.json 5 x4build:p1 ... x4solve:p6@highs
# P5 cross-check: solve problems.p5_tracking with backend='clarabel', set buy/sell into
# cvx_problems.p5_tracking's variables, read cprob.objective.value and each constraint's violation()
```
Environment: `pip install -r devnotes/alm/m2opt/requirements.txt` (CPython 3.13).
