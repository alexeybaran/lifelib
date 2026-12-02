P-CHILD timings, run with /home/user/alm_build/quiet-run ./run_timing.sh (load at start 0.77,
mid 0.97, end 4.37 on 4 cores; the end figure is the 4-worker runs themselves).
modelx: base = 9cbd034, head = 189d731 (frozen-final). CPython 3.13 pinned to core 1 for
hotpath and overhead; free-threaded 3.14t (GIL off), unpinned, for workers.

hotpath.jsonl (r08_bench.py / r08b_bench_collect.py of the scoped-calls review; min of 7 or 15
per process, 3 processes each; seconds, median of the 3 / min of the 3):
                               base               head              head/base (median)
  cells  (100k first calls)    0.3738 / 0.3590    0.3807 / 0.3758   +1.8%
  hits   (200k cache hits)     0.2020 / 0.2005    0.2040 / 0.2008   +1.0%
  collect (2,000 items)        0.4027 / 0.3985    0.4160 / 0.4051   +3.3%
  collect_hits (1,000 x 300)   0.5749 / 0.5738    0.5936 / 0.5854   +3.3%
  Outside collect the code path is unchanged (noise). Inside a collect frame each push/pop
  walks the frame chain (owner_of), about +3% on these collect-heavy microbenchmarks.

overhead.jsonl (bench_overhead.py; 20 paths x 50 trials of 12 cached Cells calls; us per trial,
3 processes):
                 keep (child items kept)   release (del Trial[b])   nested (Trial.collect(b))
  live           114.0 / 108.8 / 108.0     120.7 / 118.4 / 116.6    154.0 / 154.6 / 147.7
  export           7.0 /   6.9 /   7.4       7.6 /   7.3 /   7.5     13.7 /  13.7 /  13.4
  So release costs ~8 us and a nested collect ~40 us (live) / ~6.5 us (export) per trial over
  keeping the item. Before commit 9 the nested figure was 350 us live (formula analysis per
  call). X-SBA trials take 12-30 ms, X-PREM projections 70-500 ms: < 0.5% there.

../xprem/results/workers.jsonl (X-PREM per-point calibration, export on 3.14t, 400 points,
min / median of 3, seconds; peak RSS MB; results identical across all 9 rows, 383 converged and
17 jump):
                 1 worker              2 workers             4 workers           speed-up 4w
  Calib          38.03 / 38.31  190    22.64 / 22.70  251    13.39 / 13.80  321   2.84x
  CalibR (del)   34.98 / 35.51  100    21.64 / 21.69  109    12.89 / 13.14  117   2.71x
  CalibN (nest)  36.21 / 36.43  100    21.61 / 21.63  108    13.02 / 13.27  120   2.78x
  The calibration scales on workers in the export in all three shapes; release or nested
  collect removes the memory that grows with workers (each worker keeps one point's trials when
  they are not released). Compiled workers were not run (X-PREM's 1.24x was compiled).
