## cpp, 1 worker, f64, timing book (DV01 twins1050): best of the interleaved runs, s (median)

| model | change | A | B | best | median | rounds | verdict |
|---|---|---|---|---|---|---|---|
| myga | cache (i) alone | 0.5502 (0.5539) | 0.2713 (0.2760) | -50.7% | -50.2% | 5 | B faster |
| ulsg | cache (i) alone | 0.3680 (0.3746) | 0.2214 (0.2291) | -39.8% | -38.8% | 5 | B faster |
| va | cache (i) alone | 0.6302 (0.6460) | 0.4518 (0.4612) | -28.3% | -28.6% | 5 | B faster |
| dv01 | cache (i) alone | 2.7651 (2.8037) | 1.9286 (1.9420) | -30.3% | -30.7% | 5 | B faster |
| myga | hist (ii) alone | 0.5433 (0.5507) | 0.5632 (0.5660) | +3.7% | +2.8% | 5 | B slower |
| ulsg | hist (ii) alone | 0.3707 (0.3785) | 0.3679 (0.3773) | -0.7% | -0.3% | 10 | equal |
| va | hist (ii) alone | 0.6312 (0.6513) | 0.5749 (0.5853) | -8.9% | -10.1% | 5 | B faster |
| dv01 | hist (ii) alone | 2.7989 (2.8373) | 2.8745 (2.8815) | +2.7% | +1.6% | 5 | B slower |
| myga | both | 0.5500 (0.5566) | 0.2751 (0.2805) | -50.0% | -49.6% | 5 | B faster |
| ulsg | both | 0.3804 (0.3833) | 0.2253 (0.2324) | -40.8% | -39.4% | 5 | B faster |
| va | both | 0.6496 (0.6546) | 0.4393 (0.4454) | -32.4% | -32.0% | 5 | B faster |
| dv01 | both | 2.7892 (2.8240) | 1.9513 (1.9695) | -30.0% | -30.3% | 5 | B faster |
| myga | hist on top of cache | 0.2793 (0.2837) | 0.2815 (0.2856) | +0.8% | +0.7% | 15 | equal |
| ulsg | hist on top of cache | 0.2276 (0.2311) | 0.2293 (0.2318) | +0.7% | +0.3% | 5 | equal |
| va | hist on top of cache | 0.4661 (0.4670) | 0.4302 (0.4360) | -7.7% | -6.6% | 5 | B faster |
| dv01 | hist on top of cache | 1.9420 (1.9760) | 1.9527 (1.9686) | +0.6% | -0.4% | 5 | equal |

## cpp main vs both, 8 and 16 workers, 100,000 (DV01 twins1050), f64

| model | workers | main s | both s | best | median | policies/s main | policies/s both |
|---|---|---|---|---|---|---|---|
| myga | 8 | 0.8708 | 0.4238 | -51.3% | -50.9% | 114,833 | 235,949 |
| ulsg | 8 | 0.7194 | 0.4560 | -36.6% | -36.8% | 139,012 | 219,298 |
| va | 8 | 1.7275 | 1.2358 | -28.5% | -28.6% | 57,888 | 80,921 |
| dv01 | 8 | 0.4610 | 0.3304 | -28.3% | -28.5% | 2,277 | 3,178 |
| myga | 16 | 0.5577 | 0.2961 | -46.9% | -47.6% | 179,295 | 337,696 |
| ulsg | 16 | 0.4792 | 0.3043 | -36.5% | -35.3% | 208,683 | 328,633 |
| va | 16 | 1.2106 | 0.9418 | -22.2% | -22.2% | 82,603 | 106,181 |
| dv01 | 16 | 0.3415 | 0.2441 | -28.5% | -29.0% | 3,075 | 4,301 |

## cpp and dotnet side by side, f64: policies per second (best run) and dotnet's share of cpp (dotnet rate / cpp rate)

| model | book | workers | cpp main | cpp with | dotnet main | dotnet with | dotnet/cpp without | dotnet/cpp with |
|---|---|---|---|---|---|---|---|---|
| myga | timing | 1 | 20,364 | 40,716 | 10,158 | 16,152 | 50% | 40% |
| ulsg | timing | 1 | 23,658 | 39,946 | 9,740 | 15,076 | 41% | 38% |
| va | timing | 1 | 10,232 | 15,130 | 4,203 | 4,365 | 41% | 29% |
| dv01 | twins1050 | 1 | 376 | 538 | 227 | 298 | 60% | 55% |
| myga | 100,000 | 8 | 114,833 | 235,949 | 61,659 | 96,351 | 54% | 41% |
| ulsg | 100,000 | 8 | 139,012 | 219,298 | 59,178 | 86,388 | 43% | 39% |
| va | 100,000 | 8 | 57,888 | 80,921 | 23,046 | 24,845 | 40% | 31% |
| dv01 | twins1050 | 8 | 2,277 | 3,178 | 1,413 | 1,839 | 62% | 58% |
| myga | 100,000 | 16 | 179,295 | 337,696 | 90,157 | 131,041 | 50% | 39% |
| ulsg | 100,000 | 16 | 208,683 | 328,633 | 85,898 | 117,423 | 41% | 36% |
| va | 100,000 | 16 | 82,603 | 106,181 | 31,053 | 32,491 | 38% | 31% |
| dv01 | twins1050 | 16 | 3,075 | 4,301 | 2,137 | 2,618 | 70% | 61% |

The 1-worker rows: cpp and dotnet timed in the same session (programs closed). The 8- and 16-worker dotnet columns: dotnet-speed's json/final.json (an earlier session, same machine settings); the cpp ones: this session.
