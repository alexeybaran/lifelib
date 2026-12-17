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
| 5 | ulsg-base | C | recursive | 1 | default | 20f5de9fc3eb | 1/1 | 135.29% | 126.52% | 137.28% | no | — | 135.29% | — |
| 6 | ulsg-base | J | recursive | 1 | default | 4a70797b25bb | 1/1 | 106.38% | 138.93% | 125.10% | no | — | 106.38% | — |
| 7 | myga-base | P | cpu | 1 | default | 1ee8e69d183f | 1/1 | 263.25% | 268.86% | 234.28% | no | — | 263.25% | — |
| 8 | myga-base | C | cpu | 1 | default | 479e1a0a63b2 | 0/1 | 88.76% | 112.26% | 112.26% | yes | — | 88.76% | — |
| 9 | myga-base | J | cpu | 1 | default | 39a3c1a5cd8c | 1/1 | 135.04% | 134.26% | 138.88% | no | — | 135.04% | — |
| 10 | base-2 | P | cpu | 1 | default | 113e197a2561 | 1/1 | 148.65% | 138.83% | 138.11% | no | — | 148.65% | — |
| 11 | base-2 | C | cpu | 1 | default | b06afc022fff | 0/1 | 26.76% | 22.18% | 25.33% | no | — | 26.76% | — |
| 12 | base-2 | J | cpu | 1 | default | baea23250437 | 0/1 | 31.27% | 31.27% | 32.76% | no | — | 31.27% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 226.43% | 348.27% | 283.93% | 6179.2 / 7579.5 / 9998.0 | 21520.3 / 22638.8 / 21048.5 | 46.85% | 7.18% | 0 / 0 | — |
| 2 | 2 | 0 HF | 74.44% | 69.77% | 91.40% | 6164.5 / 4705.9 / 4260.4 | 4301.1 / 4233.2 / 4588.9 | 34.12% | 7.88% | 0 / 0 | — |
| 3 | 3 | 0 HF | 80.21% | 80.21% | 82.08% | 7686.6 / 6594.9 / 5759.4 | 6165.7 / 5412.8 / 5223.9 | 28.71% | 15.83% | 0 / 0 | 0 |
| 4 | 4 | 0 HF | 101.82% | 82.53% | 98.57% | 888.7 / 943.3 / 927.7 | 733.5 / 960.4 / 914.4 | 6.04% | 29.46% | 0 / 0 | — |
| 5 | 5 | 0 HF | 135.29% | 126.52% | 137.28% | 868.3 / 800.2 / 701.5 | 1098.6 / 1174.7 / 798.2 | 21.92% | 44.12% | 0 / 0 | — |
| 6 | 6 | 0 HF | 106.38% | 138.93% | 125.10% | 603.8 / 766.6 / 902.3 | 838.8 / 958.9 / 959.8 | 42.00% | 14.41% | 0 / 0 | 0 |
| 7 | 7 | 0 HF | 263.25% | 268.86% | 234.28% | 10097.8 / 10312.9 / 9724.8 | 27149.3 / 23656.8 / 14124.7 | 5.92% | 80.35% | 0 / 0 | — |
| 8 | 8 | 0 HF | 88.76% | 112.26% | 112.26% | 4720.3 / 6040.0 / 3558.3 | 5298.9 / 5361.0 / 5039.5 | 54.51% | 6.31% | 0 / 0 | — |
| 9 | 9 | 0 HF | 135.04% | 134.26% | 138.88% | 6952.0 / 7824.2 / 7358.7 | 9333.5 / 10219.9 / 10565.5 | 11.80% | 12.77% | 0 / 0 | 0 |
| 10 | 10 | 0 HF | 148.65% | 138.83% | 138.11% | 3984.0 / 4166.0 / 4418.6 | 5531.2 / 6568.3 / 5753.5 | 10.28% | 16.42% | 0 / 0 | — |
| 11 | 11 | 0 HF | 26.76% | 22.18% | 25.33% | 1913.5 / 1932.4 / 1990.6 | 424.4 / 489.5 / 532.7 | 3.91% | 23.44% | 0 / 0 | — |
| 12 | 12 | 0 HF | 31.27% | 31.27% | 32.76% | 2905.0 / 2258.3 / 2683.0 | 908.5 / 879.1 / 718.3 | 26.45% | 25.62% | 0 / 0 | 1156 |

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
| 5 | 5 | H | 45.9379 | 34.4422 | 11.4957 | 0.0756 | — | 11.1258 | — | 46.9665 | 0.3910 | 53012 |
| 5 | 5 | F | 37.5418 | 27.1300 | 10.4118 | — | — | — | 9.9731 | 37.1211 | 0.2038 | 51128 |
| 6 | 6 | H | 49.4553 | 36.6222 | 12.8331 | 0.0857 | — | 11.4244 | — | 47.9626 | 1.0438 | 293588 |
| 6 | 6 | F | 104.7037 | 29.4919 | 75.2118 | — | 7.9055 | — | 16.0383 | 101.3927 | 2.6936 | 631248 |
| 7 | 7 | H | 4.8315 | 3.3469 | 1.4846 | — | — | — | 1.1888 | 4.5037 | 0.0412 | 9216 |
| 7 | 7 | F | 2.1779 | 1.6789 | 0.4990 | — | — | — | 0.4100 | 2.0546 | 0.0089 | 9216 |
| 8 | 8 | H | 10.8871 | 7.3746 | 3.5124 | — | — | — | 2.9530 | 10.8117 | 0.1084 | 41896 |
| 8 | 8 | F | 9.5278 | 6.4253 | 3.1025 | — | — | — | 2.5527 | 9.1992 | 0.1290 | 50872 |
| 9 | 9 | H | 31.4056 | 4.5645 | 26.8411 | — | — | — | 16.6952 | 28.5434 | 2.6609 | 641136 |
| 9 | 9 | F | 61.8834 | 3.3559 | 58.5275 | — | 19.2964 | — | 20.6043 | 59.3728 | 2.2258 | 647352 |
| 10 | 10 | H | 6.3444 | 4.7683 | 1.5761 | — | — | — | 1.4534 | 6.1569 | 0.0485 | 9216 |
| 10 | 10 | F | 4.5664 | 3.3690 | 1.1974 | — | — | — | 1.0764 | 4.4164 | 0.0318 | 9216 |
| 11 | 11 | H | 14.6567 | 10.2527 | 4.4040 | — | — | — | 4.0068 | 15.2251 | 0.1403 | 56756 |
| 11 | 11 | F | 56.4314 | 41.7180 | 14.7134 | — | — | — | 14.1860 | 55.7736 | 0.4556 | 67948 |
| 12 | 12 | H | 118.3748 | 7.7089 | 110.6659 | — | — | — | 100.1229 | 109.9896 | 7.9594 | 1693472 |
| 12 | 12 | F | 179.1019 | 24.1323 | 154.9696 | — | 99.0139 | — | 107.6468 | 173.4220 | 4.9658 | 1025620 |

Failed lines excluded from calculations — none.

