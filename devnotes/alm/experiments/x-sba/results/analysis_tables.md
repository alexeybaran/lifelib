
### Per-path requirements b* (bisection, rtol 1e-6, export; units 1e9)

| case | book | a_base | b_down | c_up | d_down_back | e_up_back | f_twist | g_twist | h_twist | i_twist | base | worst (path) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cert_kink | 500 | 3.277356 | 3.144755 | 3.400508 | 3.227720 | 3.329068 | 3.147598 | 3.398849 | 3.233436 | 3.320164 | 3.277356 | 3.400508 (c_up) |
| cert_kink | 5000 | 3.263521 | 3.137808 | 3.378720 | 3.217508 | 3.311318 | 3.140223 | 3.378847 | 3.220958 | 3.303853 | 3.263521 | 3.378847 (g_twist) |
| cert_kink_annual | 500 | 3.269636 | 3.134823 | 3.392988 | 3.219207 | 3.320907 | 3.136659 | 3.391737 | 3.225291 | 3.312063 | 3.269636 | 3.392988 (c_up) |
| cert_rebal | 500 | 3.311207 | 3.224844 | 3.404337 | 3.294485 | 3.334492 | 3.205621 | 3.416847 | 3.299917 | 3.326097 | 3.311207 | 3.416847 (g_twist) |
| hom0 | 500 | 3.664856 | 3.529231 | 3.795479 | 3.606535 | 3.729412 | 3.540488 | 3.786616 | 3.608945 | 3.718263 | 3.664856 | 3.795479 (c_up) |
| hom | 500 | 3.283560 | 3.174855 | 3.387531 | 3.233615 | 3.338551 | 3.181089 | 3.383335 | 3.241776 | 3.323335 | 3.283560 | 3.387531 (c_up) |
| hom_annual | 500 | 3.273518 | 3.158376 | 3.383611 | 3.226277 | 3.325940 | 3.165308 | 3.379215 | 3.229111 | 3.315782 | 3.273518 | 3.383611 (c_up) |
| hom_rebal | 500 | 3.322731 | 3.244254 | 3.409841 | 3.307465 | 3.365217 | 3.223797 | 3.423325 | 3.314461 | 3.336096 | 3.322731 | 3.423325 (g_twist) |
| hom_rebal | 5000 | 3.312667 | 3.228831 | 3.402621 | 3.300489 | 3.335617 | 3.213561 | 3.412120 | 3.298078 | 3.329038 | 3.312667 | 3.412120 (g_twist) |
| lots | 500 | 3.367778 | 3.336991 | 3.404986 | 3.317155 | 3.419515 | 3.306009 | 3.428283 | 3.386504 | 3.354650 | 3.367778 | 3.428283 (g_twist) |

Monthly vs annual trade/test step (relative change of b*, annual - monthly):

| strategy | book | per path (a..i) | worst-path change |
|---|---|---|---|
| cert_kink | 500 | -2.36e-03 -3.16e-03 -2.21e-03 -2.64e-03 -2.45e-03 -3.48e-03 -2.09e-03 -2.52e-03 -2.44e-03 | -2.21e-03 |
| hom | 500 | -3.06e-03 -5.19e-03 -1.16e-03 -2.27e-03 -3.78e-03 -4.96e-03 -1.22e-03 -3.91e-03 -2.27e-03 | -1.16e-03 |

### H5/H6 grids (export runtime; per case: 9 paths)

| case | book | bisect trials | fine-grid switches (max) | wide-grid switches (max) | max (bisect - least grid)/b | Brent min_liq trials (mean/max) | Brent min_dliq trials (mean/max) | dliq slope L/R (min-max) | secant-from-feasible rel err dliq (max abs) | load |
|---|---|---|---|---|---|---|---|---|---|---|
| cert_kink | 500 | 23 | 1 | 1 | 0.00e+00 | 11.4 / 13 | 8.0 / 9 | 0.930-1.142 | 1.4e-03 | 9.5 |
| cert_kink | 5000 | 23 | 1 | 1 | 0.00e+00 | 12.0 / 13 | 8.4 / 9 | 0.959-1.016 | 4.5e-04 | 7.4 |
| cert_kink_annual | 500 | 23 | 1 | 1 | 0.00e+00 | 11.8 / 13 | 8.0 / 9 | 0.935-1.098 | 1.0e-03 | 8.1 |
| cert_lin | 500 | 23 | 1 | 1 | 0.00e+00 | 11.3 / 13 | 8.0 / 9 | 0.928-1.098 | 1.3e-03 | 10.5 |
| cert_rebal | 500 | 23 | 1 | 1 | 0.00e+00 | 11.6 / 15 | 7.7 / 9 | 0.902-1.040 | 6.4e-04 | 8.3 |
| hom0 | 500 | 23 | 1 | 1 | 0.00e+00 | 11.9 / 15 | 6.3 / 8 | 0.966-1.035 | 2.6e-05 | 8.5 |
| hom | 500 | 23 | 1 | 1 | 0.00e+00 | 11.4 / 13 | 7.7 / 9 | 0.917-0.999 | 6.9e-05 | 8.5 |
| hom | 5000 | 23 | 1 | 1 | 0.00e+00 | 11.6 / 13 | 7.4 / 9 | 0.927-1.011 | 9.7e-05 | 8.4 |
| hom_annual | 500 | 23 | 1 | 1 | 0.00e+00 | 11.4 / 13 | 7.3 / 9 | 0.925-1.011 | 8.7e-05 | 7.8 |
| hom_rebal | 500 | 23 | 1 | 1 | 0.00e+00 | 11.2 / 13 | 7.7 / 9 | 0.898-0.998 | 3.5e-05 | 8.3 |
| hom_rebal | 5000 | 23 | 1 | 1 | 0.00e+00 | 11.2 / 13 | 7.8 / 9 | 0.898-0.998 | 1.1e-04 | 8.0 |
| lots | 500 | 23 | 15 | 3 | 1.00e-04 | 17.0 / 22 | 14.3 / 20 | 0.898-1.105 | 1.1e-03 | 8.6 |

Residual shape, grid_hom_5000.json, path 0 (b* = 3.263793e+09):

| b / b* | min_liq | min_dliq | min_cash |
|---|---|---|---|
| 0.000 | -3.9608e+10 | -3.6649e+09 | -3.961e+10 |
| 0.337 | -2.7453e+10 | -2.5402e+09 | -2.745e+10 |
| 0.674 | -1.4417e+10 | -1.3340e+09 | -1.442e+10 |
| 1.011 | 5.8067e+08 | 5.5259e+07 | 0.000e+00 |
| 1.347 | 4.1080e+09 | 1.6340e+09 | 0.000e+00 |
| 1.684 | 5.4409e+09 | 3.0611e+09 | 0.000e+00 |

near b*:

| b / b* | min_liq | min_dliq |
|---|---|---|
| 0.9500 | -2.5336e+09 | -2.3444e+08 |
| 0.9600 | -2.0572e+09 | -1.9035e+08 |
| 0.9700 | -1.5700e+09 | -1.4527e+08 |
| 0.9800 | -1.0682e+09 | -9.8838e+07 |
| 0.9900 | -5.4505e+08 | -5.0433e+07 |
| 1.0000 | 1.0443e+04 | 9.6625e+02 |
| 1.0100 | 5.5424e+08 | 5.2177e+07 |
| 1.0200 | 8.8573e+08 | 1.0398e+08 |
| 1.0300 | 1.1047e+09 | 1.5548e+08 |
| 1.0400 | 1.2784e+09 | 2.0674e+08 |
| 1.0500 | 1.4265e+09 | 2.5783e+08 |

### H7 memory (case cert_kink; fresh process per row)

| runtime | book | mode | trials/path | paths | peak RSS MB | RSS end MB | tracked arrays alive (n, MB) | Path items | Trial collect results | other retained | run s | load |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| export | 5000 | collect | 1 | 1 | 299 | 188 | 3, 68 | 1 | 2 | {} | 1.2 | 5.4 |
| export | 5000 | collect | 5 | 9 | 858 | 721 | 27, 613 | 9 | 90 | {} | 9.4 | 5.4 |
| export | 5000 | collect | 40 | 9 | 879 | 744 | 27, 613 | 9 | 720 | {} | 17.0 | 6.0 |
| export | 5000 | collect+del | 5 | 9 | 341 | 64 | 0, 0 | 0 | 90 | {} | 9.6 | 5.5 |
| export | 5000 | collect+del | 40 | 9 | 347 | 92 | 0, 0 | 0 | 720 | {} | 17.2 | 5.9 |
| export | 5000 | direct | 5 | 2 | 537 | 511 | 6006, 463 | 2 | 0 | {} | 1.9 | 6.0 |
| export | 5000 | direct | 40 | 2 | 2827 | 2828 | 48006, 2748 | 2 | 0 | {} | 5.6 | 6.1 |
| export | 5000 | direct+del | 5 | 9 | 349 | 245 | 0, 0 | 0 | 0 | {} | 7.7 | 5.8 |
| export | 5000 | direct+del | 40 | 9 | 554 | 555 | 0, 0 | 0 | 0 | {} | 19.7 | 6.2 |
| export | 5000 | handle | 5 | 9 | 855 | 719 | 27, 613 | 0 | 0 | {"PathH": {"items": 0, "collect_results": 18}, "TrialH": {"items": 0, "collect_results": 90}} | 8.5 | 5.6 |
| export | 5000 | handle | 40 | 9 | 869 | 734 | 27, 613 | 0 | 0 | {"PathH": {"items": 0, "collect_results": 18}, "TrialH": {"items": 0, "collect_results": 720}} | 16.9 | 5.9 |
| export | 5000 | handle+clear | 5 | 9 | 334 | 64 | 0, 0 | 0 | 0 | {"PathH": {"items": 0, "collect_results": 18}} | 10.0 | 5.7 |
| export | 5000 | handle+clear | 40 | 9 | 343 | 92 | 0, 0 | 0 | 0 | {"PathH": {"items": 0, "collect_results": 18}} | 18.8 | 6.1 |
| export | 5000 | lockstep | 5 | 9 | 858 | 749 | 27, 613 | 9 | 0 | {"Trial2": {"items": 0, "collect_results": 10}} | 9.5 | 5.7 |
| export | 5000 | lockstep | 40 | 9 | 845 | 753 | 27, 613 | 9 | 0 | {"Trial2": {"items": 0, "collect_results": 80}} | 14.0 | 6.1 |
| live | 5000 | collect | 1 | 1 | 317 | 205 | 3, 68 | 1 | 1 | {} | 1.4 | 7.7 |
| live | 5000 | collect | 5 | 9 | 880 | 744 | 27, 613 | 9 | 45 | {} | 15.1 | 7.7 |
| live | 5000 | collect | 40 | 9 | 897 | 762 | 27, 613 | 9 | 360 | {} | 31.5 | 7.4 |
| live | 5000 | collect+del | 5 | 9 | 351 | 130 | 0, 0 | 0 | 0 | {} | 12.0 | 8.4 |
| live | 5000 | collect+del | 40 | 9 | 357 | 132 | 0, 0 | 0 | 0 | {} | 31.5 | 6.7 |
| live | 5000 | direct | 5 | 2 | 576 | 574 | 6006, 463 | 2 | 0 | {} | 3.0 | 7.6 |
| live | 5000 | direct | 40 | 2 | 3215 | 3216 | 48006, 2748 | 2 | 0 | {} | 11.1 | 5.6 |
| live | 5000 | direct+del | 5 | 9 | 359 | 158 | 0, 0 | 0 | 0 | {} | 14.3 | 8.0 |
| live | 5000 | direct+del | 40 | 9 | 371 | 164 | 0, 0 | 0 | 0 | {} | 52.2 | 5.4 |
| live | 5000 | handle | 5 | 9 | 884 | 747 | 27, 613 | 0 | 0 | {"PathH": {"items": 0, "collect_results": 9}, "TrialH": {"items": 0, "collect_results": 45}} | 12.8 | 8.2 |
| live | 5000 | handle | 40 | 9 | 896 | 762 | 27, 613 | 0 | 0 | {"PathH": {"items": 0, "collect_results": 9}, "TrialH": {"items": 0, "collect_results": 360}} | 26.9 | 5.6 |
| live | 5000 | handle+clear | 5 | 9 | 351 | 81 | 0, 0 | 0 | 0 | {} | 13.0 | 8.1 |
| live | 5000 | handle+clear | 40 | 9 | 359 | 109 | 0, 0 | 0 | 0 | {} | 26.0 | 5.5 |
| live | 5000 | lockstep | 5 | 9 | 876 | 767 | 27, 613 | 9 | 0 | {"Trial2": {"items": 0, "collect_results": 5}} | 10.9 | 8.2 |
| live | 5000 | lockstep | 40 | 9 | 875 | 782 | 27, 613 | 9 | 0 | {"Trial2": {"items": 0, "collect_results": 40}} | 31.2 | 6.0 |

### Timing (taskset -c 0; fresh process per repeat)

| runtime | case | repeats | trial min ms | trial median ms (median of runs) | path prep ms (median) | direct-access trial ms (median) | load range |
|---|---|---|---|---|---|---|---|
| compiled | cert_kink | 7 | 11.5 | 17.4 | 299 | 37.5 | 2.1-4.7 |
| compiled | hom | 7 | 7.1 | 8.5 | 294 | 9.2 | 2.1-4.7 |
| export | cert_kink | 7 | 13.4 | 19.0 | 340 | 49.6 | 2.1-4.8 |
| export | hom | 7 | 7.8 | 9.3 | 309 | 21.8 | 2.1-4.7 |
| live | cert_kink | 7 | 32.7 | 45.1 | 413 | 78.8 | 2.1-4.8 |
| live | hom | 7 | 28.9 | 35.3 | 285 | 44.0 | 2.1-4.8 |

| runtime | case | method | repeats | trials (9 paths) | total s min / median | prep s (median) | prep fraction | s per path (median) | ms per trial (median) | load range |
|---|---|---|---|---|---|---|---|---|---|---|
| compiled | cert_kink | m0 | 7 | 207 | 9.38 / 10.08 | 2.81 | 28% | 1.12 | 34.9 | 2.1-3.8 |
| compiled | hom | m2 | 7 | 67 | 3.34 / 3.55 | 2.75 | 77% | 0.39 | 10.7 | 2.1-3.8 |
| export | cert_kink | m0 | 7 | 207 | 9.32 / 10.96 | 2.99 | 27% | 1.22 | 37.2 | 2.1-3.7 |
| export | hom | m2 | 7 | 67 | 3.39 / 3.61 | 2.76 | 76% | 0.40 | 12.0 | 2.1-3.8 |
| live | cert_kink | m0 | 7 | 207 | 15.71 / 16.57 | 3.15 | 19% | 1.84 | 65.4 | 2.2-3.6 |
| live | hom | m2 | 7 | 67 | 4.71 / 5.62 | 2.95 | 52% | 0.62 | 37.5 | 2.1-3.7 |

### Independent replay (oracle.py)

| source | strategy | paths | feasible at b* | infeasible at b*(1-1e-6) | max |model-oracle| min_liq / b* |
|---|---|---|---|---|---|
| solve_export_cert_kink_500.json | 0 | 9 | 9/9 | 9/9 | 8.1e-15 |
| solve_export_cert_kink_5000.json | 0 | 9 | 9/9 | 9/9 | 2.0e-15 |
| solve_export_cert_kink_annual_500.json | 0 | 9 | 9/9 | 9/9 | 6.6e-15 |
| solve_export_cert_rebal_500.json | 0 | 9 | 9/9 | 9/9 | 8.4e-15 |
| solve_export_hom0_500.json | 1 | 9 | 9/9 | 9/9 | 3.4e-15 |
| solve_export_hom_500.json | 1 | 9 | 9/9 | 9/9 | 2.6e-15 |
| solve_export_hom_annual_500.json | 1 | 9 | 9/9 | 9/9 | 3.9e-15 |
| solve_export_hom_rebal_500.json | 1 | 9 | 9/9 | 9/9 | 7.8e-15 |
| solve_export_hom_rebal_5000.json | 1 | 9 | 9/9 | 9/9 | 1.4e-14 |
| solve_export_lots_500.json | 2 | 9 | 9/9 | 9/9 | 3.0e-15 |
