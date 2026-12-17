# Sensitivity to pass selection

Journal variants — split-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | base-2 | C | cpu | 1 | default | 3f149e5d8d4f | 0/1 | 46.65% | 46.65% | 41.46% | no | — | 46.65% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 46.65% | 46.65% | 41.46% | 1950.5 / 1865.7 / 1541.5 | 909.9 / 773.6 / 766.7 | 25.38% | 15.88% | 0 / 0 | — |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 17.3940 | 11.2826 | 6.1114 | — | — | — | 5.5015 | 18.2227 | 0.1950 | 56784 |
| 1 | 1 | F | 31.4041 | 24.5670 | 6.8371 | — | — | — | 6.3944 | 30.9417 | 0.2639 | 57740 |

Failed lines excluded from calculations — none.

