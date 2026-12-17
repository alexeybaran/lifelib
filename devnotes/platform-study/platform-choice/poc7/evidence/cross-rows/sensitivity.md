# Sensitivity to pass selection

Journal variants — rows-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | base-2 | C | recursive | 4 | default | 45d4ffca441b | 1/1 | 142.93% | 183.32% | 171.00% | no | — | 142.93% | — |
| 2 | amount2-2 | C | recursive | 4 | default | 8c6e513ed0fd | 1/1 | 132.23% | 123.06% | 132.70% | no | — | 132.23% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 142.93% | 183.32% | 171.00% | 1363.5 / 1899.7 / 1528.3 | 2499.4 / 2715.2 / 2613.4 | 31.64% | 8.31% | 0 / 0 | — |
| 2 | 2 | 0 HF | 132.23% | 123.06% | 132.70% | 1758.8 / 1746.7 / 1574.0 | 2164.5 / 2325.6 / 2317.8 | 11.66% | 7.42% | 0 / 0 | — |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 18.7886 | 12.7234 | 6.0652 | 0.0793 | — | 5.6302 | — | 66.5926 | 0.3984 | 85804 |
| 1 | 1 | F | 12.4291 | 7.6509 | 4.7781 | — | — | — | 4.0885 | 40.9427 | 0.2690 | 63712 |
| 2 | 2 | H | 16.9506 | 11.8075 | 5.1431 | 0.0905 | — | 4.6172 | — | 56.8773 | 0.4016 | 86524 |
| 2 | 2 | F | 13.0752 | 8.7968 | 4.2784 | — | — | — | 3.6355 | 45.1772 | 0.2169 | 63192 |

Failed lines excluded from calculations — none.
