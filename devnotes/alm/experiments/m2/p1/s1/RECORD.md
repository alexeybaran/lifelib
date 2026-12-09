# S1 Assembly styles E1, E2, E3 on stubs; one policy as a function and as Cells

| | |
|---|---|
| Plan reference | PLAN-M2 rows 12 and 16; v7 axis E, hypotheses H8 (X12) and H13 (X15) |
| Worker, dates | S1, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-s1` from `claude/lifelib-asset-alm-library-s3l80l` (74871f21); modelx 0.33.0 as installed in `/root/.venv-alm`; modelx-cython not used |
| State | done: pass (H8 read as below, with E2 chosen); H13: plain functions |

## Question
How does a user assemble R1 and its variants in each assembly style (E1 Spaces composed by
inheritance, E2 builder functions, E3 a configuration file read by one builder), on one shared
stub core so that only the assembly layer differs? And is a between-decision policy better as a
plain function passed to the run or as modelx Cells (cost, inspectability)?

## Pass condition (fixed before running)
From the plan, not written to a file before running (stated here as used):
- H8: the style with the fewest lines, tokens and wrong turns for R1, and the least change for
  each variant, is preferred; all three must give identical numbers.
- H13 (v7 section 8): plain functions unless Cells cost under 5 % more per run **and** a
  policy's intermediate values cannot otherwise be inspected.

## Setup
- `stubcore.py` (shared, numpy only): instrument `Table` of 50 rows (42 bonds GOV/A/BBB, 8
  swaps; `data/book.csv`), flat-rate price and receipt kernels, `step(carry, month_inputs,
  policies, strategy) -> (carry, emitted)` in X1-SPEC's order (accrue, receipts, liability
  payment, value, plan, apply, emit), 49 decisions (months 0, 12, ..., 576), shape checks on
  every policy result, `prorata_funding`, `FixedProportions` (the f4 arithmetic reduced),
  `Optimised` (shares from a user problem in PuLP syntax), reducers `aggregated(by)` and
  `detail(year)`, a PuLP-syntax stub (`LpProblem`, `LpVariable.dicts`, `lpSum`) and a fake
  solver (budget row plus bounds, filled in objective order). One path of 600 months runs in
  about 20 ms. Liabilities: `data/liab.npy` (600 floats). Rates: `paths(n, seed)`.
- Assembly layers: `lib_e1.py` (base Spaces `Run`, `FixedProportions`, `Optimised`,
  `ProRataFunding`, `Aggregated`, `Detail`, `MultiPath`, installed in the user's model),
  `lib_e2.py` (`new_model`, `add_book`, `add_market`, `add_liabilities`, `add_strategy`,
  `add_policy`, `add_output`; one Space `Run`), `lib_e3.py` (TOML read by `build`, which
  calls E2's builders; `run(path)`).
- In every style the run is the Cell `result()` (the A2s loop in one call), the carry at the
  start of month t the Cell `state(t)` (re-run on demand), the month as a policy sees it
  `month(t)`. Nine paths: an ItemSpace per path (`R1[p]`, `m.Run[p]`).
- User code: `user/e1/*.py`, `user/e2/*.py`, `user/e3/*.toml` + `user/e3/run.py`; the user's
  own sweep and optimisation problem are in `user/user_code.py`, shared by all styles and
  counted once (20 lines, 229 tokens), so the style counts show only the wiring.
- Variants, each applied to R1 on its own: (a) a cash sweep above a 2 % buffer after funding;
  (b) instrument-level value, units and trades for year 11 (months 132 to 143); (c) shares by
  class from `max_yield` (PuLP syntax) instead of fixed proportions; (d) nine paths.
- Counting (`compare.py`): lines = non-blank, non-comment; tokens = Python `tokenize` tokens
  (no NEWLINE/NL/COMMENT/INDENT/DEDENT) for `.py`, `"string"|word|punctuation` for TOML (not the
  same tokenizer); variant change = lines added and removed by a unified diff against R1.
- Single process, short runs (the machine was shared with a timing worker).

## Results

### Comparison table (style x measure)

| Measure | E1 Spaces + inheritance | E2 builder functions | E3 config file |
|---|---|---|---|
| R1 identical numbers across styles (R1, a to d) | yes, bit for bit (`results/compare.json`) | yes | yes |
| R1 user code: lines / tokens | 11 / 90 | 10 / 93 | 16 / 71 (13 TOML + 3 Python) |
| (a) sweep: lines added / removed | 3 / 0 (import, ref, override `between` formula) | 2 / 0 | 2 / 0 |
| (b) detail year: | 2 / 1 (swap base `Aggregated` for `Detail`, set year) | 1 / 0 | 3 / 0 |
| (c) PuLP problem: | 3 / 1 | 2 / 1 | 2 / 1 |
| (d) nine paths: | 3 / 2 (base `MultiPath` first, item-space formula, loop) | 2 / 2 | 1 / 0 |
| Sum of changed lines (a to d) | 15 | 10 | 9 |
| Style-specific concepts (below) | 9 | 4 | 6, plus E2's for inspection |
| Wrong turns writing it (`WRONG-TURNS.log`) | 1 (overriding an inherited Cell) | 0 | 1 (model named after the file: invalid name) |
| Silent wrong results found | 2: base order (MultiPath after Run runs path 0 nine times; Aggregated and Detail both listed: no detail, no error) (`results/e1_order.json`) | 0 found | 1 with a naive builder: misspelled section `[markets]` with `paths = 9` runs one path, no error (`results/e3_typo.json`) |
| Exported (`mx.export_model`), R1, a, c, d | exports, identical | exports, identical, after reducers were made picklable | as E2 (it builds E2's model) |
| Inspect month 137 cash | `R1.result()["cash"][137]` or `R1.state(138).cash` | `m.Run.result()["cash"][137]`, `m.Run.state(138).cash` | `res["cash"][137]` |
| Value by class at 137 | `R1.result()["value_by"][137]`, names in `["labels"]["value_by"]` | same on `m.Run` | same on `res` |
| Trades of the last decision | `R1.state(600).last_decision` -> `(576, array(50))` | `m.Run.state(600).last_decision` | not in `res`: `m = lib_e3.build(cfg)` then `m.Run.state(600).last_decision` (E2's API) |

Concepts the user must know, beyond those common to every style (instrument table columns; a
policy is `f(month) -> unit change per row or None`; strategy objects; reducers; the result
dict and its labels; `state(t)`, `month(t)`; PuLP syntax for (c)):
- E1 (9): modelx model and Space; base Spaces and the `bases` list; References as inputs set
  by attribute; which block defines which name (`strategy`, `between`, `outputs`, `rates`);
  base order decides when two blocks define a name; overriding an inherited Cell is
  `R1.between.formula = ...`, not `new_cells`; a lambda formula sees only names in the Space,
  so a user function must also be set as a Reference (`R1.sweep = sweep`); an ItemSpace by
  `formula=lambda path: None` and `R1[p]`; inputs a block leaves undeclared give `NameError`.
- E2 (4): the six `add_` builders; policies apply in the order added; the model's one Space
  `Run` and its Cells; `paths=9` makes `Run[p]`.
- E3 (6): TOML (tables, arrays of tables); the section and key names; user code as
  `"module:function"`, which must be importable; relative file names read from the config's
  directory; `run` returns a list when `paths > 1`; for anything not in `res`, `build` and
  E2's model.

### What the user sees on a typical mistake
Full stderr in `results/mistakes/*.stderr.txt`. In all three styles the run is one Cell, so a
mistake inside the run shows 23 lines (E3: 26), of which about 10 are modelx internals, then:

    modelx.core.errors.FormulaError: Error raised during formula execution
    KeyError: "instrument table has no column 'clss'; columns are ['cls', 'coupon', 'id', 'maturity', 'units']"

    Formula traceback:
    0: R1.Run.result(), line 2

    Formula source:
    def result():
        return core.run(book, rates(), liab_cf, policies(), strategy, months)[0]

Wrong column and wrong policy shape give the same message in every style (the core raises it):

    stubcore.PolicyError: sweep_bad at month 1 returned shape (); expected (50,) (one unit change per instrument row)

Missing liabilities differs:
- E1: `NameError: name 'liab_cf' is not defined` inside `result()` (the block leaves the input
  undeclared);
- E2: `stubcore.InputError: liabilities: not given` inside `result()`;
- E3: `KeyError: 'liabilities'` at `lib_e3.py` line 39 (`cfg['liabilities']['cash_flows']`),
  9 lines, no modelx frames, no line of the config named.
No style points at the user's own line for a mistake that surfaces during the run: the
traceback ends in the library's `result()` formula. E2 and E3 could check eagerly at assembly
(a builder sees the book when an output names a column; E3 sees the whole file); E1 cannot,
since References are set in any order and only read when a Cell runs.

### Exported and compiled: what sits where (stated, not built)
- In every style the model holds the same thin layer: Cells `result()`, `state(t)`,
  `month(t)`, `policies()`, `rates()` (E1 also `strategy()`, `between()`, `outputs()`), each a
  one-line call into the core; References hold inputs (book, liabilities, rates) and, in
  E2/E3, the built objects (strategy, policy list, reducers). The step, kernels, policies,
  strategy, reducers, PuLP layer and solver are functions and objects in imported modules.
- Exported: works for all three as they stand (`results/export.json`), identical numbers, on
  one condition found here: what a builder puts in a Reference must pickle (closures did not:
  `AttributeError: Can't get local object 'aggregated.<locals>.reduce'`). E1 escaped it by
  building objects inside Cells. User functions are pickled by reference, so the exported
  package still imports `user_code` and the core.
- Compiled: the Cells layer is a handful of calls per run, so compiling it gains nothing; the
  core's loop is the compiled block (component 10). User policies stay Python functions called
  once a month from the loop (here 0.8 us a call); a policy written as Cells would tie the
  compiled loop to the model per month (below). E3 adds nothing to compile: it produces E2's
  model.

### Policy as a plain function against Cells (H13; `results/policy_cells.json`)
Pro-rata funding: the library's plain function, and a Space `Funding` with Cells `need(t)`,
`sellable(t)`, `net(t)`, `s(t)`, `dq(t)` reading the month from a Reference `M` (dict by month)
that an adapter fills before calling `dq(t)`. Identical numbers, live and exported. 551
between-decision months, 27 with a sale; 11 runs each, medians:

| Form | per call (us) | run (ms, 600 months) | per month in the run (us) |
|---|---|---|---|
| plain function | 0.78 | 21.9 | 36 |
| Cells, live modelx | 16.0 | 38.5 (includes clearing 1,183 values per run) | 64 |
| Cells, exported Python | 4.5 | 23.8 | 40 |

Cost: about +15 us per month live for 5 Cells (+9 ms a run). On the stub run that is +76 %; on
the 2 s target run of T-2 it would be about 0.5 %, so the 5 % cost condition alone would not
reject Cells. What does: (1) a second run (next path) without resetting `M` reuses every cached
month and is silently wrong (cash differs by up to 20.6); live, re-assigning `M` resets it;
exported, re-assigning resets nothing and there is no public clear (the caches are private
`_v_<name>` dicts); (2) the month must be copied before it is handed to the Cells, since the
step moves units and cash after each policy (otherwise a recomputed Cell sees later values);
(3) every month's snapshot and values are kept (551 months; at W1 size that is the A2c memory
problem again); (4) a Cell may not return None unless `allow_none` is set; (5) nine paths need
a path dimension in the Cells too.

Inspection of an intermediate value (month 85, the funding month nearest 137):
- Cells, after the run: `F.need(85), F.net(85), F.s(85)` -> `(1.414, 26956.26, 5.246e-05)`;
  `F.s.precedents(85)` lists `net(t=85)` and `need(t=85)` with values. Direct and complete.
- Plain function: `m = core.month(..., 85)` (`R1.month(85)` in E1/E2) re-runs to month 85 and
  gives the policy's input; `prorata_funding(m)` gives the result; the locals `need`, `net`,
  `s` need a debugger (the pdb session in the JSON prints the same three values) or a change
  to return them.
Against H13's rule: intermediate values can be inspected without Cells (month(t) plus a
debugger, or a diagnostics return), so plain functions; Cells inspect more conveniently.

## Result against the pass condition
- H8: E2 has the fewest lines for R1 (10 against 11 and 16), no wrong turns, the fewest
  concepts, no silent wrong result found, and second-smallest variant changes (10 lines against
  E3's 9 and E1's 15). E3 has the fewest tokens (71) and the smallest change for (d) (1 line).
  Read together: E2 passes, with E3 close on size and behind on concepts, inspection and
  error reporting. E1 is last on every measure but tokens.
- H13: plain functions (the "cannot otherwise be inspected" half of the rule fails for Cells;
  the hazards above weigh further).

## What this means
- Recommended assembly style: **E2, builder functions** over one model with one `Run` Space.
  Reasons: smallest user program; variants are one or two added lines; policies, problems and
  outputs are Python objects, not strings; inspection uses the same model the user built;
  assembly order is explicit and a misspelled builder or argument fails loudly in Python; it
  exports as it stands (with picklable references).
- What the others do better:
  E1 builds every object inside Cells, so the model tree shows the strategy, policy list and
  outputs as Cells (`R1.between()`), References hold only data and export needs no pickling
  rule; it is familiar to lifelib users. E3 is the least to type for a standard assembly and
  the smallest diff for parameter changes (nine paths: one line), stores and compares well,
  and needs no Python for a library-only assembly. Both can sit on E2: E3 is already 60 lines
  on E2's builders, and E2's model is a modelx model a lifelib user can open.
- Policies: plain functions passed to the run, with `month(t)` to rebuild a policy's input for
  inspection; consider a convention that a policy may return diagnostics with its trades.

## Not done, limits
- One worker wrote all three libraries and all user code, each library just before its user
  code: the wrong-turn counts are a lower bound, and lean toward styles whose library is
  small. v7 asked for three workers, one style each; this is the cheaper version.
- The stub has the real shapes, not the real size: Cells overhead per month is per Cell, so a
  real policy with more Cells costs more; `state(t)` re-runs from month 0 (no checkpoints), which
  is 20 ms here and up to 2 s on W1; real errors deep in kernels, real liabilities and real
  optimisation problems (seven in `m2opt`) are not covered.
- Not shown: compiled assembly (stated only), thread safety of a shared model across paths,
  eager validation in E2/E3 builders (only noted), E3 with a schema check, a user-written
  block in E1 (a user's own Space with Cells, which is where E1 would add most).
- Timings are on a machine shared with a timing worker; per-call figures, 11 runs each.
- Tokens for TOML and Python come from different tokenizers.

## Failed or abandoned attempts
See `WRONG-TURNS.log` (kept verbatim): E1 override of an inherited Cell; E3 model name from a
file name; the core's first reducer had no labels and was a closure (not exportable from
References); policy Cells returning None and the exported Cells having no `clear`.

## Reproduce
From this directory, with `/root/.venv-alm/bin/python` and `PYTHONPATH=.:user`:
`make_data.py` (inputs), `compare.py` (identity, lines, tokens, diffs), `mistakes.py`,
`inspect_demo.py`, `export_try.py`, `policy_cells.py`, `e1_order.py`. Each writes to
`results/`. Each run takes seconds.
