# S2 Assembly with modelx's own interfaces: N1 inheritance, N2 composition, N3 template

| | |
|---|---|
| Plan reference | PLAN-M2 rows 12 and 16; v7 axis E, H8, H13; owner direction of 2026-12-09: no self-made construction interface |
| Worker, dates | S1 (second round), 2026-12-09 |
| Branches and commits | lifelib `alm/m2-s1`; modelx `/home/user/modelx` cf0da32 (as installed in `/root/.venv-alm`); modelx-cython read only (`/home/user/alm_build/m2-mxcy` 52ed2a8) |
| State | done |

## Question
With the owner's direction that users assemble models with modelx itself (models, Spaces,
Cells, References, `bases`, formulas and parameters, ItemSpaces, `read_model`/`write_model`,
export) and imported modules, which arrangement should the library ship: N1 base Spaces the
user derives from, N2 imported modules the user composes into Spaces they create, or N3 a
ready model the user edits in place? Do they avoid S1's two silent failures?

## Pass condition (fixed before running)
As in S1: identical numbers in every option, live and exported; then fewest lines, tokens,
concepts and wrong turns, least change per variant; silent failures avoided by construction or
made loud without a wrapper API.

## Setup
- Same stub core as S1 (`../s1/stubcore.py`, `../s1/data/`); the user's sweep and problem in
  `../s1/user/user_code.py`.
- Library, shipped as modelx models and importable modules:
  `make_lib.py` (the author's script, modelx calls only) writes `lib/ALMBlocks` (N1: base
  Spaces `Book`, `Market`, `Liabilities`, `Strategy`, `Outputs`, `Run`, `FundingCells`;
  formulas in `alm_blocks.py`) and `lib/R1Template` (N3: one Space `Run[path]`; formulas in
  `alm_formulas.py`). N2 has no shipped model: the user calls `new_cells(formula=...)` with the
  functions of `alm_formulas`. `almx.py` holds three helper functions (`require`,
  `cells_policy`, `check_bases`).
- In all three: the run is a Cell `result()` of an ItemSpace `Run[path]` (or `R1[path]`) that
  calls the core's loop (A2s); `state(t)` and `month(t)` re-run on demand; policies are plain
  functions held in a Reference `between` (a list); strategy and reducers are objects held in
  References (N2, N3) or built by Cells from parameter References (N1).
- Variants as in S1, plus (f): funding as Cells (`need`, `sellable`, `net`, `s`, `dq` by
  month, reading the month from a Cell `M()` that returns a dict cached per ItemSpace) that the
  user switches on by overriding the `policies` formula.
- Counting as in S1 (`measure.py` reuses S1's functions). Short single-process runs.

## Results

### Comparison (`results/measure.json`, `results/mistakes.json`, `results/hazards.json`)

| Measure | N1 inheritance | N2 composition | N3 template |
|---|---|---|---|
| Identical numbers: across options, against S1's E2, exported (`mx.export_model`), R1, a to d, f | yes, 6 of 6 exported | yes, 6 of 6 | yes, 6 of 6 |
| R1 user code, lines / tokens | 7 / 79 | 17 / 151 | 7 / 60 |
| (a) sweep, lines added / removed | 3 / 0 | 2 / 1 | 2 / 0 |
| (b) detail year | 1 / 0 (`R1.detail_year = 11`) | 1 / 1 | 1 / 0 |
| (c) PuLP problem | 2 / 0 (`R1.problem = max_yield`) | 2 / 1 | 2 / 0 |
| (d) nine paths | 2 / 1 (`R1.npaths = 9`, loop) | 2 / 2 | 2 / 1 |
| Sum (a) to (d) | 9 | 12 | 8 |
| (f) funding as Cells | 3 / 1 (add `FundingCells` base, override `policies`) | 4 / 0 (add the five Cells, override, `np`) | 1 / 0 (override `policies`) |
| Style-specific concepts (below) | 6 | 5, with 11 Reference names to set | 3 |
| Wrong column | `KeyError: "instrument table has no column 'clss'; columns are [...]"`, 23 lines, formula traceback `R1.R1[0].result()` | same, 24 lines | same, 24 lines |
| Policy of wrong shape | `PolicyError: sweep_bad at month 1 returned shape (); expected (50,) ...` | same | same |
| Missing input | `InputError: required References not set: liab_file`, traceback names `R1[0].liab_cf()` | `NameError: name 'liab_cf' is not defined` | `InputError: required References not set: liab_cf` |
| Base order (S1 hazard 1) | avoided by construction for the library's blocks; a user's own block that redefines a name is still silent; `almx.check_bases` makes it loud | cannot arise (no bases) | cannot arise (one Space) |
| Cached months across paths (S1 hazard 2) | avoided: each `R1[p]` has its own Cells | same | same: funding Cells on two paths equal the function, path by path |
| Month 137 cash; value by class | `R1[0].result()["cash"][137]`; `["value_by"][137]`, `["labels"]` | `Run[0]...` | `m.Run[0]...` |
| Trades of the last decision | `R1[0].state(600).last_decision` -> `(576, array(50))` | `Run[0].state(600)...` | `m.Run[0].state(600)...` |
| Wrong turns, user code | 0 | 0 | 0 |
| Wrong turns, library (mine, `WRONG-TURNS.log`) | 2 (the ItemSpace formula is not inherited; `_space.bases` not available in a formula) | 0 | 1 (Cells may not return None; also met in S1) |

Concepts beyond those common to all (a model, a Space, calling a Cell, setting a Reference,
`X[path]`, the domain objects of S1):
- N1 (6): `read_model`; `bases=`; the derived Space must repeat `formula=lambda path: None`
  (the parameter is not inherited); which block holds which parameter (`book_file` in Book,
  `npaths` in Market, `problem` in Strategy, `detail_year` in Outputs, `between` in Run);
  inputs are file names loaded by Cells; a user's own block must not redefine a name.
- N2 (5): `new_model`; `new_space(formula=...)`; `new_cells(formula=f)` with the library's
  formula functions; every Reference those formulas read (core, ax, floor, months, book,
  liab_cf, scen, strategy, between, outputs, and np for funding Cells); `.formula` to override.
- N3 (3): `read_model` of the template; which References to set and which to replace;
  `.formula` to override.

### S1's two silent failures (`results/hazards.json`)
1. **Base order.** In N1 every name is defined by one block only, and alternatives are chosen by
   a Reference (`problem`, `detail_year`, `npaths`), not by swapping blocks. Reversing the
   `bases` list gives identical results. A user's own block `MyOutputs` listed after `Outputs`
   is still ignored without a word (no detail output). It cannot be checked inside a Cell (a
   formula's `_space` has no `bases`), so the check is a helper function at assembly time:
   `almx.check_bases(C)` -> `ValueError: C: names defined by more than one base (the first
   listed wins): {'outputs': ['Outputs', 'MyOutputs']}`. N2 and N3 have no bases.
2. **Cached months.** With the run as an ItemSpace per path, each path has its own Cells and
   its own `M()`, so the S1 failure (path 1 reusing path 0's months) cannot occur: funding
   Cells on two paths equal the plain function path by path, and `state(600)` inside an item
   agrees with `result()`. Live, changing a Reference after a run deletes the ItemSpaces (2 -> 0)
   and the next call is correct. **Exported, it is silent:** setting `E.Run.floor` after
   `E.Run[0]` exists raises nothing and `E.Run[0].result()` returns the old numbers (cash off
   by up to 296). The modelx-cython docs (`doc/source/bind.md`) describe a
   `StaleItemSpaceError` from modelx 143ca38; the installed modelx (cf0da32) does not have it.
   A fresh instance, `type(E)()`, gives correct numbers. Rule for exported and compiled runs:
   one instance per input set, inputs set before the first ItemSpace (as `bind` requires).
3. **Missing inputs.** The required-Reference convention (blocks or the template declare
   inputs as `None`; the first line of a Cell calls `ax.require(...)`) turns a NameError into
   `InputError: required References not set: liab_cf`. In N2 the user declares the References,
   so a forgotten one is still a NameError.

### Months as Cells (A2c), for the note
A Cell `month_(t)` that calls `core.step(month_(t-1)[0], ...)` reproduces cash at 137 and 599
exactly, 600 levels deep without a recursion error, and keeps 600 carries per path (the memory
growth of A2c). What would change: policy Cells could read `month_(t)` directly (no `M()` dict
and no copy), every month opens in the model tree, and a policy's intermediate values are
Cells by nature; the price is memory per month (L11: +83 MB over 480 months at W1 size), a
parameter bound for `t` in the compiled spec (`cells_param_size`), and a run that is no
longer one call.

### Exported and compiled: where code sits
- Cells (the model, all options): `result()`, `state(t)`, `month(t)`, `policies()`, `rates()`;
  in N1 also `book()`, `liab_cf()`, `strategy()`, `outputs()`; funding Cells only in (f).
- Imported modules, held in References: the core (step, kernels, policies, strategies,
  reducers, PuLP layer, solver), `almx`, numpy, and the user's own functions inside the
  `between` list or as `problem`.
- Export flattens inheritance: a derived Space becomes its own class with the formulas copied
  (S1's `_mx_classes.py`); a lambda formula becomes an ordinary method. All 18 exports match.
- Compiled: the Cells layer is a few calls per run and gains nothing from compiling; kernels
  come in as native modules through References.

### modelx-cython support of the features used (read, not built)

| Feature | Used by | Compiled models | Source |
|---|---|---|---|
| Inheritance (`bases`) | N1 | Through export, which flattens derived Spaces into their own classes; mx2cy compiles the exported package. No mx2cy test sample uses bases (all `_bases = []`); "derived Spaces inheriting child Spaces" is listed as not done | `modelx_cython/tests/samples/*/__init__.py`; `devnotes/plat1/REPORT.md` item 5 |
| ItemSpaces (`Run[path]`) | all | Supported; inputs bound before the first ItemSpace; new inputs on a new instance `type(model)()`; threads per range of ItemSpaces | `doc/source/tutorial.md`, `bind.md`, `freethreading.md` |
| References to modules and functions | all | Supported; with `native_kernels`, a Reference holding the sampled module or a `cpdef` function compiles to a C call, otherwise a Python call; `bind` sets data References only | `doc/source/spec.md` (native_kernels), `bind.md` |
| Dynamic References (ItemSpace formula returning `refs`) | none here (`scen[path]` instead) | modelx fork export supports a restricted literal form (unsupported forms fail at export); mx2cy handles them (collect reuse off) | modelx `tests/export/test_dynamic_references.py`; `modelx_cython/collect.py` |
| Lambdas and comprehensions inside a Cell body | none in N1 to N3 (a lambda used as a formula exports as an ordinary method) | Such Cells stay Python methods (not C-level) | `doc/source/architecture.md`, step 6 |
| Stale ItemSpace check | all | Removed from the compiled runtime by design; a new instance per input set | `bind.md` |

### Helper functions that stay reasonable (item 4)
They take values and return values, or raise; none creates or changes a Space, a Cell or a
Reference:
- loaders that return data: `read_book(path) -> Table`, `paths(n, seed) -> array`;
- domain objects held in References: reducers (`aggregated(by)`, `detail(year)`), strategies
  (`FixedProportions`, `Optimised(problem)`), policies (`prorata_funding`) and policy
  factories (`cells_policy(store, cell)`);
- the step, `run`, `month`; and checks: `require(**refs)` called from Cells,
  `check_bases(space)` called after composing (it only reads).
The line: a function that sets References on a Space, adds Cells or Spaces, or reads a file
and builds a model is a construction interface and is out (S1's `add_*` and `build`). The
library author's `make_lib.py` uses modelx calls and is not user API. `alm_formulas.RUN` (a
tuple of formula functions for N2) is data, at the edge.

## Result against the pass condition
All options give identical numbers live and exported. N3 has the fewest tokens (60), the
fewest concepts (3) and the smallest variant changes (8 lines for a to d; 1 for funding as
Cells); N1 ties on lines (7) and is close on changes (9); N2 is roughly twice the code (17
lines, 151 tokens) and leaves missing inputs as NameError. No option has a silent wrong result
in live modelx once the library declares one name per block; all three share the exported
stale-input hazard.

## What this means
- Recommended: **N3 for users, with the template assembled by the library from N1 blocks.**
  The user reads one ready model, sets inputs, replaces References (policies, strategy,
  outputs, paths) and overrides a formula where needed; everything sits in one Space, and
  paths and repeated runs are ItemSpaces. The library keeps its blocks with one name each
  (checked by `check_bases` in its own tests) and derives each template (R1, R2, R4) from them,
  so formulas are not copied between templates.
- What the others do better: N1 lets a user add a whole block of their own Cells and reuses
  blocks across many assemblies; its file-name inputs make a written model self-contained;
  it is lifelib's habit. N2 is fully explicit, needs no shipped model file and no pickled data
  in it, and suits the library's tests.
- Policies: plain functions in a Reference; Cells only as an inspection aid (one formula
  override in N3), now safe across paths under ItemSpaces.
- Exported and compiled runs: one model instance per input set; the missing
  `StaleItemSpaceError` should be confirmed or brought into the installed modelx.

## Not done, limits
- One author for library and user code; user-level wrong turns are therefore 0 everywhere
  and say little. The library wrong turns are the informative ones.
- N3's template carries pickled data (`_data`: a `Table`, strategy and reducer objects); a
  template written by one version of the library may not read under another. Not tested.
- N1 + N3 combined (a template derived from blocks) was not built; its derived `Run` would
  need the path formula repeated (not inherited).
- Compiled models not built; support is read from documentation and tests. Inheritance has
  no compiled test sample.
- Stub scale: `state(t)` re-runs from month 0 (20 ms here, up to 2 s at W1 size).

## Failed or abandoned attempts
`WRONG-TURNS.log`.

## Reproduce
From this directory, `PYTHONPATH=.:../s1:../s1/user /root/.venv-alm/bin/python <script>`:
`make_lib.py`, `make_variants.py`, `measure.py`, `mistakes.py`, `hazards.py`,
`inspect_demo.py`. Each writes to `results/`, in seconds.
