# Milestone II: handover note (kept current)

Last updated: 2026-12-08, P0 worker A reviewed and merged; P1 worker A started; P0 worker B still running.

## State
- Plan v7 approved by the owner to proceed (`../../PLAN-M2.md`). Four plan critiques are in `../../reviews/CRITIQUE-M2-plan*.md`.
- P0 worker A done and merged: `p0/PRIOR-EVIDENCE.md`, `p0/X1-SPEC.md` (the build specification for the step harness), `p0/RECORD.md` (capture; data at `/root/alm_build/m2/capture`, 842 MB, regenerate with `p0/capture/capture.py`).
- P0 worker B running: platform spike PC1, PC2+PC3, PC5.
- P1 worker A running on this machine: step harness in `devnotes/alm/m2/` and experiments x01, x02, x17, x03, x06, x15 (worktree `/home/user/alm_build/m2-a2`, branch `alm/m2-a2`).
- Not started: optimiser and solver work (X16, X4, X10, X12), to go to a separate cloud session when worker B finishes.

## Where things live
| Thing | Location |
|---|---|
| Main branch of record (pushed) | `alexeybaran/lifelib`, `claude/lifelib-asset-alm-library-s3l80l` |
| Worker A worktree and branch | `/home/user/alm_build/m2-a`, `alm/m2-a` (local until merged) |
| Worker B worktree and branch | `/home/user/alm_build/m2-b`, `alm/m2-b` (local until merged) |
| Platform prototypes | modelx `/home/user/alm_build/m2-modelx`, modelx-cython `/home/user/alm_build/m2-mxcy`, both branch `alm/m2-platform` (local) |
| Milestone I build used as reference | `/root/alm_build/core1`, built from `/home/user/alm_build/integ/devnotes/alm/core`; compiler `/home/user/alm_build/review-plat1` (dbca747) |
| Captures and new builds | `/root/alm_build/m2/` (not in the repository; regenerate per the records) |
| Pythons | `/root/.venv-alm/bin/python` (3.13), `/root/.venv-alm-ft/bin/python` (free-threaded); `HOME=/root` |
| Timing lock | `/home/user/alm_build/quiet-run <command>` |

The container is ephemeral: anything not pushed is lost when it is reclaimed. Builds and captures
must be regenerated from the records.

## Next
1. Review P0 hand-backs (record in `REVIEWS.md`), send corrections, merge, push.
2. Fix the "(P0)" thresholds in the plan from worker A's budget.
3. Start P1: worker A on this machine (step harness, timing-sensitive); optimiser and solver work in a separate cloud session.

## Owner's standing instructions
Orchestrate, review workers' results and give feedback; Opus workers at high effort; at most two
at once; token economy over elapsed time; one independent review at Gate 2; no pull requests;
nothing upstream; push only to the branch above; interim results committed; no strategy tuning.
