# Development comparisons against the pinned handover

Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.

| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |
|---|---|---|---:|---|---:|---:|---:|---:|
| S-fee | C | cpu | 1 | default | 1 | 1.1614 | 0.9306 | 124.8% |
| S-fee | C | cpu | 4 | default | 1 | 0.5614 | 0.4695 | 119.6% |
| S-fee | P | recursive | 4 | default | 1 | 2.6421 | 2.2235 | 118.8% |
| amount2-2 | P | recursive | 1 | default | 1 | 13.0139 | 9.4577 | 137.6% |
| amount2-2 | P | recursive | 4 | default | 1 | 4.4385 | 3.4241 | 129.6% |
| base-2 | C | cpu | 1 | default | 1 | 3.7988 | 12.9710 | 29.3% |
| myga-base | C | cpu | 1 | default | 1 | 2.4756 | 1.4919 | 165.9% |
| myga-base | C | cpu | 4 | default | 1 | 1.0052 | 0.6338 | 158.6% |
| myga-transfer | C | cpu | 1 | default | 1 | 1.5838 | 0.8939 | 177.2% |
| myga-transfer | C | cpu | 4 | default | 1 | 1.1520 | 0.6319 | 182.3% |
| myga-transfer | P | recursive | 1 | default | 1 | 5.6806 | 5.4308 | 104.6% |
| myga-transfer | P | recursive | 4 | default | 1 | 2.6876 | 2.6387 | 101.9% |
| ulsg-base | C | cpu | 1 | default | 1 | 1.8411 | 1.3520 | 136.2% |
| ulsg-base | J | cpu | 1 | default | 1 | 1.3803 | 1.1031 | 125.1% |
| ulsg-base | C | cpu | 4 | default | 1 | 0.5158 | 0.4198 | 122.9% |
| ulsg-base | J | cpu | 4 | default | 1 | 0.4070 | 0.3570 | 114.0% |

Failed attempts retained in this journal are excluded from ratios (0).
