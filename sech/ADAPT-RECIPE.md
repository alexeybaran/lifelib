# Adapting a released SEC model to higher-level syntax

Each released `X_SEC` model was made in two steps: an SE text that runs the product in force, keyed by `point_id`
and reading pandas where it uses a value, then one compile-step commit `c` that rewrote it for the compiler
(per-policy attributes copied into `Data` vectors read by row position, lookup tables rebuilt as padded NumPy arrays
with their extents and bounds, labels as integer constants, hand loops and hand-split tuples). The higher-level text
`X_SECH` **starts from the SE text**, the model's tree at `c^`, and changes it only as far as the proposed compiler
needs to make it fast, and as far as equality with the released model requires. The worked example is MYGA
(`lifelib/libraries/uslib/products/fixed_deferred_annuity/`; `CASE-MYGA.md` shows cells side by side).

**Current rule: tables only.** The owner has since narrowed the proposal. `X_SECH` is the released `X_SEC` text
with table improvements only: buckets 1-6 of `sech/BLOCKS.md` (row reads and keying by `point_id`, decodes from the
row, keyed `.loc`, membership, `asof`, per-policy sub-tables and loops over their index) take the higher-level form,
and everything else takes the released text (its scalar cells and integer-range loops, its hand loops and adds, its
spelling, its year-step chains and split cells). `sech/harness/tables_only.py` does the mechanical part from
`blocks.py`'s classification. The checklist below is the SE-based procedure the texts were first made by; where it
departs from tables only, tables only holds. The domain rule (step 1) holds for both.

## Checklist

Start: copy the SE model folder (`c^`) to `X_SECH`, set its `_name` to `X_SECH`. Then:

1. **Take from the released text what equality needs:** every formula change made at or after `c` (an actuarial fix,
   a cap, a refusal at the edge of the domain, a repaired value), every input refusal the released `Data` or
   `Projection` makes that SE does not, and the released model's messages where a refusal is kept. This includes
   range and overflow refusals (an age outside a rate table's range, a re-raise of Python's `OverflowError` where C
   would give an infinity). Equality includes the released model's domain:
   - every deliberate released refusal stays, with its message;
   - every call a projection of a valid point can make, and every in-range direct call, returns the released value;
   - an out-of-range direct call whose released result exists only because of an array need not be reproduced: a
     negative-index wraparound, a padding value, the array's width (a clamp to the last month an array holds). The
     text refuses there, or reads the table as it is, and does not emulate the array. Each such case is listed, per
     model, cell and argument range, with the released behaviour and what the text does; a borderline case is listed
     and decided by the owner, not silently. A released result that is deliberate, such as a sum carried back to
     issue before the valuation date, is not an array accident and stays;
   - a refusal that exists solely to protect a padded array the text no longer has is left out only where, without
     it, the text still raises (a `KeyError` from `.loc`, say) or returns the same value; say so. Where the text
     would return a value, or load a table, that the released model refuses deliberately, the refusal is taken.
   The domain grid (`sech/harness/domaingrid.py`) reports the array-accident calls as a class of their own; every
   other call is 0 different.
2. **Take from the released text what the compiler needs and nothing else:**
   - the integer constants that stand for labels (timings, kinds, columns, schedules) and every cell that passes or
     compares them, where SE passes text: a text argument keeps a dictionary cache;
   - his numbering of text identifiers (scenario, programme, sex, schedule, ...), applied in two places only: the
     lookup table (`Data.*_by_number`: his numbering lines, then `return table.rename(index=number, level="...")`)
     and the model point table (`Data.model_points`: `model_point_table().copy()` with each per-policy number as a
     column, after calling the checks his vectors ran, `model_point_numbers()`, `point_id()`, so they run at load);
   - his inlined formulas where SE keys a cell by a float (a float-keyed cell keeps a dictionary cache).
3. **Do not take** his `Data` vectors, padded arrays, counts, extents, widths, positional keying (`idx`), array-only
   guards, hand loops in place of `sum`/`all`/`any`, or hand-split tuples. Attributes stay SE's
   `model_point()["x"]` reads, with `model_point()` as `data.model_points().loc[point_id]`; tables are read where
   used by `.loc`, `in index`, `index.asof`, keyed by his numbers where SE keyed them by text.
4. **Where SE already compiles fast as written, leave it as written.** Every departure from SE is justified by a
   measured need (the build's `sech.py slow` output: a dictionary cache, an object result on the projection path, a
   read left on pandas per step, or instructions) or by equality with the released model. List the departures by
   kind: labels, numbering, float-key inline, post-`c` formula, refusal, compiler need (say which).
5. **A construct the compiler does not read natively:** do not rewrite it into the released model's low-level form;
   stop and report it with a minimal reproduction.
6. **Docstrings** describe the text as it is.

No actuarial change beyond the released model's own. `spec_sec.py` is used unchanged. The sample `sample_sech.py` is
the released `sample_sec.py` keyed by `point_id` (`projection[int(key)]` over `Data.model_point_table().index`),
otherwise the same calls, **on the committed model point table only**: drop any second export instance run on a
doctored copy of the table (blank or odd-kind columns). A second traced frame whose columns differ in kind keeps the
row's reads on pandas.

**Adjusted-model form** (the first resort): where an SE cell does not compile natively or measures above the
gate, take the adjusted `X_S` model's form of that same cell (the fork's `X_S` at 04d69dbb, which already writes the
higher-level forms the compiler reads natively), adapted to in force and to his integer constants and numbering.
Only where the adjusted model has no usable form do the kinds below apply, or the model is stopped and reported.

**Per-policy decode** (an allowed departure kind): a cell that compares the row's text once per policy,
`is_level()` returning `model_point()["shape"] == "level"`, read by the per-step cells in place of the text
comparison, as MYGA's `is_*` cells are. Only where a per-step cell compares text and the model measures above the
gate without it; report the figure without it beside the accepted one.

**Per-age table in Data** (an allowed departure kind): a per-step cell that derives a rate from a table by
searching its index (an interpolation between pivot ages, say) may be evaluated once in `Data` over the table's key
range, keeping its formula as written, and read per step by `.loc[(group, age), column]`. Only where the model
measures above the gate without it; report the figure without it beside the accepted one.

**Power moved to an integer-keyed cell** (an allowed departure kind): a power inside a loop over a table's index
(`v ** ((s - tk) / 12.0)`) may be moved into a cell keyed by the integer exponent (`disc_mths(k)`), read in the
loop in its place. Only where such a power measures above the gate as SE writes it; report the figure as SE writes
it beside the accepted one. The compiler alternative (typed locals in lowered index loops) is not done.

**Cache-bound keying (spec need)** (an allowed departure kind): a cell SE keys by an argument whose range the
unchanged `spec_sec.py` does not bound (IUL's segment cells, keyed by creation month) may be keyed as the released
model keys it (by slot) with callers indexing to match, so that it fits the spec's dense bounds; every report is the
same either way.

Per-life label accessors (`sex(life)`) and cells that take a text column name (`scenario_rate(t, "market_rate")`)
stay as SE writes them unless the model measures above the gate.

A strict-mode failure whose only cause is the fallback statement of a prefix view (`table.loc[group]` with a cell
argument, lowered, reported as left on pandas) is a known audit false positive: note it and continue.

## Worked example (MYGA)

```python
# released (compile step): Projection.premium_pp, Data.premium
def premium_pp():
    return float(data.premium()[idx])
def premium():
    values = model_point_numbers()["premium"]
    return values.to_numpy(dtype="float64")
# higher-level
def premium_pp():
    return float(model_point()["premium"])
```

```python
# released: a table read through a padded array, its extent and its count (27 code lines with the Data cells)
def wd_scheduled_pp(t):
    if not is_active(t):
        return 0.0
    m = duration_mth(t)
    if m > data.wd_last_mth():
        return 0.0
    return float(data.wd_amount_array()[wd_schedule_number(), m])
# higher-level (13 code lines with the Data cell)
def wd_scheduled_pp(t):
    if not is_active(t):
        return 0.0
    table = data.wd_schedules_by_number()
    key = (wd_schedule_number(), duration_mth(t))
    return float(table.loc[key, "wd_amount"]) if key in table.index else 0.0
def wd_schedules_by_number():                      # Data: his numbering, then one rename
    number = {}
    for key, _ in wd_schedules().groupby(level="wd_schedule_id"):
        number[key] = len(number) + 1
    return wd_schedules().rename(index=number, level="wd_schedule_id")
```

```python
# a step function: the level at or before t
def scenario_rate(t, name):
    sub = scenario_table()                         # data.rate_scenario_by_number().loc[scenario_number()]
    if name == MVA_REF_YIELD:
        return float(sub.loc[sub.index.asof(t), "mva_ref_yield"])
    ...
# a membership check that read an extent array
    if (maturity_age - 1, mort_schedule()) not in data.mort_rates_by_number().index:
        raise ValueError(...)
```

## Harness (`sech/harness/`)

`sech.py` takes a model name (`X_SEC`); locations are environment variables (its docstring).

| step | command | accepts when |
|---|---|---|
| code lines and cells | `sech.py count X_SEC` | — (reported: SE, released, higher-level; lines changed from SE) |
| what stays slow | `sech.py slow X_SEC higher WORK` | the projection path has no dictionary cache, no object result, no per-step read on pandas |
| live values | `sech.py values X_SEC out.json TREE` | every value the released item caches is bit-identical |
| build | `sech.py build X_SEC released\|higher TREE WORK` | builds; `WORK/live.json` written |
| report check | `sech.py check X_SEC higher TREE WORK` | translate warnings 0, strict table-read switch exits 0, 0 pandas calls in the measured loop, compiled = live |
| instructions | `sech.py ir X_SEC released\|higher TREE WORK` | two concurrent counts; per projection, 15 passes of the committed points |

Acceptance: values bit-identical; compiled = live; warnings 0; strict passes; higher-level on the proposed compiler
against released on the reference compiler at most 1.15x. Any compiler refusal, pandas fallback, crash or ratio above
1.15: stop the model and keep a minimal reproduction; the model text is not tuned to pass.
