# Matched native replay measurements

One row per matched pair. H is the pinned control and F the editable native worker. Ratios divide control time by candidate time. Values above one favor the candidate. The cold wall columns include compilation, startup and all passes. These diagnostics do not count as confirmation.

| Route | Case | Mode | Workers | H best s | F best s | Best ratio | Median ratio | First ratio | H / F wall s |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| C | myga-base | cpu | 4 | 0.7084 | 1.2941 | 0.5474 | 0.5684 | 0.5694 | 4.55 / 7.68 |
| C | base-2 | cpu | 4 | 1.3167 | 1.1664 | 1.1289 | 1.1029 | 1.3224 | 7.37 / 7.41 |
| C | ulsg-base | cpu | 4 | 0.6308 | 0.5918 | 1.0659 | 1.1665 | 1.1071 | 3.75 / 3.90 |
| C | myga-base | recursive | 4 | 3.0684 | 7.3393 | 0.4181 | 0.4630 | 0.3936 | 17.70 / 32.22 |
| C | base-2 | recursive | 4 | 4.8867 | 11.6664 | 0.4189 | 0.5868 | 0.5918 | 29.19 / 56.88 |
| C | ulsg-base | recursive | 4 | 3.3691 | 7.4263 | 0.4537 | 0.4164 | 0.4857 | 17.32 / 36.38 |
| J | myga-base | recursive | 4 | 4.2116 | 6.4104 | 0.6570 | 0.6020 | 0.9636 | 23.55 / 107.53 |
| J | base-2 | recursive | 4 | 3.8924 | 5.1115 | 0.7615 | 0.7078 | 0.6582 | 18.40 / 98.56 |
| J | ulsg-base | recursive | 4 | 4.2471 | 5.8344 | 0.7279 | 0.8204 | 0.7279 | 23.66 / 95.00 |
