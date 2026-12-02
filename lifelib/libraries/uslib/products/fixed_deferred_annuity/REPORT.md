# MYGA_US_SEC in readable in-force text on the extended compiler (milestone M0, model side)

Plan: toolkit `r5/syntax-extension-plan`, `parallel/20261113/round5/syntax-extension/PLAN.md` (M0). Question: the
maintainer made MYGA fast by rewriting it in low-level syntax (his compile step `c`); does his own readable in-force
text (`c^`), converted only where the extended compiler needs it, run as fast? Nothing here changes a compiler or
tunes anything for speed.

## Answer in one table

Instructions per projection (callgrind, inside the counted region), the same ordered book for every arm: the 14
committed points of `model_point_table_sec.csv` in table order, 15 passes = 210 projections, cell `policy_cashflows()`
(the sum of `net_cf(t)` over the frame, the cell the toolkit's SEC gate counts). Values of every arm equal live modelx.

| arm | text | compiler | Ir / projection | vs arm 3 | vs arm 2 | loop µs / proj. (diag.) | peak RSS MiB | trace s | build s | export ms / proj. | live modelx ms / proj. |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1E | readable, Enum labels (`MYGA_US_SECR_E`) | extended `59e8036` | 3,290,548 | 1.407 | 1.407 | 207.8 | 120.5 | 67.6 | 91.3 | 219 | 750 |
| 1I | readable, his integer constants (`MYGA_US_SECR_I`) | extended `59e8036` | 3,307,052 | 1.414 | 1.414 | 210.3 | 120.6 | 64.7 | 97.1 | 200 | 764 |
| 2 | his `c` (`MYGA_US_SEC`) | extended `59e8036` | 2,338,308 | 1.000 | 1 | 144.0 | 122.4 | 57 | 116 | 11.2 | 379 |
| 3 | his `c` | Fast SEC `eb7fcc4` | 2,338,466 | 1 | 1.000 | 148.6 | 123.8 | 37 | 91 | (same text) | (same text) |
| 4 | his `c` | upstream `d22426f` | 10,270,358 | 4.392 | 4.392 | 1,384.5 | 625.9 | 20 | 71 | (same text) | (same text) |
| diag. 1E-A | 1E with the schedule label a member, converted at load (option A, **not shipped**) | extended `59e8036` | 2,723,349 | 1.165 | 1.165 | 158.7 | 108.0 | 66.1 | 88.5 | – | – |
| diag. 1E-S | 1E built with his full sample (second instance), **not shipped** | extended `59e8036` | 506,183,463 (14 proj.) | 216 | 216 | – | – | 64.1 | 85.8 | – | – |

`c^` itself: live modelx 760 ms, export 235 ms a projection (same harness).

Read: the readable text as converted runs **1.41x** the instructions of his low-level text on Fast SEC (wall 1.40x on
this machine). Arm 2 = arm 3: the extended compiler costs his text nothing. The gap has two causes, both table reads
keyed by **text** that the readable text keeps because `Data` is kept verbatim: (1) `surr_charge_id` returns the
schedule as text and keys the surrender charge table by it, which leaves a Python dict cache and a string key lookup
every step — 0.57 M of the 0.95 M (option A, which converts that label at load, measures 1.165x); (2) every per-step
read of a table by a per-policy text key (`sex` in `mort_rate`, `wd_schedule_id` in `wd_scheduled_pp`), the `asof` in
`scenario_rate` and the per-step row field reads cost a dictionary or binary-search lookup where his compile step
precomputes integer codes and arrays in `Data` — the remaining 0.38 M. Neither is fixed here (no compiler change, no
spelling outside the standard); both are listed as compiler gaps below.

## What is in this branch

Branch `r5/myga-sec-readable` of the lifelib fork, from `04d69db`. New files only, beside `MYGA_US_S` and
`MYGA_US_SEC` in `lifelib/libraries/uslib/products/fixed_deferred_annuity/`; no existing file changed:

| file | what |
|---|---|
| `MYGA_US_SECR_E/` | readable in-force text, labels the compiler needs as `IntEnum` members (`_data/data.pickle` binds the four classes) |
| `MYGA_US_SECR_I/` | the same text with each member spelled as the maintainer's integer constant in `c` (module References) |
| `enums_secr.py` | `AvTiming`, `PolTiming` (+ `BEF_NB`), `Kind`, `RateColumn`; 20 code lines (E only) |
| `sample_secr_e.py`, `sample_secr_i.py` | his `sample_sec.py` keyed by `point_id`, without its second instance (see the ledger); 27 code lines each (his: 54) |
| `spec_secr.py` | his `spec_sec.py`, the rate column argument named `field`; 3 code lines (his: 3) |
| `REPORT.md` | this page |

Both texts were generated from `c^` (lifelib-products `d9788b0^`, the tree `a7cefc2` froze) by a script that applies
the edits below and asserts every other cell byte-identical to `c^`; an edited cell keeps `c^`'s docstring. The model
`__init__.py` differs from `c^` in `_name` only. Projection stays keyed by `point_id`; `Data` is `c^`'s, byte for byte.

## Distance from `c^` (code lines: not blank, not comment, not docstring; cells = top-level defs)

The counting script reproduces `inventory/compile-step-measured.md` section 2.2 exactly for `c`.

| text | space | code lines | lines +/- | cells | identical to `c^` | changed | added | removed |
|---|---|---|---|---|---:|---:|---:|---:|
| his compile step `c` | Projection | 711 -> 798 (+87) | +246 / -159 | 157 -> 160 | 71 | 83 | 6 | 3 |
| his compile step `c` | Data | 378 -> 706 (+328) | +332 / -4 | 17 -> 75 | 10 | 7 | 58 | 0 |
| readable E | Projection | 711 -> 736 (+25) | +113 / -88 | 157 -> 156 | 124 | 31 | 1 | 2 |
| readable E | Data | 378 -> 378 | 0 | 17 | 17 | 0 | 0 | 0 |
| readable I | Projection | 711 -> 747 (+36) | +124 / -88 | 157 -> 156 | 124 | 31 | 1 | 2 |
| readable I | Data | 378 -> 378 | 0 | 17 | 17 | 0 | 0 | 0 |

`git diff --stat` of the model folder against `c^` (physical lines): `c` 3 files +1,771 / -401 (Data 1,065, Projection
1,058, `__init__` 49); E 3 files +132 / -128 (Projection 258, `__init__` 2, `_data/data.pickle` new); I 2 files
+154 / -128 (Projection 280, `__init__` 2). Support files: `c` adds sample 54 + spec 3 code lines; E adds sample 27 +
spec 3 + enums 20; I adds sample 27 + spec 3.

## What was converted, and why only that

`c^` was first built **unchanged** on the extended compiler (a `point_id` sample, his spec sizes). Its admission
report (`_mx_admission.json`) and read audit name every non-native site; only those were converted:

| non-native in `c^` as built | cells | conversion (rule) |
|---|---|---|
| dictionary cache: a text-label argument | `av_pp_at`, `av_at`, `pols_if_at` (timing, incl. `BEF_NB`), `pols_decr`, `claim_pp`, `claim_from_av_pp`, `claims` and `claims_over_av` (kind, `None` = all), `claims_from_av` | R2: labels -> members (E) / his constants (I) at every call and comparison |
| per-step pandas read + dict cache | `scenario_rate` (`.loc[scenario]`, list comprehension, `max`; column by name) | R3 + R4 + R5, the adjusted `MYGA_US_S` code; new per-policy `scenario_table()` on `c^`'s checked table |
| float-keyed caches on the projection path | `mva_factor_geometric`, `mva_pp_on` | the maintainer's own fix in `c`, verbatim: `mva_rate` inlines the geometric factor (with his `if current == 0.0: raise ZeroDivisionError`), `mva_pp` and `wd_mva_pp` inline `mva_pp_on`; the two cells removed (5 uses) |
| text returned, dict cache | `surr_charge_id` | **not converted** (option B, pending the coordinator: converting it needs a key level converted in `Data`, see below) |

Rules used, by cell: R2 25 (13 cells `c^` changed from S: label -> member substitution only — `av_pp_at`, `free_wd_base`,
`taxable_wd_pp`, `av_at`, `av_change`, `pols_if`, `pols_if_at`, `pols_annuitization`, `pols_death`, `pols_lapse`,
`pols_maturity`, `check_pols_roll_fwd_resid`, `result_pols`; 12 cells `c^` shares with S: the adjusted S's code
verbatim — `inv_income_pp`, `annuitization_pp`, `pols_decr`, `claim_pp`, `claim_from_av_pp`, `claims`,
`claims_over_av`, `net_cf`, `inv_income`, `check_av_roll_fwd_resid`, `result_cf`, `result_av`); R5 2 (`market_rate`,
`mva_ref_yield`); R3 + R4 + R5 1 (`scenario_rate`); R3 new cell 1 (`scenario_table`); his float-key fix 5. Not used:
his `mva_term_years` (an `int(float)` respelling, not a float key; `c^`'s `int(years)` stays).

Left as `c^` wrote it because the compiler already reads it natively: the ten label accessors (`sex()`, `mva_family()`
...; `c` leaves them text too), the fifteen `is_*` flags, per-policy `model_point()["x"]`, the table reads of
`mort_rate`, `wd_scheduled_pp`, `surr_charge_rate`, `surr_charge_age_cap_at`, `mva_factor_at` (text key levels are
accepted by prepared tables), `mva_duration_factor`, every `Data` cell.

E and I differ only in the spelling of 15 labels (I's 15 constants carry his values: `BEF_NB` 0 ... `EOM` 7, `DEATH` 0
... `ALL` 4, `MVA_REF_YIELD` 0, `MARKET_RATE` 1). `PolTiming.BEF_NB` is appended to the adjusted model's class (value
4; members carry no meaning, D31).

**In-force logic without precedent, and its spelling.** f-string refusals: only `proj_len` (per policy) and `Data` (at
load), verbatim; none in a per-step cell. `try/except`: none in MYGA. Opening state (`x(t - 1) if t > t_entry() else
x_init()`): verbatim; compiled to dense caches. Negative durations (point 14, issued 15 months on;
`duration_mth(t) // 12`, `t_entry() = max(0, -d)`): verbatim; compiled values equal live. `BEF_NB`: a new member / his
constant. `kind=None`: `Kind.ALL` / his `ALL` (R2). One error-type change: `scenario_rate` below a scenario's first
month raises `KeyError` (`asof`) where `c^` raised `ValueError` (`max` of nothing); `Data` refuses every point that
could reach it (D25a).

**The open decision (surrender charge schedule).** `Data.surr_charge_scales()` keys the table by the text
`initial`/`renewal`. Returning a member from `surr_charge_id` needs that level converted at load (R2, one line of
`Data`; option A, measured as diagnostic 1E-A: values equal, `surr_charge_id` returns `Schedule.initial` where `c^`
returns `'initial'`, and a schedule label outside the enum would raise `KeyError` at load). For variant I there is no
spelling in his text or the standard for a text -> integer level at load. Shipped: option B (verbatim). Measured cost
of B: 0.57 M instructions a projection (1.41x against 1.165x).

## Values

- Live modelx (fork modelx `f83a55a`): E and I against `c^` on the 14 committed points — the three reports, the two
  checks, and every value the reports put in the caches (620,535 values; label arguments mapped to the member or
  constant, `None` to `ALL`): 0 unequal, largest difference 0 (bit-identical). Absent: the two inlined cells only.
- Compiled: `policy_cashflows()` of every point in every pass against live, 0 mismatches, largest difference 0, warm
  pass equal to cold (all arms). `result_cf`, `result_pols`, `result_av` and the two checks, compiled E and I against
  live `c^` on all 14 points: 70 of 70 equal (rel 1e-10, abs 1e-7). Option A: live values as above except
  `surr_charge_id`'s 6,048 member-for-label values; compiled equal.
- Runtime fallback: none. Checked by wrapping every pandas indexing entry (`.loc`, `.at`, `.iloc`, `DataFrame[]`,
  `Series[]`, `Index.asof`, `get_loc`, `in` on Index and MultiIndex) after a warm pass and running the loop again:
  E 0 calls, I 0, option A 0. Positive control: the build with his full sample makes 112,937 pandas calls in 14
  projections.

## Compiler's report for arm 1 (E; I identical but for the constants)

`_mx_read_audit.json`: lowered 63, left on pandas per step **0**, per policy 43 (pandas operations per policy 35),
not reached by the sample 0. Projection reads, all lowered: `model_point()["x"]` at 49 sites (L2, row fields; per
policy, except one each in `mort_rate` and `wd_scheduled_pp`, read per step), `mort_rate` `.loc[(age, sex), "mort_rate"]` (L1),
`mva_factor_at` `.loc[k, name]` (L1, column by name), `scenario_rate` `sub.index.asof(t)` x2 (L6) and
`sub.loc[asof, col]` x2 (L3), `surr_charge_age_cap_at` (L1), `surr_charge_rate` `key not in table.index` (L7) and
`.loc[key, col]` (L1), `wd_scheduled_pp` `key in table.index` (L7) and `.loc[key, col]` (L1). Per-policy cells that run
pandas themselves: `model_point` (the row cell; readers take its fields natively) and `scenario_table` (the sub-table;
read natively when prepared). Admission: Projection caches 62 scalar, 91 dense, 3 native-numeric keys (the engine cells
`mgsv_rate_statutory`, `mgsv_rate_is_compliant`, `mva_ref_term_years`, off the projection path; `c` keeps them too), 1
dictionary (`surr_charge_id`, option B).

## Where the extra instructions are (arm 1E against arm 3, per projection)

Classification of the per-function difference (self cost; generated functions mapped to their cells):

| cause | E - arm 3 | option A - arm 3 | class |
|---|---:|---:|---|
| table reads keyed by text or searched (`PreparedTable.code_obj` -> dict lookup of a `str` key, `code_ll`, `asof_at`, per-step row field reads `object_at`/`object_field`; cells `mort_rate`, `wd_scheduled_pp`, `surr_charge_rate`, `scenario_rate`, net of `c`'s array helpers) | +528 k | +314 k | inside the syntax: a lowered read slower than his array read |
| `surr_charge_id` returns text: Python dict cache (`PyDict_SetItem`/`Contains`, `long_hash`, `PyLong_FromLong`, deallocs), string compare with `'none'` | +271 k | +14 k | a cell left on Python objects (option B) |
| zeroing the per-item caches (`memset`, 13.5% of E, 18.2% of `c`) | +21 k | -4 k | outside syntax: item size |
| powers (`pow`, memoised power) | +14 k | +14 k | code shape |
| other compiled cells and cache entries | -51 k | -50 k | code shape |
| **total** | **+952 k** | **+385 k** | |

No guard or check stands out: the per-read range checks the prepared tables do are inside the lookup functions above.
No read fell back to Python at run time. The attribution between the first two rows is approximate (shared
interpreter functions are assigned by rule); the measured difference between E and option A, +567 k, is the exact
cost of keeping the schedule label as text.

## Enum against integer constants

Measured: I retires **+16.5 k** instructions a projection more than E (+0.50%; wall 210.3 against 207.8 µs, within
noise). Where: his constants are module References, compiled as `cdef public long long` attributes of the item and
loaded at every use (`kind == self.DEATH`); members compile to C enum constants. Almost all of it is in `pols_if_at`
(+10.8 k). What each costs the text: E needs `enums_secr.py` (20 code lines), four pickled References in
`_data/data.pickle`, the product package importable wherever the model or its export is read (the classes are pickled
by module path), and the class prefix at 73 uses (`PolTiming.BEF_DECR`); I needs 15 one-line References in
`Projection` and nothing else, but its constants are ordinary mutable References (a user can assign `DEATH = 5`) and
nothing ties a constant to its family (`pols_if_at(t, DEATH)` is accepted).

**Recommendation: Enum.** It is the standard's rule (R2) and the adjusted models' spelling, closed (an unknown label
raises), typed by family, and measured no slower — slightly faster — on this compiler. The label spelling of arguments
is not where the speed is: converting a label that keys a table (option A) is worth 33x more (0.57 M against 16.5 k),
and that is where the coordinator's decision matters.

## Fairness ledger

- Refusals: every refusal of `c^` is kept with its message (`Data` byte for byte, `proj_len`). From `c`: the
  `ZeroDivisionError` guard inside the inlined geometric factor. Not carried over from `c` (his compile step added
  them, mostly to bound his caches): issue age below `issue_age_min`/above `issue_age_max` in `proj_len`, the mortality
  table's last age in `proj_len`, a scenario level before its first month in `scenario_rate`, the attained-age range
  in `mort_rate_at`, the zero `mgsv_stat_step` in `mgsv_rate_statutory`.
- Sample: his `sample_sec.py` re-keyed, **without its second instance**. With it (diagnostic 1E-S) the compiler leaves
  `mort_rate`, `wd_scheduled_pp` and `scenario_rate`'s `asof` on pandas per step ("column 'sex' is not in every
  traced frame"; "no rule recognises this form"), 216x the instructions, values still equal and only a translation
  warning to show it. Without it the ten label accessors are typed `str` from the committed points, so a book with a
  numeric `sex`, `scenario_id` or `wd_schedule_id`, or blank free labels, raises `TypeError` compiled where modelx
  returns the value (`c` handles that book).
- Spec: his sizes, which rest on his `issue_age_min` refusal; the readable text does not refuse an issue age below 0,
  so such a point would raise `IndexError` compiled (none in any book; not tested).
- Export and live speed: the readable export runs 200-219 ms a projection against `c`'s 11.2 ms (its per-step pandas
  reads run as pandas), live modelx 750-764 ms against 379 ms; `c^` 235 and 760 ms.
- Trace and build: readable 65-68 s trace, 91-97 s build; `c` 57/116 s (extended), 37/91 s (Fast SEC), 20/71 s
  (upstream). Builds ran beside other jobs at times: indicative.
- Books outside the sample: not tested (committed points only, repeated).
- Nothing `c^` checks is dropped by the readable text.

## Compiler gaps seen (listed, not fixed)

1. A read keyed by a text label fixed per item (`sex`, `wd_schedule_id`, and the schedule under option B) looks the
   label's code up in a Python dict on every per-step read; the key is not hoisted per item. Largest single cause.
2. A per-step cell returning text gets a Python dictionary cache (`surr_charge_id`).
3. `Index.asof` per step is a binary search per call (43 k a projection) against his direct array index.
4. Sample-driven typing is silent: a second traced frame with other column dtypes turns lowered per-step reads into
   pandas with only a warning (216x); no strict switch was used or available by default.
5. Integer-constant References compile to item attributes loaded per use, not constants (0.5%).
6. Per-step row field reads (`model_point()["sex"]` inside `mort_rate`) re-read the held row each step (~24 k).

## Pins, machine, method, repeatability

- Model texts: `c^` = lifelib-products `d9788b0c5b92bf7859bcd610518b3a34cd143120^`; `c` = `d9788b0` (identical to
  this fork's `MYGA_US_SEC` at `04d69db`, checked by hash); adjusted `MYGA_US_S` = fork `04d69db`; conversion rules =
  toolkit `r3/handover-review` `round3/convert/CONVERSION_STANDARD.md`.
- Compilers: extended `59e8036531bc870cb4cc61c45a66ac11df06ccd8` + modelx fork `f83a55a0ca3b7f15896184234f2b8fd06a1da215`;
  Fast SEC `eb7fcc41fcf07e94938d06e9433dc0bc42b3e4df` + upstream modelx `fec516d`; upstream compiler `d22426f` +
  upstream modelx `fec516d`. Live modelx for value checks: fork `f83a55a`.
- Machine: cloud container, Intel Xeon @ 2.30 GHz, 4 cores, 16 GB; free-threaded CPython 3.14.6 (GIL off, checked),
  Cython 3.3.1, pandas 3.1.1, numpy 2.5.4 (toolkit `r4/gate` `gate.sh setup` pins), gcc, valgrind 3.22; `-O3` on every
  compile line.
- Runtime path measured: the compiled package imported from its build folder (`<model>_nomx_cy`, extension modules
  checked loaded), Projection items created, `policy_cashflows()` read and the item deleted, per projection; gc frozen
  and disabled around the pass.
- Method: toolkit `r4/gate` `RUN.md`, "How each measurement is made" (`*_SEC`): stage (adds `policy_cashflows`),
  export, translate with the sample and spec, the `# cython: infer_types=True, cpow=True` line, compile; callgrind
  counting only inside the probe frame `w010_region` on the warm second pass; `PYTHONHASHSEED=0`, one thread per numeric
  library. Arms 2-4 ran through `gate.sh sec MYGA_US_SEC` itself; arm 1 through the same steps keyed by `point_id`.
  Peak RSS: `ru_maxrss` of a plain run of the same 210-projection loop. Loop µs: best of 5 timed passes after a warm
  pass (diagnostic only; the acceptance wall-time runs are elsewhere). Export and live: best of 2 passes after a
  warm pass over the 14 points.
- Repeatability: a second count of arm 1I gave 694,485,948 against 694,480,991 Ir (0.0007%); arms 2 and 3 agree to
  0.007% though built by different compilers. Wall times on this shared cloud machine varied up to ~1.8x between
  passes (arm 3's first passes); only the best is reported.
- Against the stored figures (`inventory/adjusted-models.md` section 6): `c` 2.34 M Ir here against 2.10-2.13 M
  hardware instructions stored (different book and counter); upstream 4.4x Fast SEC here (instructions) against 5.6x
  stored (µs). The loop µs here (149 on Fast SEC) is about 3x below the stored 459 µs Direct, a different route and
  machine; the gate's own `total-direct` route on this machine (items kept, 7,866 policies) gives 614 µs, in line.

## Appendix: per-function profiles (top 25, self cost, Ir per projection)

Generated functions are named by the cell they implement (`formula:` the body, `cache:` the cache entry). Same book and region as above.

**Arm 1E — MYGA_US_SECR_E, extended compiler** — total 691,015,153 Ir, 3,290,548 per projection (210 projections)

| Ir/projection | share | function (generated names mapped to cells) |
|---:|---:|---|
| 444,797 | 13.5% | `libc:memset` |
| 235,466 | 7.2% | `???:_Py_dict_lookup_threadsafe` |
| 172,362 | 5.2% | `cache:claims` |
| 119,411 | 3.6% | `formula:pols_decr` |
| 106,458 | 3.2% | `formula:pols_if_at` |
| 106,201 | 3.2% | `formula:net_cf` |
| 99,921 | 3.0% | `formula:surr_charge_rate` |
| 94,587 | 2.9% | `formula:scenario_rate` |
| 92,478 | 2.8% | `cache:pols_if_at` |
| 74,098 | 2.3% | `formula:claim_pp` |
| 73,587 | 2.2% | `_mx_helper_1909a844e2a2_13PreparedTable_code_obj` |
| 69,546 | 2.1% | `???:PyDict_SetItem` |
| 67,141 | 2.0% | `e_pow.c:__ieee754_pow_fma` |
| 61,422 | 1.9% | `formula:mort_rate` |
| 55,952 | 1.7% | `???:PyDict_GetItemWithError` |
| 51,128 | 1.6% | `formula:mva_rate` |
| 48,793 | 1.5% | `formula:wd_mva_pp` |
| 47,197 | 1.4% | `formula:wd_scheduled_pp` |
| 47,192 | 1.4% | `formula:mva_term` |
| 46,834 | 1.4% | `formula:mgsv_pp` |
| 45,433 | 1.4% | `_mx_helper_1909a844e2a2_13PreparedTable_code_ll` |
| 42,785 | 1.3% | `_mx_helper_1909a844e2a2_asof_at` |
| 40,384 | 1.2% | `formula:lapse_dyn_market` |
| 38,379 | 1.2% | `formula:av_pp_at` |
| 38,023 | 1.2% | `formula:av_pp` |

**Arm 1I — MYGA_US_SECR_I, extended compiler** — total 694,480,991 Ir, 3,307,052 per projection (210 projections)

| Ir/projection | share | function (generated names mapped to cells) |
|---:|---:|---|
| 444,885 | 13.5% | `libc:memset` |
| 235,466 | 7.1% | `???:_Py_dict_lookup_threadsafe` |
| 172,362 | 5.2% | `cache:claims` |
| 122,003 | 3.7% | `formula:pols_decr` |
| 110,354 | 3.3% | `formula:pols_if_at` |
| 106,201 | 3.2% | `formula:net_cf` |
| 99,921 | 3.0% | `formula:surr_charge_rate` |
| 99,392 | 3.0% | `cache:pols_if_at` |
| 96,015 | 2.9% | `formula:scenario_rate` |
| 74,523 | 2.3% | `formula:claim_pp` |
| 73,587 | 2.2% | `_mx_helper_1909a844e2a2_13PreparedTable_code_obj` |
| 69,546 | 2.1% | `???:PyDict_SetItem` |
| 67,141 | 2.0% | `e_pow.c:__ieee754_pow_fma` |
| 61,422 | 1.9% | `formula:mort_rate` |
| 55,952 | 1.7% | `???:PyDict_GetItemWithError` |
| 52,661 | 1.6% | `formula:mva_rate` |
| 48,793 | 1.5% | `formula:wd_mva_pp` |
| 47,197 | 1.4% | `formula:wd_scheduled_pp` |
| 47,192 | 1.4% | `formula:mva_term` |
| 46,834 | 1.4% | `formula:mgsv_pp` |
| 45,433 | 1.4% | `_mx_helper_1909a844e2a2_13PreparedTable_code_ll` |
| 42,785 | 1.3% | `_mx_helper_1909a844e2a2_asof_at` |
| 41,549 | 1.3% | `formula:lapse_dyn_market` |
| 38,023 | 1.1% | `formula:av_pp` |
| 37,945 | 1.1% | `formula:av_pp_at` |

**Arm 2 — c, extended compiler** — total 491,044,631 Ir, 2,338,308 per projection (210 projections)

| Ir/projection | share | function (generated names mapped to cells) |
|---:|---:|---|
| 425,542 | 18.2% | `libc:memset` |
| 172,362 | 7.4% | `cache:claims` |
| 117,250 | 5.0% | `formula:pols_decr` |
| 114,417 | 4.9% | `formula:scenario_rate` |
| 110,353 | 4.7% | `formula:pols_if_at` |
| 107,513 | 4.6% | `formula:net_cf` |
| 99,392 | 4.3% | `cache:pols_if_at` |
| 87,584 | 3.7% | `formula:surr_charge_rate` |
| 75,005 | 3.2% | `formula:claim_pp` |
| 54,787 | 2.3% | `e_pow.c:__ieee754_pow_fma` |
| 52,984 | 2.3% | `formula:mva_rate` |
| 49,650 | 2.1% | `formula:wd_mva_pp` |
| 48,583 | 2.1% | `formula:mgsv_pp` |
| 43,272 | 1.9% | `formula:lapse_dyn_market` |
| 40,969 | 1.8% | `_mx_sys__mx_memo_pow` |
| 38,404 | 1.6% | `formula:av_pp` |
| 38,043 | 1.6% | `formula:credit_rate` |
| 37,948 | 1.6% | `formula:av_pp_at` |
| 37,162 | 1.6% | `formula:mva_term` |
| 34,223 | 1.5% | `formula:lapse_rate` |
| 31,589 | 1.4% | `cache:av_pp_at` |
| 28,193 | 1.2% | `formula:mva_pp` |
| 27,192 | 1.2% | `formula:mva_term_years` |
| 26,508 | 1.1% | `formula:free_wd_avail` |
| 26,352 | 1.1% | `formula:lapse_dyn_rate` |

**Arm 3 — c, Fast SEC** — total 491,077,961 Ir, 2,338,466 per projection (210 projections)

| Ir/projection | share | function (generated names mapped to cells) |
|---:|---:|---|
| 425,542 | 18.2% | `libc:memset` |
| 172,362 | 7.4% | `cache:claims` |
| 117,250 | 5.0% | `formula:pols_decr` |
| 114,417 | 4.9% | `formula:scenario_rate` |
| 110,353 | 4.7% | `formula:pols_if_at` |
| 107,513 | 4.6% | `formula:net_cf` |
| 99,392 | 4.3% | `cache:pols_if_at` |
| 87,888 | 3.8% | `formula:surr_charge_rate` |
| 75,005 | 3.2% | `formula:claim_pp` |
| 54,787 | 2.3% | `e_pow.c:__ieee754_pow_fma` |
| 52,984 | 2.3% | `formula:mva_rate` |
| 49,650 | 2.1% | `formula:wd_mva_pp` |
| 48,583 | 2.1% | `formula:mgsv_pp` |
| 43,272 | 1.9% | `formula:lapse_dyn_market` |
| 40,969 | 1.8% | `_mx_sys__mx_memo_pow` |
| 38,404 | 1.6% | `formula:av_pp` |
| 38,043 | 1.6% | `formula:credit_rate` |
| 37,948 | 1.6% | `formula:av_pp_at` |
| 37,162 | 1.6% | `formula:mva_term` |
| 34,223 | 1.5% | `formula:lapse_rate` |
| 31,589 | 1.4% | `cache:av_pp_at` |
| 28,193 | 1.2% | `formula:mva_pp` |
| 27,192 | 1.2% | `formula:mva_term_years` |
| 26,508 | 1.1% | `formula:free_wd_avail` |
| 26,352 | 1.1% | `formula:lapse_dyn_rate` |

**Arm 4 — c, upstream compiler** — total 2,156,775,102 Ir, 10,270,358 per projection (210 projections)

| Ir/projection | share | function (generated names mapped to cells) |
|---:|---:|---|
| 2,517,067 | 24.5% | `libc:memset` |
| 1,250,996 | 12.2% | `???:PyErr_Occurred` |
| 425,548 | 4.1% | `_mx_classes_13_c_Projection_is_active` |
| 277,999 | 2.7% | `???:0x0000000004bfd2c0` |
| 199,292 | 1.9% | `e_pow.c:__ieee754_pow_fma` |
| 193,384 | 1.9% | `_mx_classes_13_c_Projection_duration_mth` |
| 143,471 | 1.4% | `_mx_classes_13_c_Projection_pols_if_at` |
| 142,091 | 1.4% | `_mx_classes_7_c_Data_scenario_first_mths` |
| 122,302 | 1.2% | `_mx_classes_13_c_Projection__f_pols_if_at` |
| 105,428 | 1.0% | `_mx_classes_13_c_Projection_av_pp` |
| 101,772 | 1.0% | `_mx_classes_13_c_Projection_claims` |
| 98,595 | 1.0% | `_mx_classes_13_c_Projection_guar_period` |
| 91,811 | 0.9% | `_mx_classes_13_c_Projection__f_claims` |
| 85,288 | 0.8% | `_mx_classes_13_c_Projection_wd_pp` |
| 81,417 | 0.8% | `_mx_classes_13_c_Projection_claim_pp` |
| 81,417 | 0.8% | `_mx_classes_13_c_Projection_pols_decr` |
| 80,352 | 0.8% | `_mx_classes_7_c_Data_market_rate_array` |
| 78,785 | 0.8% | `_mx_classes_13_c_Projection__f_scenario_rate` |
| 78,674 | 0.8% | `_mx_classes_13_c_Projection_t_entry` |
| 75,446 | 0.7% | `_mx_classes_13_c_Projection_gp_index` |
| 71,621 | 0.7% | `_mx_classes_13_c_Projection_policy_year` |
| 69,261 | 0.7% | `_mx_classes_13_c_Projection_surr_charge_rate` |
| 68,169 | 0.7% | `_mx_classes_7_c_Data_surr_charge_array` |
| 68,169 | 0.7% | `_mx_classes_7_c_Data_surr_charge_last_years` |
| 61,739 | 0.6% | `_mx_classes_7_c_Data_mva_ref_yield_array` |

**Diagnostic 1E-A — E with the schedule label converted at load (option A, not shipped)** — total 571,903,221 Ir, 2,723,349 per projection (210 projections)

| Ir/projection | share | function (generated names mapped to cells) |
|---:|---:|---|
| 420,262 | 15.4% | `libc:memset` |
| 172,362 | 6.3% | `cache:claims` |
| 119,411 | 4.4% | `formula:pols_decr` |
| 106,458 | 3.9% | `formula:pols_if_at` |
| 106,201 | 3.9% | `formula:net_cf` |
| 99,233 | 3.6% | `???:_Py_dict_lookup_threadsafe` |
| 94,587 | 3.5% | `formula:scenario_rate` |
| 92,478 | 3.4% | `cache:pols_if_at` |
| 83,059 | 3.0% | `formula:surr_charge_rate` |
| 74,098 | 2.7% | `formula:claim_pp` |
| 67,141 | 2.5% | `e_pow.c:__ieee754_pow_fma` |
| 61,422 | 2.3% | `formula:mort_rate` |
| 56,428 | 2.1% | `_mx_helper_1909a844e2a2_13PreparedTable_code_ll` |
| 51,128 | 1.9% | `formula:mva_rate` |
| 48,793 | 1.8% | `formula:wd_mva_pp` |
| 47,628 | 1.7% | `formula:wd_scheduled_pp` |
| 47,192 | 1.7% | `formula:mva_term` |
| 46,834 | 1.7% | `formula:mgsv_pp` |
| 42,785 | 1.6% | `_mx_helper_1909a844e2a2_asof_at` |
| 40,384 | 1.5% | `formula:lapse_dyn_market` |
| 39,869 | 1.5% | `_mx_helper_1909a844e2a2_13PreparedTable_code_obj` |
| 38,379 | 1.4% | `formula:av_pp_at` |
| 38,023 | 1.4% | `formula:av_pp` |
| 34,224 | 1.3% | `formula:lapse_rate` |
| 31,112 | 1.1% | `formula:credit_rate` |
