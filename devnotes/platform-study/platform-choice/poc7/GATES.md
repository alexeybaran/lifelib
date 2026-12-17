# Qualification audit of the published development build

**All three routes remain open for review.** Each has 118 positive reports and four expected refusals. The checked reports support further testing. No route has a confirmed performance interval or a defensible weighted score.

Run from this directory in the study Python environment.

```sh
python -m unittest test_gates
python gate_audit.py --summary
python gate_audit.py
```

The two audit commands return **2** for the development snapshot, including when its internal checks pass. Exit **1** means inconsistent or unreadable evidence. Full output identifies all 90 comparisons and every primary row lacking an exact attempt match. The tool reads the saved development tables, which deliberately have blank scores and no confirmed benchmarks. It cannot issue an external review, qualify a build or change the selection.

To examine a replacement campaign for the **same checked images**, run `python gate_audit.py --campaign "$RUN" --scope full`. Use `--scope core` for W1/W4 alone. Supply the entire ordered campaign, including the attempts log and development pairs. A new image needs fresh validation and a separate build-specific evidence set. Keep diagnostic timings and modified emitters separate from this snapshot.

## Evidence by gate

| Gate | What the receipts establish | What would resolve the remaining question |
|---|---|---|
| G1 | Each route and mode has 7 ULSG positives, 5 MYGA positives plus one refusal and 47 VA positives plus one refusal. The audit checks six adjacent-ID reports against the original worker and changed book, ten typed or width probes and six publication guard records. | Replay the fault suite against each frozen candidate. Demonstrate two live sessions, an edit during a native calculation, cancellation, rollback, restore and independent stale-input injections. Publication guards cover only the saved files. |
| G2 | Primary source digests agree across modes. Seven book changes per route and mode preserve effective source while changing the input and financial output. S-restore restores the exact original input, source and report digests. | Verify original and first edited models in isolation on each final engine. Trace demand calls and scheduled execution to the same effective revision. Recheck differing artifacts below. |
| G3 | The retained core campaign at `5e39f9b6` has 22 of 432 development pairs, split P 8, C 7 and J 7. Attempt 46 ended with signal 15 in Julia VA CPU on W1. No comparison has six development blocks. The host quota covered four workers. | Freeze the new images, finish balanced development blocks and review the shortlist. Collect 1,440 fresh core pairs and 360 W8 pairs on suitable hardware. Resolve order effects and verify timed output independently. |
| G4 | The audit checks a simplification patch and three report digests per route. No savings are credited. It reports the optimization register by route, provisional ledger status and absent review packets. | Resolve material transfers on all routes, reconcile E1–E8 and independently replay builds, timings and ownership. After freeze an evaluator must prepare one unseen change per product with activating second books, outside candidate access, and log each route's 45-minute task. Public regressions cannot establish this. |

### Provenance limits

Of 366 final rows in `evidence/runs.jsonl`, 292 match an entire row in `evidence/attempts.jsonl` across 11 recorded revisions. Of the 74 unmatched rows, 12 match the initial snapshot exactly. The comparison includes diagnostics and logs. A missing exact match means the audit cannot reconstruct that final row from the attempt log alone. It does not imply a failed calculation. All 366 engine fields in the development build table are unknown.

Seven comparisons have the same source but different recorded artifact digests. P CPU differs on S-restore (`pilot`). Julia differs on S-fee-alt in both modes and on S-alt, S-restore, V-guard-year-alt and V-current-fee-alt in CPU mode (`artifact.sha256`). Rebuild the baseline once, retain that worker while switching books and record both loaded identities. For restores verify the saved image separately from source equivalence. P recursive has only the effective-source digest in the primary table. Its compiled benchmark worker is checked separately in the portfolio.

### Reading a future timing replay

The optional campaign check reproduces the seeded confirmation order, matches fresh launches against raw attempts, checks worker dimensions and digests, rejects reused run paths and keeps failed attempts visible. It recomputes H best warm time divided by F best warm time. Each complete comparison requires ten pairs in each order. The interval uses 10,000 seeded resamples of the 20 pair ratios. The unrounded lower endpoint must reach 1.0 and order review must be clear. A weakest row is reported only among complete intervals. Missing rows remain unresolved. The audit checks recorded output digests and cannot reconstruct omitted binaries or attest to the reviewer's independence.

### Subsequent interruption probe

The separate [live interruption receipts](evidence/interruption.jsonl) cover the VA resident recursive clients for all three routes. They establish cooperative cancellation after one policy, a concurrent assumption edit, rejection of a broken lag, rollback to the original revision and a complete 23 × 735 net cash flow replay. This narrows the session gap. It does not certify every batch artifact or cancellation during an individual formula.
