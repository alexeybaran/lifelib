# Sensitivity to pass selection

Journal variants — turbo-handover.

These are development observations. Each group uses one revision, worker count, pair of artifacts and settings. Recovery divides H seconds by F seconds within each pair, then takes the median across pairs. First uses the first measured pass after warmup. Middle uses the median of three passes on each side. Best uses the minimum on each side.

“Changes side” marks results that reach 100% under only some pass choices. Quartiles use linear interpolation between observed paired best ratios. Single pairs have no between-pair spread estimate. Order columns show median best ratios. These sparse samples cannot establish parity, order independence or confidence intervals.

| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 1 | ulsg-base | C | cpu | 1 | default | e6a88f2563f2 | 1/1 | 136.18% | 84.07% | 147.08% | yes | — | 136.18% | — |
| 2 | base-2 | C | cpu | 1 | default | 09fce1f5d670 | 0/1 | 29.29% | 34.22% | 36.64% | no | — | 29.29% | — |
| 3 | myga-base | C | cpu | 1 | default | 92b5b5296d70 | 1/1 | 165.93% | 208.03% | 179.80% | no | — | 165.93% | — |
| 4 | ulsg-base | J | cpu | 1 | default | 5a1d1f4c85ba | 1/1 | 125.13% | 121.93% | 126.44% | no | — | 125.13% | — |
| 5 | myga-base | C | cpu | 4 | default | 92b5b5296d70 | 1/1 | 158.61% | 158.61% | 201.92% | no | — | 158.61% | — |
| 6 | ulsg-base | C | cpu | 4 | default | e6a88f2563f2 | 1/1 | 122.87% | 109.42% | 113.36% | no | — | 122.87% | — |
| 7 | myga-transfer | C | cpu | 4 | default | 8b3a44216558 | 1/1 | 182.30% | 152.19% | 165.97% | no | — | 182.30% | — |
| 8 | S-fee | C | cpu | 4 | default | f4d6d3675850 | 1/1 | 119.57% | 99.65% | 113.17% | yes | — | 119.57% | — |
| 9 | myga-transfer | C | cpu | 1 | default | 8b3a44216558 | 1/1 | 177.18% | 173.27% | 164.47% | no | — | 177.18% | — |
| 10 | S-fee | C | cpu | 1 | default | f4d6d3675850 | 1/1 | 124.80% | 119.49% | 143.73% | no | — | 124.80% | — |
| 11 | myga-transfer | P | recursive | 4 | default | 56d53ec2ea27 | 1/1 | 101.85% | 98.35% | 98.35% | yes | — | 101.85% | — |
| 12 | S-fee | P | recursive | 4 | default | 7a1c52b0a875 | 1/1 | 118.82% | 118.82% | 114.89% | no | — | 118.82% | — |
| 13 | amount2-2 | P | recursive | 4 | default | 0361fe08fe14 | 1/1 | 129.63% | 147.84% | 116.49% | no | — | 129.63% | — |

## Individual pairs

Line numbers refer to the input JSONL. Rates give policies per second in measured pass order. Spread is the range divided by the median within those three passes. Strict counts are recorded aggregate deviations. Recoveries are reported Julia worker events. A dash means unavailable.

| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|
| 1 | 1 | 0 HF | 136.18% | 84.07% | 147.08% | 4888.5 / 3869.2 / 3768.7 | 4109.8 / 6657.0 / 5691.0 | 23.52% | 52.99% | 0 / 0 | — |
| 2 | 2 | 0 HF | 29.29% | 34.22% | 36.64% | 1370.8 / 1749.8 / 1252.3 | 469.1 / 502.3 / 512.5 | 31.12% | 9.07% | 0 / 0 | — |
| 3 | 3 | 0 HF | 165.93% | 208.03% | 179.80% | 3608.8 / 4524.2 / 4153.3 | 7507.1 / 7177.7 / 7467.5 | 23.29% | 4.57% | 0 / 0 | — |
| 4 | 4 | 0 HF | 125.13% | 121.93% | 126.44% | 6520.2 / 6287.3 / 5270.9 | 7949.9 / 7858.8 / 8158.9 | 22.86% | 3.72% | 0 / 0 | 0 |
| 5 | 5 | 0 HF | 158.61% | 158.61% | 201.92% | 11141.9 / 7892.1 / 8197.4 | 17671.9 / 16552.3 / 15361.2 | 30.30% | 14.09% | 0 / 0 | — |
| 6 | 6 | 0 HF | 122.87% | 109.42% | 113.36% | 17447.1 / 16840.2 / 16620.5 | 19089.8 / 21437.2 / 15726.4 | 4.80% | 32.34% | 0 / 0 | — |
| 7 | 7 | 0 HF | 182.30% | 152.19% | 165.97% | 8202.0 / 6433.1 / 9722.6 | 12482.9 / 13613.1 / 17723.9 | 43.14% | 32.25% | 0 / 0 | — |
| 8 | 8 | 0 HF | 119.57% | 99.65% | 113.17% | 15105.9 / 12524.2 / 16031.7 | 15052.6 / 17095.2 / 19169.0 | 26.39% | 24.39% | 0 / 0 | — |
| 9 | 9 | 0 HF | 177.18% | 173.27% | 164.47% | 6659.3 / 7071.8 / 7015.6 | 11538.8 / 10527.8 / 12529.7 | 6.15% | 17.51% | 0 / 0 | — |
| 10 | 10 | 0 HF | 124.80% | 119.49% | 143.73% | 7749.3 / 6442.5 / 6136.2 | 9259.6 / 9670.9 / 8543.0 | 21.86% | 12.64% | 0 / 0 | — |
| 11 | 11 | 0 HF | 101.85% | 98.35% | 98.35% | 4062.6 / 4032.1 / 4167.3 | 3995.4 / 3650.3 / 4244.6 | 3.27% | 15.32% | 0 / 0 | — |
| 12 | 12 | 0 HF | 118.82% | 118.82% | 114.89% | 3406.4 / 2984.0 / 3146.1 | 4047.6 / 3614.5 / 2770.9 | 13.07% | 41.14% | 0 / 0 | — |
| 13 | 13 | 0 HF | 129.63% | 147.84% | 116.49% | 1313.1 / 1497.6 / 1142.2 | 1941.3 / 1529.6 / 1324.5 | 27.29% | 36.69% | 0 / 0 | — |

## Process observations

Times are seconds. Outside is invocation wall time less the three measured passes. It includes warmup and any setup, startup, validation or I/O inside that invocation. Load, compile, initial run and warmup are worker-reported and may overlap. The journal does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come from the process usage stamp. Peak memory need not represent the entire worker pool.

| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | H | 9.2087 | 6.5552 | 2.6535 | — | — | — | 1.9931 | 9.0113 | 0.1246 | 41436 |
| 1 | 1 | F | 7.4507 | 5.1233 | 2.3274 | — | — | — | 1.7096 | 7.1187 | 0.1716 | 49216 |
| 2 | 2 | H | 20.8080 | 13.9556 | 6.8524 | — | — | — | 6.1642 | 22.2669 | 0.2312 | 56576 |
| 2 | 2 | F | 56.1017 | 40.3748 | 15.7270 | — | — | — | 14.9708 | 55.2569 | 0.3701 | 69448 |
| 3 | 3 | H | 11.7830 | 8.2758 | 3.5072 | — | — | — | 3.0321 | 11.6383 | 0.1493 | 41672 |
| 3 | 3 | F | 7.0692 | 4.5521 | 2.5171 | — | — | — | 1.8940 | 6.7462 | 0.1869 | 50536 |
| 4 | 4 | H | 23.1917 | 4.5193 | 18.6724 | — | — | — | 6.6285 | 20.9745 | 1.9113 | 437260 |
| 4 | 4 | F | 64.7556 | 3.3804 | 61.3752 | — | 17.8216 | — | 18.8868 | 62.7501 | 1.6959 | 611532 |
| 5 | 5 | H | 5.3184 | 3.7906 | 1.5278 | — | — | — | 1.0845 | 14.4821 | 0.1502 | 42960 |
| 5 | 5 | F | 3.1806 | 2.0395 | 1.1411 | — | — | — | 0.6178 | 8.8185 | 0.1171 | 51812 |
| 6 | 6 | H | 2.6686 | 1.5918 | 1.0768 | — | — | — | 0.7406 | 7.4940 | 0.0812 | 43244 |
| 6 | 6 | F | 2.3147 | 1.4636 | 0.8512 | — | — | — | 0.5564 | 6.5361 | 0.0823 | 50988 |
| 7 | 7 | H | 5.7944 | 4.2585 | 1.5360 | — | — | — | 1.1624 | 19.7302 | 0.2324 | 42900 |
| 7 | 7 | F | 4.2190 | 2.3519 | 1.8671 | — | — | — | 1.2820 | 13.1696 | 0.1747 | 52004 |
| 8 | 8 | H | 3.3260 | 1.8758 | 1.4502 | — | — | — | 1.0601 | 9.8535 | 0.1188 | 43368 |
| 8 | 8 | F | 2.7470 | 1.5939 | 1.1531 | — | — | — | 0.6511 | 7.1961 | 0.0957 | 50924 |
| 9 | 9 | H | 7.1212 | 4.8621 | 2.2591 | — | — | — | 1.9121 | 7.0511 | 0.0808 | 41568 |
| 9 | 9 | F | 4.2647 | 2.9284 | 1.3363 | — | — | — | 1.0100 | 4.0987 | 0.0743 | 50528 |
| 10 | 10 | H | 5.9069 | 4.0251 | 1.8818 | — | — | — | 1.4391 | 5.8331 | 0.0571 | 41760 |
| 10 | 10 | F | 4.9147 | 2.9561 | 1.9586 | — | — | — | 1.5390 | 4.7514 | 0.0815 | 49432 |
| 11 | 11 | H | 16.2905 | 8.2221 | 8.0684 | 1.3243 | — | 3.0305 | — | 38.8891 | 1.0639 | 90160 |
| 11 | 11 | F | 16.0198 | 8.5101 | 7.5097 | 1.0319 | — | 2.8159 | — | 41.7564 | 0.6980 | 90152 |
| 12 | 12 | H | 15.1276 | 8.5189 | 6.6087 | 0.7582 | — | 2.3901 | — | 38.5441 | 0.5861 | 85580 |
| 12 | 12 | F | 13.8820 | 7.9616 | 5.9205 | 0.6490 | — | 2.0044 | — | 36.5597 | 0.5874 | 85856 |
| 13 | 13 | H | 33.2084 | 15.3201 | 17.8883 | 2.9421 | — | 4.0785 | — | 93.1072 | 1.0623 | 93228 |
| 13 | 13 | F | 30.6799 | 12.7881 | 17.8918 | 2.6196 | — | 4.6500 | — | 97.8508 | 1.0455 | 92940 |

Failed lines excluded from calculations — none.
