# Matched native replay measurements

One row per matched pair. H is the pinned control and F the editable native worker. Ratios divide control time by candidate time. Values above one favor the candidate. The cold wall columns include compilation, startup and all passes. These diagnostics do not count as confirmation.

| Route | Case | Mode | Workers | H best s | F best s | Best ratio | Median ratio | First ratio | H / F wall s |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| C | base-2 | cpu | 4 | 1.2923 | 1.1127 | 1.1614 | 1.1481 | 1.2009 | 6.36 / 5.81 |
| J | base-2 | cpu | 4 | 0.8561 | 1.0468 | 0.8178 | 0.7464 | 0.7100 | 84.00 / 123.60 |
