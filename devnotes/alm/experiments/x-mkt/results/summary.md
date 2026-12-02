## Market: 480 items (as_of 0..238 step 2 x shock -1/0/5/11), path 1, 361-month curves

min / median over fresh processes; times per item unless stated

| runtime | variant | n | load s | setup s | curve via 361 price() ms | curve via table ms | context alone µs | MB per item (curves) | KB per context alone + its 1,801-month table | liab s | peak RSS MB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compiled | context | 7 | 0.341 / 0.346 | 0.0934 / 0.0962 | 0.242 / 0.26 | 0.00451 / 0.0048 | 31.5 / 32.2 | 0.0729 / 0.073 | 47 / 47 + 4.31 / 4.32 | 0.0553 / 0.0576 | 446 / 446 |
| compiled | context_std | 7 | 0.333 / 0.349 | 0.0511 / 0.0532 | 0.173 / 0.179 | 0.00445 / 0.00463 | 21.7 / 22.2 | 0.0677 / 0.0679 | 13.3 / 13.3 + 9.87 / 9.88 | 0.0576 / 0.0596 | 292 / 292 |
| compiled | scalarA | 7 | 0.33 / 0.341 | 0.0384 / 0.0392 | 0.677 / 0.716 | - | - | 0.403 / 0.403 | - + - | 0.0661 / 0.0701 | 392 / 393 |
| compiled | scalarB | 7 | 0.322 / 0.324 | 0.0385 / 0.0395 | 0.64 / 0.648 | - | - | 0.129 / 0.131 | - + - | 0.0693 / 0.0709 | 260 / 261 |
| export | context | 7 | 0.346 / 0.387 | 0.0977 / 0.103 | 0.276 / 0.309 | 0.00451 / 0.00471 | 31.2 / 33.7 | 0.0554 / 0.0554 | 46.9 / 46.9 + 4.37 / 4.39 | 0.814 / 0.888 | 485 / 485 |
| export | scalarB | 7 | 0.323 / 0.346 | 0.0383 / 0.0407 | 1.14 / 1.18 | - | - | 0.112 / 0.112 | - + - | 0.854 / 0.889 | 328 / 328 |
| live | context | 7 | 2.02 / 2.22 | 0.122 / 0.132 | 3.25 / 3.56 | 0.0132 / 0.0141 | 29.8 / 32.5 | 0.486 / 0.486 | 45.6 / 45.6 + 4.69 / 4.82 | 30.5 / 31.1 | 3020 / 3020 |
| live | scalarB | 7 | 2.14 / 2.24 | 0.0556 / 0.0598 | 21.8 / 23.3 | - | - | 1.74 / 1.74 | - + - | 30.2 / 31.7 | 3564 / 3564 |

### Liability values (Outer.base_liability_pv(11, 1), dv01(11, 1, k) k = 0, 5, 11)

* compiled context: [1121588.1421258526, 12.833560524741188, 20.25414515682496, -0.25546311819925904] (repeats identical: True)
* compiled context_std: [1121476.2893486687, 12.793016488431022, 20.25247549614869, -0.25665307347662747] (repeats identical: True)
* compiled scalarA: [1121588.1421258524, 12.833560524974018, 20.254145157057792, -0.2554631179664284] (repeats identical: True)
* compiled scalarB: [1121588.1421258524, 12.833560524974018, 20.254145157057792, -0.2554631179664284] (repeats identical: True)
* export context: [1121588.1421258526, 12.833560524741188, 20.25414515682496, -0.25546311819925904] (repeats identical: True)
* export scalarB: [1121588.1421258524, 12.833560524974018, 20.254145157057792, -0.2554631179664284] (repeats identical: True)
* live context: [1121588.1421258526, 12.833560524741188, 20.25414515682496, -0.25546311819925904] (repeats identical: True)
* live scalarB: [1121588.1421258524, 12.833560524974018, 20.254145157057792, -0.2554631179664284] (repeats identical: True)

Relative difference to compiled scalarB (PV; DV01 entries relative to PV):

* compiled context: 2.08e-16, 2.08e-16, 2.08e-16, 2.08e-16
* compiled context_std: 9.97e-05, 3.61e-08, 1.49e-09, 1.06e-09
* compiled scalarA: 0.00e+00, 0.00e+00, 0.00e+00, 0.00e+00
* compiled scalarB: 0.00e+00, 0.00e+00, 0.00e+00, 0.00e+00
* export context: 2.08e-16, 2.08e-16, 2.08e-16, 2.08e-16
* export scalarB: 0.00e+00, 0.00e+00, 0.00e+00, 0.00e+00
* live context: 2.08e-16, 2.08e-16, 2.08e-16, 2.08e-16
* live scalarB: 0.00e+00, 0.00e+00, 0.00e+00, 0.00e+00

## Asset kernel on MarketContext (compiled): 10000 bonds, 314138 flows, 11 contexts in the risk set

min / median of the in-process minimum over fresh processes

| measure | ms | ns per flow |
|---|---:|---:|
| ctx_build | 0.0086 / 0.00875 |  |
| npv_table | 0.937 / 0.972 | 2.98 / 3.09 |
| ctx_plus_table_valuation | 1.06 / 1.11 |  |
| npv_interp | 27 / 28.2 | 86.1 / 89.7 |
| npv_table_disc_only | 0.937 / 0.995 | 2.98 / 3.17 |
| npv_interp_disc_only | 4.88 / 5.35 | 15.5 / 17 |
| npv_dates_spread | 34.7 / 37 | 111 / 118 |
| risk_11_contexts | 12.2 / 12.5 |  |

table vs per-flow interpolation, max relative difference: 0.0e+00; sum of five key-rate DV01s / parallel DV01 - 1: 2.7e-04

Uncompiled (plain Python), 1000 bonds, 30854 flows: npv_table 18.3 / 18.9 ms, ctx_build 0.125 / 0.129 ms, risk set 274 / 280 ms

## Scenario sets

* n_scen: 1000
* path_1ccy_standard_30: 0.987 ms (min) / 1.03 ms (median)
* path_2ccy_standard_30: 2.46 ms (min) / 2.57 ms (median)
* path_2ccy_standard_30_bytes: 865440
* path_1ccy_monthly_1201: 32.8 ms (min) / 40.1 ms (median)
* path_2ccy_monthly_1201: 78.2 ms (min) / 81.3 ms (median)
* path_2ccy_monthly_1201_bytes: 34646448
* dense_bytes_formula: 884672000
* write_seconds: 3.672277612000471
* file_bytes: 884686395
* mmap_path_read: 0.0313 ms (min) / 0.0327 ms (median)
* mmap_equals_generated: True
* make_context_mmap: 0.0127 ms (min) / 0.0134 ms (median)
* make_context_mmap_keyrate: 0.0206 ms (min) / 0.0216 ms (median)
* marketlib: /root/alm_build/x-mkt/ext/marketlib/context.cpython-313-x86_64-linux-gnu.so
* load_avg: 0.94873046875
