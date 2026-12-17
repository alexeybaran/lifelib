# Julia development experiments

These are development candidates for the optimization register. No timings, savings or qualification are claimed here. The script creates a private copy of the active source per variant in RUN. It does not patch the checked tree, the prepared handover controls, the primary portfolio or the archived release.

| Switch | Mode and site | Hypothesis and counter | Safeguard |
|---|---|---|---|
| handlers | Recursive, NativeCells.dense_miss and sparse_miss | Replace one handler per miss with one per report. Inspect warm allocation, elapsed time, reset cost and peak memory. | Only a generated batch policy uses these methods. Read state, typed values, exact keys and cycle detection are retained. The report resets the entire policy on failure and rethrows. Queries keep the original per-miss handlers. |
| handlers | CPU, write_step! and scheduled_report | Pay for one handler per group of up to 16 scheduled instances per tick, with one additional handler entry per ordinary failure. Compare compilation cost as well as elapsed time. | The cursor identifies the failed step. Store its exception in the original bank and propagate it to any anchored copy. Resume at the next step. Reads, delayed guards, tail bounds, fatal errors and report writes retain the original behavior. |
| sum | Both, cyclic! | Remove one zero fill and one full buffer addition per policy. Observe whether additional accesses to partial sums outweigh the removed traffic. | Use the same typed steps to accumulate every emitted field into worker-local partials, in the original policy order. Preserve the final fixed reduction. Compare every total bitwise with the materialized version. |
| both | Both | Measure the interaction of handlers and sum against stock. | Apply both sets of checks. |

The batch experiment is limited to the reviewed synchronous, pure models. It rejects explicit exception handling, callback syntax and unreviewed macros. The syntax check cannot prove the behavior of arbitrary imported code. Review any new external helper before widening this scope. The grouped worker continues to track typed months, epochs and failures even when a value has no reader.

## Replay

From the same checkout and shell as README.md, after the primary reports and independent references exist, reserve the host and stop other campaigns. Both entry points take the shared benchmark lock.

```bash
cd "$p7"
source runtime.sh
python j_experiment_test.py
python j_experiment.py --mode recursive --case myga-base --variant both --blocks 0
python j_experiment.py --mode cpu --case amount2-2 --variant handlers --blocks 0
```

A zero-block run rebuilds stock and the named variant, checks both full reports and the exact benchmark width, and requires identical revision bytes, output hashes and separate worker identities. The CPU build must have no demand methods. A fused sink is exercised by timing and its dedicated unit check. For a paired screen choose 2, 4 or 6 blocks. The portfolio size comes from manifest.py and the default worker count is one. The following full development sweep is expensive.

```bash
for case_id in myga-base myga-transfer ulsg-base S-fee base-2 amount2-2; do
  for mode in recursive cpu; do
    for workers in 1 4; do
      for variant in handlers sum both; do
        python j_experiment.py --case "$case_id" --mode "$mode" --workers "$workers" \
          --variant "$variant" --blocks 6 || exit 1
      done
    done
  done
done
```

Each invocation prints its output directory. Read attempts.jsonl for source hashes and line counts, full and portfolio receipts, wall time, process usage, cold JIT and warm allocation, and every synchronized pass. Each stage retains changes.patch and generated Julia source. The ratio is stock best warm time divided by variant best warm time within a pair. The bootstrap interval is descriptive for these development blocks. These comparisons cannot qualify a build against the independent handover control. Any candidate for promotion still requires a frozen full grid, fault and edit review, cost reconciliation and independent confirmation.
