# Milestone I — integrated prototype: results

Branch `claude/lifelib-asset-alm-library-s3l80l` at `f7f104a` (core `40c45b5`, Bermuda
`8a32052`, ABS `4195ca7`). Compiler: modelx-cython `dbca747` (branch
`claude/alm-plat1-s3l80l`), modelx at the fork base `cf0da32`. Machine: 4 cores, 15 GB,
CPython 3.13 (3.14t for the worker run). One command: `bash devnotes/alm/rerun.sh`.
Raw output of the orchestrator's cold run, 2026-12-04: `results-m1/`. A container restart
interrupted that run after section 3; section 4 (ABS) was rerun alone on the same tree.

## What runs

| | Result |
|---|---|
| Core tests | 64 library, 28 pure-Python (1 skipped), 171 model, 8 live, 8 supplier / compiled-flow: all pass |
| Live = exported = compiled (small model) | live = exported bit-equal; compiled within 9.1e-13 |
| W1 (600 months, 5,000 instruments, 1,000 policies), compiled vs exported, runs 0-4, 11, 12 | bit-equal over 600 months |
| W1 run, compiled, one core | rule 14.3 s, optimiser 13.3 s; peak 1.8 GB |
| User-written strategy (`core/examples/user_strategy.py`) | runs against the core's rule; cash identity 1.7e-17 |
| Bermuda SBA best estimate, nine paths at W1 size, optimiser inner strategy (default) | 557,935.80, binding path e (up-down); 67 trials; 118 s on 4 workers; 5.7 s per trial |
| Same, rule inner strategy | 630,252.11, binding path e; 69 trials; 111 s; 5.5 s per trial |
| ABS tests (known answers, no look-ahead, tenors, opening spread) | 63 pass, 1 skipped; 14 of 14 mutations caught |
| ABS fixture: live = exported = compiled | bit-equal |
| W1 with ABS (10 % of the book at node 0, 4.7 % after month 0), compiled vs exported, rule and optimiser | equal over 600 months |
| W1 with ABS run, one core | rule 55.8 s, optimiser 52.0 s (ABS supplier 40-43 s); peak 2.6-2.8 GB |

## Build cost (compile from a small sample, large inputs bound at load)

| Compiled package | Time | Peak memory |
|---|---|---|
| Core | 238 s | 1.0 GB |
| Bermuda | 248 s | 1.0 GB |
| ABS | 273 s | 1.1 GB |

With the previous compiler the core's package took 596 s and 4.1 GB (process tree).

## Reviews behind this

One independent review each of the compiler changes, of ABS and of the integrated branch
(`reviews/REVIEW-plat1-first.txt`, `REVIEW-abs3-first.txt`, `REVIEW-final-integrated.txt`),
plus the earlier core and Bermuda reviews. Every result-affecting finding was fixed and the fix
confirmed by the final reviewer's own reproducers or by a core test; the last one (a funding
plan selling without bid-offer cost) is closed by core `edc588b` with the reviewer's reproducer
as a test, and the Bermuda table is unchanged to every digit across that fix.

## Known limitations

1. Three compiled packages (core, Bermuda, ABS) instead of one. Remedy: a generic trial Space
   and a supplier hook in the core's build and trace sample.
2. Speed. A funding trial is 5.5-6 s; a nine-path best estimate about 2 minutes on 4 workers.
   The monthly step still runs through Python library calls per cohort. The design for
   compiled array kernels over a stacked book (`core/STRUCTURAL-DESIGN.md`; estimate 1.2-1.5 s
   per rule trial) is written and not started.
3. ABS run time: about 52 s per W1 run against about 14 s without, almost all in the
   loan-level supplier.
4. The rule's best estimate (630k) is far above the optimiser's (558k); strategies were not
   tuned (owner's direction: flexibility, not tuning).
5. Regulatory layer: Bermuda SBA best estimate only. No Solvency II example, no premium
   calibration at W1 size.

## Open minors (not result-affecting on the runs above)

- `bind` (three copies) silently skips References present in only one model; the checked
  `modelx_cython.bind` exists on the compiler branch and is not adopted.
- The core's builds under `~/alm_build/core1` are reused by folder, not by source hash.
- Bermuda `bel_table` does not check that all nine paths are present; the
  `monotonicity_verified` flag overstates (W1 runs do not use it).
- A paid-off or called tranche keeps its units until legal final (zero value; identities hold).
- Sub-scripts `core/rerun.sh` and `abs3/rerun.sh` do not return a failure status themselves;
  the top-level script gates on the core tests separately.
- Compiler: `--incremental` is unsafe (can reuse a stale module) and must not be used;
  eight smaller review findings unfixed (`devnotes/plat1/REPORT.md` in modelx-cython).
- Core and session reports list further open minors (`core/REPORT.md`, `abs3/REPORT.md`,
  `core/frameworks/bermuda/REPORT.md`).

## Not part of this milestone

Structural speed-up; Solvency II example; documentation and the proposal for fumitoh; adoption
of the compiler's first-class bind and of the modelx change (exported models raising on a
stale Reference, modelx `143ca38`); derived Spaces inheriting child Spaces.
