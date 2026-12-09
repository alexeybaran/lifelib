# Independent review of the pilot package (2026-12-09)

This is a review of the pilot package for neutrality, feasibility and correctness. The reviewer did not use
the conclusions of `REVIEW2.md`. Every reference value was re-derived from live modelx, or checked
against it. The corrected files are in this directory.

**The package to publish is `launch/pilot-package/`:**
- `PILOT-BRIEF.md`
- the six addenda: julia, incumbent, rust, dotnet, codon, mojo
- `inputs/`
- `check_outputs.py`
- `README.md`

It is 19 MB in 84 files; the largest file is `inputs/dv01/cells_Valuation.bin` at 4.3 MB. It contains no
evaluation or experiment material and no machine paths.

**Not part of the package:**
- The coordinator adds `toolchains/codon/` and fills in the two Codon placeholders.
- `PILOT-UNSEEN-TASK.md` and `unseen-inputs/` stay sealed until task U.

Status: **ready to launch, once the owner decisions in section 5 are made** and Codon's placeholders are
filled in.

## 1. Findings and corrections

Severity:
- **A**: would have invalidated a result or blocked a pilot.
- **B**: unfair or ambiguous.
- **C**: clarity.

| # | Sev. | What was wrong | What changed |
|---|---|---|---|
| 1 | A | The brief and inputs pointed to `round2/...` and `/root/alm_build/...`. These are unpublished: `round2/` is untracked in the lifelib repository. | Every path is now `pilot-package/...` or a path that exists on the pushed branches (checked one by one). The launch copy contains no `/root`, `round2` or `REVIEW2` reference. |
| 2 | A | The C2 reference came from the author's Julia translation, not from modelx. Against live modelx, only 3 of 36 `cs01` values were bit-equal (up to 1.2e-9 off: a sequential sum against BLAS). | All references were regenerated from **live modelx**: C1, C2, the timing book and the evaluator's change. Each was confirmed by an independent plain-Python engine that reads only the inputs. |
| 3 | A | The timing-book reference (`expected_1050_incumbent.json`) came from one candidate's compiled model. | Replaced by `expected_twins1050.json`, computed by live modelx. |
| 4 | A | Bit-equality with the reference was required. Ports that are correct but sum in another order, or use another `pow`, would have failed. | Tolerances are now used: the asset step at `1e-6 + 1e-10·|ref|` with the solve at `1e-9·|ref|`; `liability_pv` at 1e-12 relative; dv01 and cs01 at `1e-6 + 1e-9·|ref|`. Bit-equal counts are reported as information. The asset solve does not need bit-equality: its tolerance allows the last halvings of the bisection to flip. |
| 5 | A | The scope (about 150 Cell definitions, about 660 code lines, plus the asset step, changes, deployment and tuning) was too large to finish **and** tune in 8 h on the least familiar platforms. | The scope is reduced with `reduce.py`: nine Cells are simplified (no MVA, no MGSV, no free withdrawals), leaving 101 distinct definitions and 432 code lines. All inputs and references were regenerated. The work runs in two phases: correct (target 4 h), then tuned (to 7 h 30). Task D is removed (see 13). |
| 6 | A | The incumbent addendum said the compiled asset forms (`w6alm`/`w0alm`/`w14alm`) build from the remotes. They do not: they need capture data that is in no repository, and machine paths. | Corrected. The kernels do build from fresh clones (`almcore` in 21 s, `kbookb` in 11 s, `kreal`), and the addendum now says how. |
| 7 | A | The incumbent's install list failed on a fresh machine: scipy, openpyxl and lifelib on `PYTHONPATH` were missing. | Fixed. Verified from fresh clones: full-scope build in 392 s; **reduced-scope build in 349 s**. The shipped book and the 1,050-policy book are bit-equal to the live references. |
| 8 | B | Starting material was uneven: the incumbent could use the project's tuned routes, while the others had no stated rule. | There is now one rule (brief section 3) with a table of the published partial solutions for each platform. Off limits: other pilot branches, external ports, and all other product folders until task U. |
| 9 | B | Free-threaded Python was required, but it cannot be installed from the allowed hosts. | The requirement is removed. Processes or GIL threads are allowed, and `workers_kind` is reported. |
| 10 | B | Weights did not follow NEEDS. There was no near-tie rule. The "challenger must lead by N" rule was buried. | The selection criteria are a single page (`SELECTION-CRITERIA.md`, also at the head of `PILOT-EVALUATION.md`). Each criterion is traced to NEEDS and has bands. The near-tie rule is: within 5 points use C2, C8, C3, then the machinery; within 10 points, recommend second runs. The switching-cost handicap is an explicit owner option (A, H = 10; or B, H = 0). Gates G1 to G4 apply. |
| 11 | B | Some wording signalled an expected winner (prior results quoted as expectations; the incumbent's figures used as targets). | Removed. No threshold is anchored on any candidate's figures; speed is scored relative to the best prototype with `f(r) = 5·max(0, 1 − log2(r)/4)`. Prior tuning is reported as information only. |
| 12 | B | The tuning rules were not stated, and the floating-point flag rules differed between addenda (some banned FMA, some did not mention it). | Fair and unfair tuning are now defined (brief section 7). One flag rule applies everywhere: no fast-math; FMA contraction is allowed if every output still passes, and must be stated. The relationship style is kept; a sequential variant is scored separately. |
| 13 | B | Task D (reproducibility) and its criterion. | Removed at the owner's instruction (NEEDS updated). Its 7 points were redistributed, and the old and new weights are shown in the criteria. One condition is kept: the 1-worker and 4-worker runs must both pass (whether they are identical is reported only). "Assessed outside the pilot" notes on long-term portability are included, used only as a tie-breaker or a stated reservation. |
| 14 | B | File formats were incomplete: column-major data, the asset tables' `t + 1` column, `rowmap`/`legmap`, the definitions of `n_held` and of units by instrument index, how `refs` is assembled, and the debugging-row layout. | `inputs/README.md` was rewritten. It states every format exactly, and it was checked by two independent readers: an asset adapter and a DV01 engine that use only the README and the files. |
| 15 | B | `check_outputs.py` required bit-equality, assumed unpublished paths and did not check the timing fields. | Rewritten. It was tested on outputs built from the references (all five kinds PASS) and on a perturbed value (FAIL). |
| 16 | B | Task C1 needs `Actual.av_pp_at`, which `formulas.json` leaves out because the report never reaches it there. | A note was added to the brief and to evaluator check 7. |
| 17 | C | The Rust addendum recommended the `libm` crate for `pow`/`exp`. That crate is a software port and may not give the C library's bits, whereas `f64::powf` does. | Corrected. |
| 18 | C | The brief's count ("about 90 Cells per Space") was wrong. | Now 61 / 85 / 6, with 101 distinct definitions. |
| 19 | — | New: .NET, Codon and Mojo addenda (installs verified where possible, see section 2), and task U (the unseen model, sealed). The python-jit candidate was dropped (no addendum written). | |

## 2. Checks run and outcomes

| Check | Outcome |
|---|---|
| Asset step reproduced from the pilot inputs alone (independent adapter running `w6ref.py`) | 5 trials: months, units and `ref_inst` bit-equal; the 40-step bisection trace and the answer bit-equal; no row outside the pack |
| Reduced DV01 inputs read by an independent plain-Python engine (no modelx) | 546 `liability_pv`, 36 dv01 and 36 cs01 all bit-equal to live modelx; all debugging values equal |
| Live-modelx references against the neutral engine | C1: 36/36 dv01 and 36/36 cs01 bit-equal. C2: 36/36 and 36/36. Evaluator change: 36/36 and 36/36. Timing book: 36/36 dv01; cs01 27/36 bit-equal, the rest within 1.5e-8 (a BLAS dot product) |
| `check_outputs.py` | PASS on outputs built from the references for all five kinds, from the launch layout; FAIL on a perturbed dv01 |
| Incumbent from fresh clones | Full build 392 s; reduced build 349 s; shipped and 1,050-policy reports bit-equal to live; kernels `almcore` 21 s and `kbookb` 11 s |
| Rust | `rustup-init` from `static.rust-lang.org` with sha256: 1.100.1 in about 7 s, 620 MB. `f64::powf` gives the same bits as libm |
| .NET | SDK 10.0.405 tarball with SHA-512 from `releases.json`, 6.3 s. Console build and run 3 s; F# works; self-contained 80 MB; NativeAOT 1.3 MB. `Math.Pow` gives the same bits as libm |
| Mojo | `pip install mojo==1.2.0`, about 5 s, 685 MB. `mojo build` takes 1 s. Its `**` and `exp` differ from CPython by about 1,500 to 1,800 ulp; `external_call["pow"]` gives identical bits. The executable needs three `.so` files from the venv (stated for task E) |
| Julia | `versions.json` lists 1.13.4 with sha256, and the host is reachable (not re-installed here) |
| Unseen model (ULSG_US_SEC) inputs | An independent engine reproduces 102,195 of 102,195 results and 74,712 of 74,712 debugging values bit for bit, in 0.3 s. `check_unseen.py` passes on the references and fails on a perturbed value. The timing-book totals were recomputed independently and are identical |
| Hosts | Reachable: `julialang-s3.julialang.org`, `static.rust-lang.org`, `builds.dotnet.microsoft.com`, `pypi.org`, `docs.modular.com`, `downloads.python.org`. Refused: `github.com` releases, `www.python.org`, `conda.modular.com`, `dl.modular.com` |
| Feasibility samples | The Market Space hand-ported to C (6 Cells): 23,412 of 23,412 values bit-equal at the first try, in about 5 minutes. The author's port of `w6ref` to Julia took about 20 minutes. A generic `formulas.json` engine ran both models unchanged |

## 3. Not verified

- **Codon**: no toolchain here, so its version, build, dialect behaviour and `@par` are unverified. The
  addendum relies on its documentation. If the source build fails, the protocol works with five
  candidates.
- **The pilot machine's allowlist**: `static.rust-lang.org` is reachable here, probably through the
  package-manager allowance. Add it explicitly. The Rust fallback is `apt` rustc 1.97.
- **.NET**: the effect of the tiered-compilation and GC knobs on timings.
- **Mojo**: the parallel API, and `dist` under `env -i`.
- **Free-threaded Python**: the layout of `downloads.python.org` for a free-threaded build was not
  explored. Nothing requires it now.
- **Timing figures on a quiet machine**: every figure here was taken on a loaded machine.
- **Whether agents actually finish**: the estimates below are judgement, not measurement.

## 4. Size of the tasks: estimates per platform (agent wall-clock)

Basis:
- the reduced model is 101 definitions (432 code lines) across 3 Spaces with nesting;
- the asset step is about 260 lines of loops;
- verified install times (section 2);
- the hand-port samples above;
- the incumbent's verified 6-minute rebuild;
- each platform's distance from Python semantics and from memoisation.

| Task | julia | incumbent | rust | dotnet | codon | mojo |
|---|---|---|---|---|---|---|
| Set-up | 10 min | 15 min | 10 min | 10 min | 15–30 min | 10 min |
| B asset step | 30–45 | 30–60 | 45–75 | 40–60 | 25–45 | 60–90 |
| A DV01 (route + both books, 4 workers) | 60–100 | 30–50 | 100–150 | 80–120 | 70–130 | 120–180 |
| C1 change | 10–20 | 15–20 (one rebuild) | 15–25 | 15–25 | 15–25 | 20–30 |
| C2 re-run | 10–20 | 10–20 | 15–25 | 15–25 | 15–25 | 20–30 |
| E dist | 20–40 | 15–30 | 10–15 | 10–15 | 15–30 | 15–30 |
| **Phase 1 total** | **2.5–4 h** | **2–3.5 h** | **3.5–5 h** | **3–4.5 h** | **3–5 h** | **4–6 h** |
| Phase 2 tuning left (to 7 h 30) | 3.5–5 h | 4–5.5 h | 2.5–4 h | 3–4.5 h | 2.5–4.5 h | 1.5–3.5 h |
| U unseen (target 15 min) | 8–15 | 5–10 | 10–20 | 10–15 | 10–20 | 15–25 |

Task F (optional) is 15 to 30 minutes everywhere. The 4-hour Phase 1 target is likely missed by Rust,
Mojo and possibly Codon. The budget absorbs this, but they will tune less. The evaluator needs about 2 to
3 hours per prototype, including its own change (capped at 45 minutes) and five rotated timing rounds.

**Task U.** What the unseen model asks of a port beyond the main scope:
- an int status state machine, and a shadow account (`sg_pp`);
- ten timing-stage arguments and kind arguments;
- a 2-D table read;
- `raise ValueError` in 15 Cells;
- mixed int and float built-ins.

The incumbent only compiles the model, which is a real-use head start, scored as it is.

## 5. Owner decisions before launch

1. **Switching cost**: Option A (the challenger needs a 10-point lead) or Option B (no handicap, with the
   migration cost stated). If neither is ticked, both outcomes are shown.
2. **Weights**:
   - old → new: C1 20→15, C2 20→15, C3 15→12, C4 15→18, C5 10→6, C6 7→9, C7 6→10, C8 —→15,
     reproducibility 7→0;
   - confirm them, or change them **before** any prototype exists.
3. **The reduced scope** (`reduce.py`): confirm that it is representative enough.
4. **The budget**: 8 h in total with a 4 h Phase 1 target, and 15 minutes for task U. The estimates
   above put Mojo and Rust at the edge.
5. **The incumbent's head start on task U** (it only needs to compile): keep it as scored, or score C8
   for the challengers only.
6. **Mojo's `pow`**: its built-in `**` misses the C library's bits by about 1,500 ulp. This passes the
   tolerances, and the addendum points to the `external_call` route. Confirm that a tolerance-level
   difference is acceptable.
7. **Codon**: the coordinator must fill in the version and the system packages, add
   `toolchains/codon/`, and decide whether to run five candidates if Codon's build fails.
8. **Allowlist**: add `static.rust-lang.org` explicitly.
