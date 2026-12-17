# CSV performance diagnostics

23 checked pairs cover 18 of 90 slots. 9 pairs were below 1.0 on the best warm pass. There were 0 strict aggregate deviations across the timed sides. All confirmations remain open.

Each ratio divides control seconds by candidate seconds for the same statistic. Values above 1 favor the candidate. A dash means no pair. The first, median and best columns use three synchronized warm passes per side. Wall time includes fresh process startup, staging and output. H uses the pinned handover input path and F reads source CSV. This exploratory order does not form balanced blocks. See [raw pairs](evidence/csv-pairs.jsonl) for all timings and hashes.

| Route | Revision | Mode | Workers | Line | Profile | Order | First | Median | Best | H / F wall seconds |
|---|---|---|---:|---:|---|---|---:|---:|---:|---:|
| P | myga-base | recursive | 1 | – | – | – | – | – | – | – |
| P | myga-transfer | recursive | 1 | – | – | – | – | – | – | – |
| P | myga-base | recursive | 4 | 6 | default | FH | 0.4948 | 0.9677 | 1.0052 | 15.93 / 18.33 |
| P | myga-base | recursive | 4 | 23 | stock-gather | FH | 1.1202 | 0.8409 | 1.0779 | 23.96 / 21.20 |
| P | myga-transfer | recursive | 4 | – | – | – | – | – | – | – |
| P | myga-base | recursive | 8 | – | – | – | – | – | – | – |
| P | base-2 | recursive | 1 | – | – | – | – | – | – | – |
| P | amount2-2 | recursive | 1 | – | – | – | – | – | – | – |
| P | base-2 | recursive | 4 | 20 | default | FH | 1.0700 | 1.0012 | 0.7543 | 30.66 / 41.15 |
| P | base-2 | recursive | 4 | 22 | stock-gather | FH | 0.8272 | 0.6359 | 0.8272 | 38.18 / 46.21 |
| P | amount2-2 | recursive | 4 | – | – | – | – | – | – | – |
| P | base-2 | recursive | 8 | – | – | – | – | – | – | – |
| P | ulsg-base | recursive | 1 | – | – | – | – | – | – | – |
| P | S-fee | recursive | 1 | – | – | – | – | – | – | – |
| P | ulsg-base | recursive | 4 | 14 | default | FH | 1.0274 | 0.8560 | 0.9111 | 22.84 / 23.48 |
| P | ulsg-base | recursive | 4 | 21 | stock-gather | FH | 0.8385 | 0.8806 | 0.9400 | 19.18 / 21.95 |
| P | S-fee | recursive | 4 | – | – | – | – | – | – | – |
| P | ulsg-base | recursive | 8 | – | – | – | – | – | – | – |
| P | myga-base | cpu | 1 | – | – | – | – | – | – | – |
| P | myga-transfer | cpu | 1 | – | – | – | – | – | – | – |
| P | myga-base | cpu | 4 | 3 | default | HF | 2.0134 | 2.0115 | 1.9300 | 1.68 / 0.98 |
| P | myga-transfer | cpu | 4 | – | – | – | – | – | – | – |
| P | myga-base | cpu | 8 | – | – | – | – | – | – | – |
| P | base-2 | cpu | 1 | – | – | – | – | – | – | – |
| P | amount2-2 | cpu | 1 | – | – | – | – | – | – | – |
| P | base-2 | cpu | 4 | 17 | default | HF | 1.0670 | 1.0670 | 1.1329 | 2.73 / 2.37 |
| P | amount2-2 | cpu | 4 | – | – | – | – | – | – | – |
| P | base-2 | cpu | 8 | – | – | – | – | – | – | – |
| P | ulsg-base | cpu | 1 | – | – | – | – | – | – | – |
| P | S-fee | cpu | 1 | – | – | – | – | – | – | – |
| P | ulsg-base | cpu | 4 | 9 | default | HF | 1.9485 | 1.8685 | 1.9191 | 1.40 / 0.78 |
| P | S-fee | cpu | 4 | – | – | – | – | – | – | – |
| P | ulsg-base | cpu | 8 | – | – | – | – | – | – | – |
| C | myga-base | recursive | 1 | – | – | – | – | – | – | – |
| C | myga-transfer | recursive | 1 | – | – | – | – | – | – | – |
| C | myga-base | recursive | 4 | 5 | default | HF | 1.8604 | 1.3466 | 1.4482 | 13.61 / 9.54 |
| C | myga-transfer | recursive | 4 | – | – | – | – | – | – | – |
| C | myga-base | recursive | 8 | – | – | – | – | – | – | – |
| C | base-2 | recursive | 1 | – | – | – | – | – | – | – |
| C | amount2-2 | recursive | 1 | – | – | – | – | – | – | – |
| C | base-2 | recursive | 4 | 19 | default | HF | 1.8123 | 1.4395 | 1.6466 | 20.93 / 13.84 |
| C | amount2-2 | recursive | 4 | – | – | – | – | – | – | – |
| C | base-2 | recursive | 8 | – | – | – | – | – | – | – |
| C | ulsg-base | recursive | 1 | – | – | – | – | – | – | – |
| C | S-fee | recursive | 1 | – | – | – | – | – | – | – |
| C | ulsg-base | recursive | 4 | 13 | default | HF | 3.5274 | 3.1083 | 2.6194 | 31.53 / 11.96 |
| C | S-fee | recursive | 4 | – | – | – | – | – | – | – |
| C | ulsg-base | recursive | 8 | – | – | – | – | – | – | – |
| C | myga-base | cpu | 1 | – | – | – | – | – | – | – |
| C | myga-transfer | cpu | 1 | – | – | – | – | – | – | – |
| C | myga-base | cpu | 4 | 2 | default | FH | 1.4587 | 1.5307 | 1.7229 | 4.59 / 3.29 |
| C | myga-transfer | cpu | 4 | – | – | – | – | – | – | – |
| C | myga-base | cpu | 8 | – | – | – | – | – | – | – |
| C | base-2 | cpu | 1 | – | – | – | – | – | – | – |
| C | amount2-2 | cpu | 1 | – | – | – | – | – | – | – |
| C | base-2 | cpu | 4 | 16 | default | FH | 0.9757 | 0.8447 | 0.8961 | 7.42 / 8.21 |
| C | amount2-2 | cpu | 4 | – | – | – | – | – | – | – |
| C | base-2 | cpu | 8 | – | – | – | – | – | – | – |
| C | ulsg-base | cpu | 1 | – | – | – | – | – | – | – |
| C | S-fee | cpu | 1 | – | – | – | – | – | – | – |
| C | ulsg-base | cpu | 4 | 8 | default | FH | 1.0245 | 1.1742 | 1.2468 | 3.60 / 4.16 |
| C | S-fee | cpu | 4 | – | – | – | – | – | – | – |
| C | ulsg-base | cpu | 8 | – | – | – | – | – | – | – |
| J | myga-base | recursive | 1 | – | – | – | – | – | – | – |
| J | myga-transfer | recursive | 1 | – | – | – | – | – | – | – |
| J | myga-base | recursive | 4 | 4 | dense | FH | 0.5321 | 0.6892 | 0.9661 | 13.42 / 77.46 |
| J | myga-base | recursive | 4 | 12 | handover | FH | 0.8983 | 1.6630 | 0.9213 | 20.44 / 71.04 |
| J | myga-transfer | recursive | 4 | – | – | – | – | – | – | – |
| J | myga-base | recursive | 8 | – | – | – | – | – | – | – |
| J | base-2 | recursive | 1 | – | – | – | – | – | – | – |
| J | amount2-2 | recursive | 1 | – | – | – | – | – | – | – |
| J | base-2 | recursive | 4 | 18 | dense | FH | 0.8268 | 1.3668 | 1.2382 | 21.58 / 94.80 |
| J | amount2-2 | recursive | 4 | – | – | – | – | – | – | – |
| J | base-2 | recursive | 8 | – | – | – | – | – | – | – |
| J | ulsg-base | recursive | 1 | – | – | – | – | – | – | – |
| J | S-fee | recursive | 1 | – | – | – | – | – | – | – |
| J | ulsg-base | recursive | 4 | 10 | dense | FH | 1.1971 | 1.1613 | 1.1607 | 17.44 / 69.61 |
| J | S-fee | recursive | 4 | – | – | – | – | – | – | – |
| J | ulsg-base | recursive | 8 | – | – | – | – | – | – | – |
| J | myga-base | cpu | 1 | – | – | – | – | – | – | – |
| J | myga-transfer | cpu | 1 | – | – | – | – | – | – | – |
| J | myga-base | cpu | 4 | 1 | dense | HF | 1.8399 | 1.2302 | 1.6947 | 22.87 / 55.33 |
| J | myga-transfer | cpu | 4 | – | – | – | – | – | – | – |
| J | myga-base | cpu | 8 | – | – | – | – | – | – | – |
| J | base-2 | cpu | 1 | – | – | – | – | – | – | – |
| J | amount2-2 | cpu | 1 | – | – | – | – | – | – | – |
| J | base-2 | cpu | 4 | 15 | dense | HF | 1.0374 | 1.0624 | 0.9224 | 143.66 / 102.68 |
| J | amount2-2 | cpu | 4 | – | – | – | – | – | – | – |
| J | base-2 | cpu | 8 | – | – | – | – | – | – | – |
| J | ulsg-base | cpu | 1 | – | – | – | – | – | – | – |
| J | S-fee | cpu | 1 | – | – | – | – | – | – | – |
| J | ulsg-base | cpu | 4 | 7 | dense | HF | 0.3315 | 0.3535 | 0.3315 | 17.53 / 70.66 |
| J | ulsg-base | cpu | 4 | 11 | handover | HF | 1.6694 | 1.8442 | 2.1084 | 14.61 / 62.32 |
| J | S-fee | cpu | 4 | – | – | – | – | – | – | – |
| J | ulsg-base | cpu | 8 | – | – | – | – | – | – | – |
