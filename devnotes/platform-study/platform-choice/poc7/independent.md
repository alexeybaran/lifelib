# Independent development audit

Run these commands from the PoC 7 directory in a checkout with the published development snapshot. The audit imports no trial, scoring or worker modules. The first two commands use Python 3.12 and the standard library. The binary replay also needs NumPy.

```bash
python independent_audit.py
python -m unittest independent_test
python independent_audit.py --raw "$RUN" --all-reports
python independent_audit.py --raw "$RUN" --all-reports --campaign "$RUN" \
    --commit 5e39f9b6b14b9022fea3fc3dd25dd6ae01a73cee > "$RUN/independent.json"
```

The example commit identifies the original W1/W4 campaign. For a fresh campaign supply its frozen code revision and point `--snapshot` at the matching snapshot directory. A receipt-only timing audit can omit `--raw`. Use a consistent snapshot of both timing files between pairs. A missing file, altered receipt, unexpected slot, overlap or changed artifact fails with exit 1. An incomplete timing prefix or recorded failed attempt returns 2, preserving the observations for review. Exit 0 applies only to the requested audit. The default timing scope covers 432 pairs. Use `--scope full` for one complete 540-pair campaign including W8. Separate campaigns and filtered runs cannot be spliced into a balanced sequence.

The auditor reconstructs the development grids from an independent case and schema inventory, checks both source modes, refusal causes, scheduled demand evidence, control identities, empty scores and the distinction between development and confirmation. It requires the complete primary and portfolio tables. With raw reports it rehashes the original logs and artifacts and checks exact integer fields, FP64 values, reference zeros and ULSG state decisions. By default this covers all three products, the VA fee regressions, changed books and both negatives on every route in both modes. Use `--all-reports` for every primary slot.

For each timing pair it joins each side back to the shipped receipt, the attempt ledger and a unique scratch output. It rechecks worker counts, policy counts, launch order, pass selection and CPU capacity. With raw outputs it recomputes cyclic aggregates and their per-policy tolerance sums. It reports stricter aggregate deviations separately. The JSON includes best-pass, first-pass and median-pass H/F ratios, six-block medians and the comparison nearest the floor. A development median cannot qualify a build.

This is an automated audit of saved evidence. Its numerical replay uses the existing independent gold files and cannot detect a common error in those sources. Workers with one saved output rely on their in-process equality checks for the other passes. The log checks identify stale or inconsistent receipts and do not authenticate their creator. Human review, a fresh rebuild, blind edits, independent cost review and confirmation remain separate requirements.

## Published replay

The last command produced independent.json at the frozen revision. All 354 positive reports and 12 intended rejections were checked against raw files. The audit linked 72 portfolio receipts and 22 complete development pairs to their exact shipped artifacts. None of those pairs had a strict aggregate deviation. Attempt 46 stopped with signal 15 during the Julia VA base loop at W1. Its successful control and interrupted candidate are retained as an incomplete pair. The JSON binds both input ledgers and the failure message by SHA256. The campaign has no complete six-block workload. The audit therefore returned 2 and left the nearest-floor field empty.
