# Milestone II: handover note (kept current)

Last updated: 2026-12-09 (plan version 9; worker C done and reviewed; A3 running F8, F9, F6, F7, F5; S1 started). Earlier note: 2026-12-08, P0 worker A reviewed and merged; P1 worker A started; P0 worker B reviewed and merged; P1 worker C (optimiser, cloud session) started.

## State
- Plan v7 approved by the owner to proceed (`../../PLAN-M2.md`). Four plan critiques are in `../../reviews/CRITIQUE-M2-plan*.md`.
- P0 worker A done and merged: `p0/PRIOR-EVIDENCE.md`, `p0/X1-SPEC.md` (the build specification for the step harness), `p0/RECORD.md` (capture; data at `/root/alm_build/m2/capture`, 842 MB, regenerate with `p0/capture/capture.py`).
- P0 worker B done and merged: `p0/platform/REPORT.md`, records `pc1/`, `pc2/`, `pc5/`. Platform code on branch `alm/m2-platform` of modelx (worktree `/home/user/alm_build/m2-modelx`) and modelx-cython (`/home/user/alm_build/m2-mxcy`), also pushed to `claude/lifelib-asset-alm-library-s3l80l` in each fork.
- P1 worker A2 done and merged: step harness in `devnotes/alm/m2/`; records `p1/x01` (loop placement, A2w, native calls), `x02`, `x17` (valuation, instrument universe, candidate sets), `x03`, `x06` (fixed proportions; the plan's X10), `x15` (checkpoint/restart; the plan's X6). Extra captures at `/root/alm_build/m2/capture`.
- Next on this machine: reconcile in-loop kernel time with the bare floor; the kernel entry for native calls; other paths; then P2 (reference assemblies).
- P1 worker C (optimiser and solver: X16, X4, X10, X12) runs in a separate cloud session and pushes to this branch under `experiments/m2/p1/x16, x04, x10, x12` and `devnotes/alm/m2opt/`.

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
