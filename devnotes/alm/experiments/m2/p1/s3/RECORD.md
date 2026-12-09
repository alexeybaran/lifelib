# S3 Assembly by import_module, bases and copy (library as importable modules)

| | |
|---|---|
| Plan reference | PLAN-M2 rows 12 and 16; v7 axis E; owner direction of 2026-12-09 (third): normal modelx commands only, library as importable modules, no constructing helper |
| Worker, dates | S1 (third round), 2026-12-09 |
| Branches and commits | lifelib `alm/m2-s1`; modelx installed `/home/user/modelx` cf0da32; fork `/home/user/alm_build/m2-modelx` 1b82902 (`alm/m2-platform`, installed + 6 commits); modelx-cython read only |
| State | done |

## Question
With the library shipped as Python modules (formula modules that become Spaces with
`import_module`, kernel modules held in References), how does a user assemble R1 and its
variants with `new_model`, `import_module`, `new_space(bases=...)`, `copy`, References,
formula overrides and ItemSpace parameters? What do `import_module` and `copy` actually do?

## Pass condition (fixed before running)
As in S1 and S2: identical numbers (to S1 and S2, live and exported); then lines, tokens,
concepts, variant cost; hazards avoided or made loud without a constructing helper.

## Setup
- Stub core and data of S1; `almx` of S2 (`require`, `cells_policy`, `check_bases`: functions
  that read or raise, nothing constructed).
- `blocks/`: one formula module per block, `Book`, `Market`, `Liabilities`, `Strategy`,
  `Outputs`, `Run`, `FundingCells` (S2's formulas, unchanged), each with a module-level dict
  `REFS` of the References its formulas need (modules and defaults), which the user passes as
  `import_module(module, refs=module.REFS)`. `AllInOne` holds every formula of a run in one
  module (for arrangement ii).
- Arrangement (i) **bases**: import each block as a Space, derive `R1` from them with
  `new_space(bases=..., formula=lambda path: None)`.
  Arrangement (ii) **copy**: import `AllInOne` as one Space `R1[path]`; `R1.copy(m, 'R1c')` for
  a variant run beside the first.
- `probe_import_copy.py` with `probe/pm.py` on both modelx versions; `measure.py`,
  `hazards.py` (both modelx versions), `mistakes.py`; results in `results/`.

## Results

### What `import_module` and `copy` do (`results/probe_installed.json`, `probe_fork.json`; identical on both)
- **`import_module(module, name=None, recursive=False, **params)`** (alias
  `new_space_from_module`): creates a child Space named after the module's last name part
  (`name=` overrides) and passes `bases`, `formula`, `refs` to `new_space`. Every
  `FunctionType` object whose `__module__` is the module becomes a Cell. Bites:
  - **No References are created from the module.** Imports (`np`, `sqrt`) and constants (`X`)
    are ignored; a formula using them fails at call time: `NameError: name 'np' is not defined`.
    The References must be given as `refs=` or set afterwards (hence `REFS` in each block).
  - **Every function becomes a Cell**, including helpers (`helper`) and a module-level lambda
    (`lam`): a block module must contain formulas only.
  - **Functions imported into a module are skipped**, so a module cannot be composed from
    others: `from blocks.Book import *` gives a Space with no Cells. `AllInOne` therefore
    repeats the block formulas' source.
  - A second import of the same module without `name=`: `ValueError: Cannot create space 'pm'`.
  - The module name is recorded as the Space's `source` (used by `reload`), not by export.
- **References to modules survive** `write_model` as `np = ("Module", "numpy")` and export as
  `self.np = _mx_sys.import_module('numpy')`: the module is imported by name where the exported
  package runs. Functions in References (the `between` list, `problem`) are pickled by
  reference: their modules must be importable there too.
- **`UserSpace.copy(parent, name=None, defined_only=False)`** copies the Space's own Cells
  (formulas), References and child Spaces, and its parameter formula; the copy is independent
  (a Reference or formula changed on either side does not reach the other); ItemSpaces are not
  copied (1 -> 0); copying into another model works. **It does not copy inheritance:** the copy
  of a derived Space has no bases and none of the inherited Cells (`[]`, `[]`), so
  `Acopy[0].result()` fails: `AttributeError: Attribute 'result' is not in space <ItemSpace H.Acopy[0]>`.
  Copy suits Spaces that hold their own Cells (arrangement ii, or one block copied to make a
  user's variant block).
- The fork does not change any of this. It does change exports (PC3, below).

### Comparison (`results/measure.json`, `results/mistakes.json`, `results/hazards_*.json`)

| Measure | (i) bases | (ii) copy |
|---|---|---|
| Identical: (i) against (ii), S1's E2, S2's N3, exported (14 of 14) | yes | yes |
| R1 user lines / tokens | 8 / 97 | 7 / 61 |
| (a) sweep, (b) detail, (c) PuLP, (d) nine paths (lines added/removed) | 3/0, 1/0, 2/0, 2/1 | 3/0, 1/0, 2/0, 2/1 |
| (f) funding as Cells | 4/2 (import FundingCells, add it, override) | 1/0 |
| (c) as a copy beside R1 | a second `new_space(bases=B)` (copy loses bases) | 4/0 (`copy`, `problem`, run), R1c equals (c) |
| Concepts | 7: `new_model`; `import_module(m, refs=m.REFS)`; `bases=`; repeat `formula=lambda path: None`; which block holds which parameter; `.formula`; no user block may redefine a name | 5: `new_model`; `import_module(..., name, refs, formula)`; which References; `.formula`; `copy` for a run beside |
| Wrong column; wrong policy shape | `KeyError: "instrument table has no column 'clss'; ..."`; `PolicyError: sweep_bad at month 1 returned shape (); expected (50,) ...` | same |
| Missing input | `InputError: required References not set: liab_file` (traceback `R1[0].liab_cf()`) | same |
| Forgot `refs=` | `NameError: name 'core' is not defined` in `R1[0].result()` | same |
| Inspect | `R1[0].result()["cash"][137]`, `["value_by"]`, `["labels"]`; `R1[0].state(600).last_decision` -> `(576, array(50))` | same; one Space holds every Cell |
| Base-order hazard | library blocks: one name each, reversed bases identical; a user block (a copy of `Outputs`, formula changed) listed after `Outputs` is ignored without a word; `almx.check_bases` -> `ValueError: C: names defined by more than one base (the first listed wins): {'outputs': ['Outputs', 'MyOutputs']}` | cannot arise |
| Cached months across paths | ItemSpace per path: funding Cells on two paths equal the function | same |
| Live: Reference changed after a run | ItemSpaces deleted (1 -> 0), result correct | same |
| Exported: Reference changed after `R1[0]` exists | installed modelx: no error, **old numbers** (cash off by 296); fork (PC3): cleared, correct; fresh `type(model)()` correct on both | same |

### What modelx-cython needs for a model assembled this way (read, not built)
- It compiles the exported package, so everything above about export applies: inheritance is
  flattened into each derived Space's class; module References become imports by name; the
  block modules themselves are not needed after export (formulas are copied), but the core,
  `almx`, numpy and the user's policy modules must be importable.
- Kernels as compiled modules in References: `native_kernels` in the spec with a `.pxd`
  (`doc/source/spec.md`); `bind` re-binds data References only, before any ItemSpace exists;
  each new input set on a new instance (`bind.md`). PC3's clearing does not apply to compiled
  Spaces (fork commit c9b11dd: "A compiled Space ... keeps its behaviour").
- No compiled test sample uses `bases` (all `_bases = []`).

## Result against the pass condition
Both arrangements pass on numbers and export. (ii) is shorter (7 lines, 61 tokens) and has
fewer concepts; (i) costs 1 line and 36 tokens more for R1 and the same for (a) to (d), and keeps
each formula in one place.

## What this means
- Recommended: **(i), block modules derived with `bases`**, as the library's form. Each block
  is one module, one name each (checked by `check_bases` in the library's tests); the user
  imports the blocks with `refs=module.REFS`, derives `R1[path]` and sets References. A variant
  beside a run is a second `new_space(bases=B)`; `copy` is used on blocks (to make a user's
  variant block, then derive), not on the derived run.
- What (ii) does better: one Space with every Cell, the smallest R1 and (f), and `copy` works
  for a second portfolio or a variant run. Its cost is a module that repeats the blocks'
  formulas, since `import_module` cannot compose modules; for a few fixed assemblies the library
  could ship such modules and test them against the blocks.
- Exported and compiled runs: one instance per input set unless the fork's PC3 is adopted (it
  turns round 2's silent stale result into a correct one for exported models).
- Superseded from rounds 1 and 2: E2's `add_*` builders and E3's configuration file (round 1's
  recommendation); round 2's `read_model` templates and libraries (`lib/ALMBlocks`,
  `lib/R1Template`, `make_lib.py`) and N2's loop of `new_cells` over a tuple of formulas.
  Kept: the stub core, policies as plain functions in a Reference, the run as an ItemSpace per
  path, the required-Reference convention (`ax.require`), `check_bases`, `cells_policy`, S1's
  function-against-Cells timings.

## Not done, limits
- The `REFS` convention (a dict per module the user passes) is the library's, not modelx's;
  forgetting it gives a NameError at the first call, not at import.
- One author for library and user code; no user-level wrong turns to report. Library-level
  findings are the import_module rules above (helpers become Cells; no References; no
  composition) and copy losing inheritance.
- Compiled models not built. Stub scale as before.

## Failed or abandoned attempts
- First probe run hung: a stray `cat >` without input in the shell command waited on stdin
  (stopped; no result lost).
- `hazards.py` first compared the detail output with `np.array_equal`; it is a dict by month
  (replaced with S1's `same`).

## Reproduce
From this directory with `/root/.venv-alm/bin/python`:
`PYTHONPATH=/home/user/modelx:probe python probe_import_copy.py results/probe_installed.json`
(and `/home/user/alm_build/m2-modelx` for the fork);
`PYTHONPATH=.:../s2:../s1:../s1/user python make_variants.py | measure.py | mistakes.py`;
`PYTHONPATH=<modelx>:.:../s2:../s1:../s1/user python hazards.py results/hazards_<tag>.json`.
