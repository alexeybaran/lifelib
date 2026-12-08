# Milestone II: experiment record

Purpose: a self-contained record from which someone new can pick the milestone up at any point.
Plan: `../../PLAN-M2.md`. Final deliverable: `../../decisions/M2-architecture.md`.

## Where things are

| File or folder | What it holds | Who writes it |
|---|---|---|
| `STATUS.md` | every work item: owner, state, result in one line, link | orchestrator, after each hand-back |
| `HANDOVER.md` | what is done, what is running, what is next, how to resume; where builds, captures and branches live | orchestrator, kept current |
| `LEARNINGS.md` | numbered findings, each with its evidence and the choice it bears on | orchestrator, from reviewed results only |
| `REVIEWS.md` | for each hand-back: what was checked, what was accepted, corrections sent | orchestrator |
| `p0/`, `x01/` … `x16/`, `pc1/` … | one folder per experiment: `RECORD.md` (template below), scripts, raw results | the worker |
| `TEMPLATE-RECORD.md` | the layout every `RECORD.md` follows | — |

## Rules for experiment folders

1. `RECORD.md` first states the question and the pass condition, copied from the plan, before any result.
2. Raw results (json, csv, logs) are committed before the finding is written. Large files stay outside the repository; the record gives their path, size and how to regenerate them.
3. Every number in a record names the file it came from. Every statement is marked verified (ran or read) or inferred.
4. A record ends with: result against the pass condition; what it means for which choice; what was not done; how to reproduce (exact commands, environment, commit).
5. Failed and abandoned attempts are recorded, not deleted.
6. Workers commit after each step on their own branch; the orchestrator reviews, sends corrections, merges and pushes.
