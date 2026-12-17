# Matched native replay measurements

One row per matched pair. H is the pinned control and F the editable native worker. Ratios divide control time by candidate time. Values above one favor the candidate. The cold wall columns include compilation, startup and all passes. These diagnostics do not count as confirmation.

| Route | Case | Mode | Workers | H best s | F best s | Best ratio | Median ratio | First ratio | H / F wall s |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| J | ulsg-base | cpu | 4 | 0.8103 | 0.9758 | 0.8304 | 0.8105 | 0.9621 | 19.94 / 83.54 |
| J | base-2 | cpu | 4 | 0.6794 | 0.7411 | 0.9168 | 1.1169 | 0.9168 | 94.09 / 134.16 |
| C | myga-base | recursive | 4 | 3.4774 | 8.8166 | 0.3944 | 0.4049 | 0.4049 | 16.01 / 35.04 |
| C | base-2 | recursive | 4 | 3.6302 | 7.9195 | 0.4584 | 0.4725 | 0.4725 | 16.78 / 35.04 |
| C | ulsg-base | recursive | 4 | 3.5940 | 6.8079 | 0.5279 | 0.4973 | 0.6377 | 17.03 / 30.15 |
