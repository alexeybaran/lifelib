# Task M (standalone MYGA_US_SEC): notes for the coordinator

Message: `PILOT-MYGA-TASK.md`. Inputs to publish as `pilot-package/myga-inputs/`: `round2/myga-inputs/`
(3.3 MB, with `check_myga.py` inside). Generator and verifier: `round2/myga/`.

## How the inputs were made (2026-12-09, live modelx)

1. `sec/dump_model.py` on `lifelib/libraries/uslib/products/fixed_deferred_annuity/MYGA_US_SEC`
   (`/root/.venv-alm/bin/python`, lifelib fork on `PYTHONPATH`; dump in `/root/alm_build/pilot-myga/DUMP`):
   14 points, 6,063 policy-months, 529,009 cached scalar Cell values.
2. `myga/make_myga_inputs.py DUMP myga-inputs` (adapted from `unseen/make_unseen_inputs.py`): same file
   set and formats as `unseen-inputs/`. Differences: 16 quantities (see below), some of them a Cell with a
   kind argument, given in a new `results.json` field `calls`; `refs.json` filtered to the References the
   kept formulas read; debugging values for one policy (idx 4: `net_of_charges` MGSV convention,
   interest-only free withdrawals, `min_sc_interest` MVA cap, charged withdrawal schedule).
   `README.md` written by hand; `check_myga.py` = `check_unseen.py` with names and sizes changed only.
- Formulas: 127 Cells (closure of the Cells the live run evaluated; `result_*`, `check_*`, text Cells
  left out). 56 data items (40 per-policy arrays [14], tables, scalars), 50 References.
- Quantities: `pols_if, premiums, withdrawals, claims_death/lapse/annuitization/maturity` (=
  `claims(t, KIND)`), `commissions, expenses, premium_taxes, net_cf, av_pp, mgsv_pp, mva_pp,
  surr_value_pp, pols_lapse`: the cash flows of `result_cf`, the account value, MGSV, MVA and surrender
  value, and the decrements. `lapse_rate` was dropped: live modelx never evaluates it before issue for
  policy 13 (issued at t = 15), so it has no reference there. `premium_taxes` is 0.0 throughout (the
  shipped rate is 0). T = 495; `proj_len` 480 x7, 468, 450, 450, 420, 419, 1, 495.

## Verification (done)

- `myga/eval_myga.py myga-inputs` (plain Python, `python3 -I`, reads only the neutral files; data read
  with the `array` module and indexed column-major by hand; each Cell exec'd from `formulas.json` and
  memoised per policy): results 110,880 of 110,880 bit-equal; timing-book totals (11,200 policies, summed
  in index order in pure Python) 7,920 of 7,920 bit-equal; debugging values 43,177 of 43,177 bit-equal.
  6 s.
- `check_myga.py`: PASS on the references (shipped and timing, all bit-equal); FAIL on one value
  perturbed by 1e-9 relative (`av_pp`, shipped) and on one total perturbed by 1e-3 (timing); PASS on a
  1e-12 perturbation (within tolerance, not bit-equal); MISSING and wrong-size cases reported.

## Timing-book size: 11,200 policies (800 x the 14 shipped)

Measured on live modelx (fresh model per run, the result quantities for t = 0 .. proj_len − 1 of every
shipped policy, best of 3, `myga/timeit_live.py`): MYGA 440.8 ms and 37,152 cached
Cell values per policy; ULSG (task U) 539.2 ms and 47,207 per policy. Equal work to task U's 9,000
policies is 11,009 MYGA policies by time and 11,437 by Cell values; 11,200 (a multiple of 14) is within
2% of both: 4.16e8 Cell values (task U: 4.25e8), 4,937 s of live modelx (task U: 4,853 s). The ratio is
measured on the interpreter only; compiled ports may differ by some percent (MYGA has more `**`).

## Constructs new relative to the reduced DV01 subset (task A)

No new statement kind (the subset already had `raise ValueError`/`ZeroDivisionError` with f-strings,
`min`/`max`, `int()`/`bool()`/`float()`, `%`, `//`, 2-D data subscripts, `**` with a variable exponent,
`(t, kind)` and `(t, timing)` Cells; it had a `for` loop that MYGA's kept Cells lack). New in use:
- **Cells keyed by policy year** `free_wd_base(y)`, `free_wd_allow(y)`, called at `policy_year(t)`, that
  read month-keyed Cells at computed, non-adjacent months (`av_pp_at(12*(y-1) - duration_mth_init(),
  BEF_WD)`, `interest_credited_pp(start - 13)`, `interest_credited_pp(start - 1)`), with guards that fall
  back to `*_init` values before `t_entry()`.
- **`scenario_rate(t, name)`**: a Cell with an int-code argument that reads 2-D data tables
  (`market_rate_array()[s, min(t, scenario_last_mth())]`, `mva_ref_yield_array()`) in place of the
  `Market` Space, with an f-string `raise`; `mva_ref_yield_locked(t)` reads it at the guarantee period's
  start month.
- **Table interpolation** `mva_duration_factor`: `mva_factor_array()[lower, column]`, linear in years.
- **More coupled state chains** beside `av_pp`: `mgsv_pp`, `prem_accum_gmir_pp`, `interest_credited_pp`,
  `free_wd_avail` (through `wd_free_pp(t - 1)`), and `mva_pp` capped by nested `max`/`min` under five cap
  rules selected by int64 flag arrays (`bool(data.is_cap_*()[idx])`); three MVA families, one with
  `(locked / current) ** mva_term(t)`.
- **Outputs** include Cells with a kind argument (`claims(t, DEATH)`, ...), named in `results.json`
  `calls`.
These are the cells `reduce.py` replaced or that its replacements cut off (50 Cells not in the DV01
subset, 15 with a different body).

## Time task M needs, per platform (estimates, not measured)

| Platform | Estimate | Why |
|---|---|---|
| incumbent (modelx + modelx-cython) | 10-20 min | The repository already compiles exactly this model (`spec_sec.py`, `sample_sec.py`, `tools/build_sec_cy.py`, about 2 min to build); work is the runner, output layout and timing. Plain modelx alone would need about 80 min per timing-book run on 1 worker |
| julia | 15-30 min | A single-Space translator exists in the starting material (`review-experiments/sec/py2jl.py`); task A's route adds the loader |
| codon | 15-30 min | Formulas are nearly Python as written; typing of int/float/bool Cells and the f-string raises are the work |
| rust, dotnet | 25-45 min | Their task A generators must handle the year-keyed Cells, the int-code argument, the extra data tables and the new output spec |
| mojo | 30-45 min, may not finish | Least mature route; the same generator gaps as Rust/.NET |

## Unverified or for the coordinator to decide

- The per-platform estimates above.
- The 11,200 size is matched on live modelx only (see above).
- `PILOT-UNSEEN-TASK.md` (not changed) says to send task U when an agent reports its main tasks finished
  or at 8 h 00; with task M it should follow "main tasks and task M finished". `PILOT-MYGA-TASK.md`'s
  coordinator header proposes: send task U on that report, or when the agent's 45-minute task M allowance
  runs out, or at 8 h 45, whichever is first. `PILOT-EVALUATION.md` (not changed) has no task M step: the
  evaluator should run `./run.sh myga` on `shipped` and `timing11200` (1 and 4 threads) and `check_myga.py`.
- The incumbent may read the model's own tables (`model_point_table_sec.csv`, ...) instead of `MINPUTS`;
  they hold the same values. Decide whether that counts as "the inputs" (it did for task A, if accepted
  there).
