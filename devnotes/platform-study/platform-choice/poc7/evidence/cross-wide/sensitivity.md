# Sensitivity to pass selection

Journal variants — wide-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | ulsg-base | P | cpu | 1 | default | dd85666423e2 | 1/1 | 226.43% | 348.27% | 283.93% | no | — | 226.43% | — |
| 2 | ulsg-base | C | cpu | 1 | default | 59e012b72d26 | 0/1 | 74.44% | 69.77% | 91.40% | no | — | 74.44% | — |
| 3 | ulsg-base | J | cpu | 1 | default | 69019215d6b0 | 0/1 | 80.21% | 80.21% | 82.08% | no | — | 80.21% | — |
| 4 | ulsg-base | P | recursive | 1 | default | dffb2f5db2ed | 1/1 | 101.82% | 82.53% | 98.57% | yes | — | 101.82% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 226.43% | 348.27% | 283.93% | 6179.2 / 7579.5 / 9998.0 | 21520.3 / 22638.8 / 21048.5 | 46.85% | 7.18% | 0 / 0 | — |
| 2 | 2 | 0 HF | 74.44% | 69.77% | 91.40% | 6164.5 / 4705.9 / 4260.4 | 4301.1 / 4233.2 / 4588.9 | 34.12% | 7.88% | 0 / 0 | — |
| 3 | 3 | 0 HF | 80.21% | 80.21% | 82.08% | 7686.6 / 6594.9 / 5759.4 | 6165.7 / 5412.8 / 5223.9 | 28.71% | 15.83% | 0 / 0 | 0 |
| 4 | 4 | 0 HF | 101.82% | 82.53% | 98.57% | 888.7 / 943.3 / 927.7 | 733.5 / 960.4 / 914.4 | 6.04% | 29.46% | 0 / 0 | — |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 5.1357 | 3.5441 | 1.5916 | — | — | — | 1.3897 | 4.9048 | 0.0316 | 9216 |
| 1 | 1 | F | 2.5145 | 1.2433 | 1.2712 | — | — | — | 0.9507 | 2.1583 | 0.0281 | 9216 |
| 2 | 2 | H | 8.3611 | 5.4849 | 2.8761 | — | — | — | 2.0849 | 7.9914 | 0.1112 | 41700 |
| 2 | 2 | F | 9.2983 | 6.1798 | 3.1185 | — | — | — | 2.3976 | 8.9290 | 0.1744 | 48716 |
| 3 | 3 | H | 20.2947 | 4.0982 | 16.1965 | — | — | — | 6.2370 | 18.4818 | 1.5169 | 423812 |
| 3 | 3 | F | 65.2095 | 4.8452 | 60.3643 | — | 16.4298 | — | 18.4368 | 62.2934 | 2.4732 | 655964 |
| 4 | 4 | H | 48.8395 | 29.3701 | 19.4694 | 0.5767 | — | 11.6713 | — | 47.4948 | 0.6159 | 102464 |
| 4 | 4 | F | 47.4067 | 31.4833 | 15.9234 | 0.5073 | — | 9.2088 | — | 46.5026 | 0.5684 | 100272 |

Failed lines excluded from calculations — none.

