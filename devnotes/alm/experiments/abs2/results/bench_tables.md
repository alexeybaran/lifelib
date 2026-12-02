One thread (3.13, core 0); wall min / median, s

| variant | loans | path | date (6 views + spread) | 30 dates | ns / loan-month (path, date) |
|---|---:|---:|---:|---:|---:|
| (i) fused | 100 | 0.002 / 0.002 | 0.008 / 0.008 | 0.107 / 0.107 | 70, 63 |
| (i) fused | 1000 | 0.018 / 0.020 | 0.065 / 0.066 | 0.944 / 1.044 | 68, 52 |
| (i) fused | 10000 | 0.177 / 0.193 | 0.630 / 0.634 | 10.5 / 11.1 | 66, 51 |
| (ii) tables per loan | 100 | 0.002 / 0.002 | 0.007 / 0.008 | 0.106 / 0.106 | 70, 62 |
| (ii) tables per loan | 1000 | 0.018 / 0.019 | 0.065 / 0.067 | 0.949 / 0.975 | 69, 52 |
| (ii) tables per loan | 10000 | 0.189 / 0.219 | 0.643 / 0.710 | 12.0 / 12.2 | 71, 52 |
| (ii-c) tables per chunk | 100 | 0.002 / 0.002 | 0.007 / 0.008 | 0.105 / 0.106 | 70, 62 |
| (ii-c) tables per chunk | 1000 | 0.017 / 0.017 | 0.064 / 0.105 | 0.972 / 1.059 | 63, 52 |
| (ii-c) tables per chunk | 10000 | 0.170 / 0.170 | 0.618 / 0.632 | 10.1 / 11.2 | 64, 50 |
| (iii) buckets [removed] | 100 | 0.002 / 0.002 | 0.009 / 0.009 | 0.128 / 0.129 | 92, 72 |
| (iii) buckets [removed] | 1000 | 0.024 / 0.026 | 0.056 / 0.057 | 0.864 / 0.927 | 92, 45 |
| (iii) buckets [removed] | 10000 | 0.104 / 0.104 | 0.340 / 0.409 | 5.739 / 5.782 | 39, 28 |
| (iv) rates from Cells | 100 | 0.007 / 0.007 | 0.022 / 0.032 | 0.285 / 0.287 | 252, 184 |
| (iv) rates from Cells | 1000 | 0.067 / 0.068 | 0.181 / 0.203 | 2.681 / 2.917 | 254, 147 |
| (iv) rates from Cells | 10000 | 0.652 / 0.712 | 1.973 / 2.172 | 32.4 / 32.4 | 245, 160 |
| (v) reference Cells [removed] | 100 | 0.019 / 0.020 | 0.082 / 0.086 | 1.468 / 1.617 | 741, 681 |
| (v) reference Cells [removed] | 1000 | 0.191 / 0.197 | 0.825 / 0.874 | 13.5 / 14.8 | 719, 668 |
| (v) reference Cells [removed] | 10000 | 2.098 / 2.203 | 8.504 / 9.211 | 143.0 / 143.0 | 789, 688 |

Revolving pool (24 purchase months), one thread

| variant | loans | path | date (6 views + spread) | 30 dates | ns / loan-month (path, date) |
|---|---:|---:|---:|---:|---:|
| (i) fused | 10000 | 0.193 / 0.195 | 0.870 / 0.976 | — | 73, 57 |
| (ii) tables per loan | 10000 | 0.187 / 0.188 | 0.836 / 0.837 | — | 70, 55 |
| (v) reference Cells [removed] | 10000 | 2.172 / 2.231 | 18.8 / 19.4 | — | 817, 1232 |

Threads / workers

| variant (3.14t, 10,000 loans) | path 1 / 4 | date 1 / 4 | 30 dates 1 / 4 |
|---|---:|---:|---:|
| (i) fused | 0.186 / 0.051 | 0.637 / 0.185 | 10.5 / 2.993 |
| (ii) tables per loan | 0.176 / 0.135 | 0.640 / 0.464 | 9.430 / 7.470 |
| (ii-c) tables per chunk | 0.172 / 0.056 | 0.653 / 0.184 | 10.1 / 2.996 |
| (iii) buckets [removed] | 0.111 / 0.067 | 0.340 / 0.158 | 5.382 / 2.518 |
| (iv) rates from Cells | 0.912 / 0.747 | 2.374 / 2.053 | 34.5 / 9.661 |
| (v) reference Cells [removed] | 2.527 / 1.390 | 10.7 / 11.4 | 169.7 / 52.3 |

Memory

| variant (10,000 loans, one run) | path peak RSS | date peak RSS | 30 dates peak / after |
|---|---:|---:|---:|
| (i) fused | 82 MB | 89 MB | 99 / 99 MB |
| (ii) tables per loan | 137 MB | 282 MB | 286 / 122 MB |
| (ii-c) tables per chunk | 82 MB | 95 MB | 104 / 104 MB |
| (iii) buckets [removed] | 92 MB | 125 MB | 135 / 135 MB |
| (iv) rates from Cells | 202 MB | 602 MB | 606 / 441 MB |
| (v) reference Cells [removed] | 127 MB | 127 MB | 127 / 120 MB |
