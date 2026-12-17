# Matched native replay measurements

One row per matched pair. H is the pinned control and F the editable native worker. Ratios divide control time by candidate time. Values above one favor the candidate. The cold wall columns include compilation, startup and all passes. These diagnostics do not count as confirmation.

| Route | Case | Mode | Workers | H best s | F best s | Best ratio | Median ratio | First ratio | H / F wall s |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| C | myga-base | cpu | 4 | 0.7955 | 0.9520 | 0.8356 | 0.9126 | 0.6824 | 5.08 / 7.00 |
| C | base-2 | cpu | 4 | 1.3230 | 1.3336 | 0.9920 | 0.8488 | 0.9924 | 7.04 / 7.32 |
| C | ulsg-base | cpu | 4 | 0.5382 | 0.7777 | 0.6921 | 0.7071 | 0.5475 | 3.24 / 5.18 |
| J | myga-base | cpu | 4 | 0.7454 | 0.7243 | 1.0291 | 1.0258 | 1.0258 | 22.03 / 105.90 |
| J | base-2 | cpu | 4 | 0.6101 | 5.3313 | 0.1144 | 0.1291 | 0.1665 | 80.39 / 138.97 |
