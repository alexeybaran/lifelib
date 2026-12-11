# Output agreement

Worst relative difference |a - b| / |b| over all values, where it is, and how many values are bit-equal; `bit-identical` when every value is. Built from the output files the run keeps on disk.

## myga

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|
| julia | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,375/110,880 bit-equal) |
| julia | loop | f64 | timing | myga_totals.bin | 2.97e-13 at mgsv_pp month 332 (3,350/7,920 bit-equal) |
| julia | loop | f64 | 100000 | totals_100000.bin | 2.10e-13 at pols_lapse month 85 (2,959/7,920 bit-equal) |
| julia | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| julia | loop | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 178 (2,952/7,920 bit-equal) |
| julia | gpu | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,401/110,880 bit-equal) |
| julia | gpu | f64 | 100000 | totals_100000.bin | 5.65e-14 at claims_death month 39 (2,976/7,920 bit-equal) |
| julia | gpu | f64 | 1000000 | totals_1000000.bin | 5.59e-14 at claims_death month 42 (2,977/7,920 bit-equal) |
| julia | gpu | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| julia | gpu | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| julia | gpu | f32 | 1000000 | totals_1000000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| rust | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| rust | loop | f64 | timing | myga_totals.bin | 2.97e-13 at mgsv_pp month 332 (3,351/7,920 bit-equal) |
| rust | loop | f64 | 100000 | totals_100000.bin | 1.11e-13 at av_pp month 345 (2,961/7,920 bit-equal) |
| rust | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| rust | loop | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| rust | gpu | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,401/110,880 bit-equal) |
| rust | gpu | f64 | 100000 | totals_100000.bin | 5.82e-14 at claims_death month 43 (2,971/7,920 bit-equal) |
| rust | gpu | f64 | 1000000 | totals_1000000.bin | 6.11e-14 at claims_death month 482 (2,962/7,920 bit-equal) |
| rust | gpu | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| rust | gpu | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| rust | gpu | f32 | 1000000 | totals_1000000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| dotnet | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,375/110,880 bit-equal) |
| dotnet | loop | f64 | timing | myga_totals.bin | 2.97e-13 at mgsv_pp month 332 (3,350/7,920 bit-equal) |
| dotnet | loop | f64 | 100000 | totals_100000.bin | 1.11e-13 at av_pp month 345 (2,963/7,920 bit-equal) |
| dotnet | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| dotnet | loop | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 178 (2,952/7,920 bit-equal) |
| dotnet | gpu | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,401/110,880 bit-equal) |
| dotnet | gpu | f64 | 100000 | totals_100000.bin | 5.78e-14 at claims_death month 40 (2,975/7,920 bit-equal) |
| dotnet | gpu | f64 | 1000000 | totals_1000000.bin | 5.90e-14 at claims_death month 42 (2,974/7,920 bit-equal) |
| dotnet | gpu | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| dotnet | gpu | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| dotnet | gpu | f32 | 1000000 | totals_1000000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| codon | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| codon | loop | f64 | timing | myga_totals.bin | 2.97e-13 at mgsv_pp month 332 (3,351/7,920 bit-equal) |
| codon | loop | f64 | 100000 | totals_100000.bin | 1.12e-13 at av_pp month 345 (2,964/7,920 bit-equal) |
| codon | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| codon | loop | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| codon | gpu | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,401/110,880 bit-equal) |
| codon | gpu | f64 | 100000 | totals_100000.bin | 6.05e-14 at claims_death month 43 (2,965/7,920 bit-equal) |
| codon | gpu | f64 | 1000000 | totals_1000000.bin | 6.11e-14 at claims_death month 482 (2,964/7,920 bit-equal) |
| codon | gpu | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| codon | gpu | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| codon | gpu | f32 | 1000000 | totals_1000000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| mojo | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| mojo | loop | f64 | timing | myga_totals.bin | 2.97e-13 at mgsv_pp month 332 (3,351/7,920 bit-equal) |
| mojo | loop | f64 | 100000 | totals_100000.bin | 1.12e-13 at av_pp month 345 (2,969/7,920 bit-equal) |
| mojo | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| mojo | loop | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| mojo | gpu | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,387/110,880 bit-equal) |
| mojo | gpu | f64 | 100000 | totals_100000.bin | 5.79e-14 at claims_death month 42 (2,968/7,920 bit-equal) |
| mojo | gpu | f64 | 1000000 | totals_1000000.bin | 5.77e-14 at claims_death month 42 (2,964/7,920 bit-equal) |
| mojo | gpu | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| mojo | gpu | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| mojo | gpu | f32 | 1000000 | totals_1000000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| cpp | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| cpp | loop | f64 | timing | myga_totals.bin | 2.97e-13 at mgsv_pp month 332 (3,351/7,920 bit-equal) |
| cpp | loop | f64 | 100000 | totals_100000.bin | 1.12e-13 at av_pp month 345 (2,961/7,920 bit-equal) |
| cpp | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| cpp | loop | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| cpp | gpu | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,401/110,880 bit-equal) |
| cpp | gpu | f64 | 100000 | totals_100000.bin | 6.04e-14 at claims_death month 42 (2,962/7,920 bit-equal) |
| cpp | gpu | f64 | 1000000 | totals_1000000.bin | 5.84e-14 at claims_death month 42 (2,967/7,920 bit-equal) |
| cpp | gpu | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| cpp | gpu | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| cpp | gpu | f32 | 1000000 | totals_1000000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| jax | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,411/110,880 bit-equal) |
| jax | loop | f64 | timing | myga_totals.bin | 1.87e-13 at mgsv_pp month 397 (2,959/7,920 bit-equal) |
| jax | loop | f64 | 100000 | totals_100000.bin | 5.89e-14 at claims_death month 40 (2,973/7,920 bit-equal) |
| jax | loop | f64 | 25000 | totals_25000.bin | 5.59e-14 at claims_death month 39 (2,969/7,920 bit-equal) |
| jax | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| jax | loop | f32 | 25000 | totals_25000.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| jax | gpu | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,366/110,880 bit-equal) |
| jax | gpu | f64 | 100000 | totals_100000.bin | 5.61e-14 at claims_death month 39 (2,982/7,920 bit-equal) |
| jax | gpu | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| jax | gpu | f32 | 100000 | totals_100000.bin | 1.27e-04 at mva_pp month 178 (2,952/7,920 bit-equal) |
| jax | gpu | f32 | 1000000 | totals_1000000.bin | 1.27e-04 at mva_pp month 178 (2,952/7,920 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|
| julia | f64 | shipped | myga_results.bin | 2.36e-15 at net_cf month 478 policy 3 (78,350/110,880 bit-equal) |
| julia | f64 | 100000 | totals_100000.bin | 2.11e-13 at pols_lapse month 85 (2,965/7,920 bit-equal) |
| julia | f32 | shipped | myga_results.bin | 2.33e-06 at net_cf month 397 policy 10 (73,805/110,880 bit-equal) |
| julia | f32 | 100000 | totals_100000.bin | 1.88e-06 at claims_death month 481 (2,955/7,920 bit-equal) |
| rust | f64 | shipped | myga_results.bin | 1.55e-15 at mva_pp month 41 policy 3 (109,986/110,880 bit-equal) |
| rust | f64 | 100000 | totals_100000.bin | 1.08e-13 at pols_if month 134 (2,973/7,920 bit-equal) |
| rust | f32 | shipped | myga_results.bin | 2.25e-06 at net_cf month 414 policy 6 (78,378/110,880 bit-equal) |
| rust | f32 | 100000 | totals_100000.bin | 1.88e-06 at claims_death month 481 (2,959/7,920 bit-equal) |
| dotnet | f64 | shipped | myga_results.bin | 2.36e-15 at net_cf month 478 policy 3 (77,089/110,880 bit-equal) |
| dotnet | f64 | 100000 | totals_100000.bin | 1.07e-13 at pols_if month 134 (2,965/7,920 bit-equal) |
| dotnet | f32 | shipped | myga_results.bin | 2.33e-06 at net_cf month 397 policy 10 (73,804/110,880 bit-equal) |
| dotnet | f32 | 100000 | totals_100000.bin | 1.88e-06 at claims_death month 481 (2,955/7,920 bit-equal) |
| codon | f64 | shipped | myga_results.bin | 1.55e-15 at mva_pp month 41 policy 3 (109,987/110,880 bit-equal) |
| codon | f64 | 100000 | totals_100000.bin | 1.08e-13 at pols_if month 134 (2,969/7,920 bit-equal) |
| codon | f32 | shipped | myga_results.bin | 2.25e-06 at net_cf month 414 policy 6 (78,319/110,880 bit-equal) |
| codon | f32 | 100000 | totals_100000.bin | 1.88e-06 at claims_death month 481 (2,959/7,920 bit-equal) |
| mojo | f64 | shipped | myga_results.bin | 7.88e-16 at mva_pp month 26 policy 3 (99,755/110,880 bit-equal) |
| mojo | f64 | 100000 | totals_100000.bin | 1.07e-13 at pols_if month 134 (2,967/7,920 bit-equal) |
| mojo | f32 | shipped | myga_results.bin | 4.62e-07 at claims_death month 421 policy 2 (103,427/110,880 bit-equal) |
| mojo | f32 | 100000 | totals_100000.bin | 4.01e-07 at claims_death month 421 (2,963/7,920 bit-equal) |
| cpp | f64 | shipped | myga_results.bin | 1.55e-15 at mva_pp month 41 policy 3 (110,014/110,880 bit-equal) |
| cpp | f64 | 100000 | totals_100000.bin | 1.06e-13 at pols_if month 134 (2,971/7,920 bit-equal) |
| cpp | f32 | shipped | myga_results.bin | 2.25e-06 at net_cf month 414 policy 6 (78,381/110,880 bit-equal) |
| cpp | f32 | 100000 | totals_100000.bin | 1.88e-06 at claims_death month 481 (2,959/7,920 bit-equal) |
| jax | f64 | shipped | myga_results.bin | 2.36e-15 at net_cf month 478 policy 3 (77,793/110,880 bit-equal) |
| jax | f64 | 100000 | totals_100000.bin | 7.38e-15 at claims_lapse month 141 (3,194/7,920 bit-equal) |
| jax | f32 | shipped | myga_results.bin | 2.50e-06 at mva_pp month 53 policy 3 (72,100/110,880 bit-equal) |

### (c) platform against platform, f64 (row against column)

loop, shipped, myga_results.bin:

| | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| julia | = | 2.4e-15 | bit-identical | 2.4e-15 | 2.4e-15 | 2.4e-15 | 2.4e-15 |
| rust | 2.4e-15 | = | 2.4e-15 | 3.1e-16 | bit-identical | 2.6e-16 | 1.3e-15 |
| dotnet | bit-identical | 2.4e-15 | = | 2.4e-15 | 2.4e-15 | 2.4e-15 | 2.4e-15 |
| codon | 2.4e-15 | 3.1e-16 | 2.4e-15 | = | 3.1e-16 | 3.1e-16 | 1.3e-15 |
| mojo | 2.4e-15 | bit-identical | 2.4e-15 | 3.1e-16 | = | 2.6e-16 | 1.3e-15 |
| cpp | 2.4e-15 | 2.6e-16 | 2.4e-15 | 3.1e-16 | 2.6e-16 | = | 1.3e-15 |
| jax | 2.4e-15 | 1.3e-15 | 2.4e-15 | 1.3e-15 | 1.3e-15 | 1.3e-15 | = |

gpu, shipped, myga_results.bin:

| | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| julia | = | 1.4e-15 | 1.4e-15 | 1.4e-15 | 1.5e-15 | 1.4e-15 | 2.4e-15 |
| rust | 1.4e-15 | = | bit-identical | 2.6e-16 | 1.5e-15 | 2.6e-16 | 2.4e-15 |
| dotnet | 1.4e-15 | bit-identical | = | 2.6e-16 | 1.5e-15 | 2.6e-16 | 2.4e-15 |
| codon | 1.4e-15 | 2.6e-16 | 2.6e-16 | = | 1.5e-15 | bit-identical | 2.4e-15 |
| mojo | 1.5e-15 | 1.5e-15 | 1.5e-15 | 1.5e-15 | = | 1.5e-15 | 2.4e-15 |
| cpp | 1.4e-15 | 2.6e-16 | 2.6e-16 | bit-identical | 1.5e-15 | = | 2.4e-15 |
| jax | 2.4e-15 | 2.4e-15 | 2.4e-15 | 2.4e-15 | 2.4e-15 | 2.4e-15 | = |

### (d) recursive against loop f64, shipped book

- julia myga_results.bin: 7.57e-14 at claims_death month 23 policy 1 (55,375/110,880 bit-equal)
- rust myga_results.bin: 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal)
- dotnet myga_results.bin: 7.57e-14 at claims_death month 23 policy 1 (55,375/110,880 bit-equal)
- codon myga_results.bin: 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal)
- mojo myga_results.bin: 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal)
- incumbent myga_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## ulsg

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|
| julia | loop | f64 | 100000 | totals_100000.bin | 1.67e-11 at sg_pp month 111 (6,203/11,355 bit-equal) |
| julia | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (90,570/102,195 bit-equal) |
| julia | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at claims_lapse month 268 (8,259/11,355 bit-equal) |
| julia | loop | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| julia | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| julia | gpu | f64 | 100000 | totals_100000.bin | 1.32e-12 at sg_pp month 111 (6,324/11,355 bit-equal) |
| julia | gpu | f64 | 1000000 | totals_1000000.bin | 1.56e-12 at sg_pp month 111 (6,297/11,355 bit-equal) |
| julia | gpu | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,571/102,195 bit-equal) |
| julia | gpu | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| julia | gpu | f32 | 1000000 | totals_1000000.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| julia | gpu | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| rust | loop | f64 | 100000 | totals_100000.bin | 1.32e-13 at net_cf month 324 (6,208/11,355 bit-equal) |
| rust | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,573/102,195 bit-equal) |
| rust | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at claims_lapse month 268 (8,001/11,355 bit-equal) |
| rust | loop | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| rust | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| rust | gpu | f64 | 100000 | totals_100000.bin | 3.70e-12 at sg_pp month 111 (6,260/11,355 bit-equal) |
| rust | gpu | f64 | 1000000 | totals_1000000.bin | 4.41e-13 at sg_pp month 110 (6,234/11,355 bit-equal) |
| rust | gpu | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,570/102,195 bit-equal) |
| rust | gpu | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| rust | gpu | f32 | 1000000 | totals_1000000.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| rust | gpu | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| dotnet | loop | f64 | 100000 | totals_100000.bin | 1.48e-13 at sg_pp month 111 (6,202/11,355 bit-equal) |
| dotnet | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (90,570/102,195 bit-equal) |
| dotnet | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at claims_lapse month 268 (8,259/11,355 bit-equal) |
| dotnet | loop | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| dotnet | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| dotnet | gpu | f64 | 100000 | totals_100000.bin | 2.28e-12 at sg_pp month 111 (6,255/11,355 bit-equal) |
| dotnet | gpu | f64 | 1000000 | totals_1000000.bin | 1.30e-12 at sg_pp month 111 (6,227/11,355 bit-equal) |
| dotnet | gpu | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,570/102,195 bit-equal) |
| dotnet | gpu | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| dotnet | gpu | f32 | 1000000 | totals_1000000.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| dotnet | gpu | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| codon | loop | f64 | 100000 | totals_100000.bin | 1.43e-13 at sg_pp month 111 (6,198/11,355 bit-equal) |
| codon | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,570/102,195 bit-equal) |
| codon | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at claims_lapse month 268 (7,999/11,355 bit-equal) |
| codon | loop | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| codon | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| codon | gpu | f64 | 100000 | totals_100000.bin | 2.58e-12 at sg_pp month 111 (6,267/11,355 bit-equal) |
| codon | gpu | f64 | 1000000 | totals_1000000.bin | 1.03e-12 at sg_pp month 111 (6,242/11,355 bit-equal) |
| codon | gpu | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,573/102,195 bit-equal) |
| codon | gpu | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| codon | gpu | f32 | 1000000 | totals_1000000.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| codon | gpu | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| mojo | loop | f64 | 100000 | totals_100000.bin | 1.35e-13 at net_cf month 324 (6,201/11,355 bit-equal) |
| mojo | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,573/102,195 bit-equal) |
| mojo | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at claims_lapse month 268 (8,001/11,355 bit-equal) |
| mojo | loop | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| mojo | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| mojo | gpu | f64 | 100000 | totals_100000.bin | 1.02e-01 at sg_pp month 111 (6,241/11,355 bit-equal) |
| mojo | gpu | f64 | 1000000 | totals_1000000.bin | 1.04e-01 at sg_pp month 111 (6,236/11,355 bit-equal) |
| mojo | gpu | f64 | shipped | unseen_results.bin | 4.18e-02 at sg_pp month 80 policy 0 (87,989/102,195 bit-equal) |
| mojo | gpu | f32 | 100000 | totals_100000.bin | 1.02e-01 at sg_pp month 111 (6,184/11,355 bit-equal) |
| mojo | gpu | f32 | 1000000 | totals_1000000.bin | 1.04e-01 at sg_pp month 111 (6,184/11,355 bit-equal) |
| mojo | gpu | f32 | shipped | unseen_results.bin | 4.18e-02 at sg_pp month 80 policy 0 (81,834/102,195 bit-equal) |
| cpp | loop | f64 | 100000 | totals_100000.bin | 1.35e-13 at net_cf month 324 (6,198/11,355 bit-equal) |
| cpp | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,568/102,195 bit-equal) |
| cpp | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at claims_lapse month 268 (7,999/11,355 bit-equal) |
| cpp | loop | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| cpp | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| cpp | gpu | f64 | 100000 | totals_100000.bin | 7.46e-13 at sg_pp month 111 (6,259/11,355 bit-equal) |
| cpp | gpu | f64 | 1000000 | totals_1000000.bin | 7.44e-13 at sg_pp month 111 (6,265/11,355 bit-equal) |
| cpp | gpu | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,573/102,195 bit-equal) |
| cpp | gpu | f32 | 100000 | totals_100000.bin | 6.19e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| cpp | gpu | f32 | 1000000 | totals_1000000.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| cpp | gpu | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| jax | loop | f64 | 100000 | totals_100000.bin | 5.00e-13 at sg_pp month 111 (6,298/11,355 bit-equal) |
| jax | loop | f64 | 25000 | totals_25000.bin | 9.10e-13 at sg_pp month 111 (6,390/11,355 bit-equal) |
| jax | loop | f64 | shipped | unseen_results.bin | 8.08e-12 at mth_deduction_forgone_pp month 250 policy 2 (86,118/102,195 bit-equal) |
| jax | loop | f64 | timing | unseen_totals.bin | 9.25e-13 at sg_pp month 111 (6,197/11,355 bit-equal) |
| jax | loop | f32 | 25000 | totals_25000.bin | 5.79e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| jax | loop | f32 | shipped | unseen_results.bin | 7.04e-04 at mth_deduction_forgone_pp month 244 policy 1 (81,834/102,195 bit-equal) |
| jax | gpu | f64 | 100000 | totals_100000.bin | 2.23e-13 at sg_pp month 111 (6,580/11,355 bit-equal) |
| jax | gpu | f64 | shipped | unseen_results.bin | 8.08e-12 at mth_deduction_forgone_pp month 250 policy 2 (86,410/102,195 bit-equal) |
| jax | gpu | f32 | 100000 | totals_100000.bin | 5.72e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| jax | gpu | f32 | 1000000 | totals_1000000.bin | 5.79e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| jax | gpu | f32 | shipped | unseen_results.bin | 7.04e-04 at mth_deduction_forgone_pp month 244 policy 1 (81,834/102,195 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|
| julia | f64 | 100000 | totals_100000.bin | 1.54e-11 at sg_pp month 111 (6,200/11,355 bit-equal) |
| julia | f64 | shipped | unseen_results.bin | 1.05e-13 at sg_pp month 631 policy 2 (100,037/102,195 bit-equal) |
| julia | f32 | 100000 | totals_100000.bin | 1.17e-05 at net_cf month 349 (6,185/11,355 bit-equal) |
| julia | f32 | shipped | unseen_results.bin | 4.94e-06 at net_cf month 204 policy 5 (95,967/102,195 bit-equal) |
| rust | f64 | 100000 | totals_100000.bin | 3.57e-12 at sg_pp month 111 (6,207/11,355 bit-equal) |
| rust | f64 | shipped | unseen_results.bin | 1.24e-15 at expenses month 676 policy 2 (100,821/102,195 bit-equal) |
| rust | f32 | 100000 | totals_100000.bin | 1.36e-06 at net_cf month 0 (6,193/11,355 bit-equal) |
| rust | f32 | shipped | unseen_results.bin | 5.13e-07 at net_cf month 468 policy 1 (100,718/102,195 bit-equal) |
| dotnet | f64 | 100000 | totals_100000.bin | 2.13e-12 at sg_pp month 111 (6,203/11,355 bit-equal) |
| dotnet | f64 | shipped | unseen_results.bin | 1.05e-13 at sg_pp month 631 policy 2 (99,783/102,195 bit-equal) |
| dotnet | f32 | 100000 | totals_100000.bin | 1.17e-05 at net_cf month 349 (6,185/11,355 bit-equal) |
| dotnet | f32 | shipped | unseen_results.bin | 4.94e-06 at net_cf month 204 policy 5 (95,784/102,195 bit-equal) |
| codon | f64 | 100000 | totals_100000.bin | 2.44e-12 at sg_pp month 111 (6,206/11,355 bit-equal) |
| codon | f64 | shipped | unseen_results.bin | 1.22e-15 at claims_death month 680 policy 2 (100,823/102,195 bit-equal) |
| codon | f32 | 100000 | totals_100000.bin | 1.36e-06 at net_cf month 0 (6,195/11,355 bit-equal) |
| codon | f32 | shipped | unseen_results.bin | 5.13e-07 at net_cf month 468 policy 1 (101,204/102,195 bit-equal) |
| mojo | f64 | 100000 | totals_100000.bin | 1.02e-01 at sg_pp month 111 (6,205/11,355 bit-equal) |
| mojo | f64 | shipped | unseen_results.bin | 4.18e-02 at sg_pp month 80 policy 0 (96,240/102,195 bit-equal) |
| mojo | f32 | 100000 | totals_100000.bin | 1.02e-01 at sg_pp month 111 (6,187/11,355 bit-equal) |
| mojo | f32 | shipped | unseen_results.bin | 4.18e-02 at sg_pp month 80 policy 0 (97,123/102,195 bit-equal) |
| cpp | f64 | 100000 | totals_100000.bin | 6.30e-13 at sg_pp month 111 (6,203/11,355 bit-equal) |
| cpp | f64 | shipped | unseen_results.bin | 1.22e-15 at claims_death month 680 policy 2 (100,820/102,195 bit-equal) |
| cpp | f32 | 100000 | totals_100000.bin | 1.36e-06 at net_cf month 0 (6,193/11,355 bit-equal) |
| cpp | f32 | shipped | unseen_results.bin | 5.13e-07 at net_cf month 468 policy 1 (100,714/102,195 bit-equal) |
| jax | f64 | 100000 | totals_100000.bin | 2.77e-13 at sg_pp month 111 (6,477/11,355 bit-equal) |
| jax | f64 | shipped | unseen_results.bin | 7.26e-14 at sg_pp month 599 policy 2 (99,645/102,195 bit-equal) |
| jax | f32 | shipped | unseen_results.bin | 8.49e-06 at sg_pp month 80 policy 0 (96,040/102,195 bit-equal) |

### (c) platform against platform, f64 (row against column)

loop, shipped, unseen_results.bin:

| | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| julia | = | 1.0e-13 | 3.0e-16 | 1.0e-13 | 1.0e-13 | 1.0e-13 | 1.4e-12 |
| rust | 1.0e-13 | = | 1.0e-13 | 2.9e-16 | bit-identical | 2.2e-16 | 1.4e-12 |
| dotnet | 3.0e-16 | 1.0e-13 | = | 1.0e-13 | 1.0e-13 | 1.0e-13 | 1.4e-12 |
| codon | 1.0e-13 | 2.9e-16 | 1.0e-13 | = | 2.9e-16 | 2.9e-16 | 1.4e-12 |
| mojo | 1.0e-13 | bit-identical | 1.0e-13 | 2.9e-16 | = | 2.2e-16 | 1.4e-12 |
| cpp | 1.0e-13 | 2.2e-16 | 1.0e-13 | 2.9e-16 | 2.2e-16 | = | 1.4e-12 |
| jax | 1.4e-12 | 1.4e-12 | 1.4e-12 | 1.4e-12 | 1.4e-12 | 1.4e-12 | = |

gpu, shipped, unseen_results.bin:

| | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| julia | = | 2.9e-16 | 2.9e-16 | 1.8e-16 | 4.4e-02 | 1.8e-16 | 1.4e-12 |
| rust | 2.9e-16 | = | bit-identical | 2.9e-16 | 4.4e-02 | 2.9e-16 | 1.4e-12 |
| dotnet | 2.9e-16 | bit-identical | = | 2.9e-16 | 4.4e-02 | 2.9e-16 | 1.4e-12 |
| codon | 1.8e-16 | 2.9e-16 | 2.9e-16 | = | 4.4e-02 | bit-identical | 1.4e-12 |
| mojo | 4.2e-02 | 4.2e-02 | 4.2e-02 | 4.2e-02 | = | 4.2e-02 | 4.2e-02 |
| cpp | 1.8e-16 | 2.9e-16 | 2.9e-16 | bit-identical | 4.4e-02 | = | 1.4e-12 |
| jax | 1.4e-12 | 1.4e-12 | 1.4e-12 | 1.4e-12 | 4.4e-02 | 1.4e-12 | = |

### (d) recursive against loop f64, shipped book

- julia unseen_results.bin: 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (90,570/102,195 bit-equal)
- rust unseen_results.bin: 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,573/102,195 bit-equal)
- dotnet unseen_results.bin: 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (90,570/102,195 bit-equal)
- codon unseen_results.bin: 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,570/102,195 bit-equal)
- mojo unseen_results.bin: 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,573/102,195 bit-equal)
- incumbent unseen_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## va

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|
| julia | loop | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,407/14,700 bit-equal) |
| julia | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,322/338,100 bit-equal) |
| julia | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (4,654/14,700 bit-equal) |
| julia | loop | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| julia | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| julia | gpu | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,467/14,700 bit-equal) |
| julia | gpu | f64 | 1000000 | totals_1000000.bin | 2.91e-10 at withdrawals month 212 (3,562/14,700 bit-equal) |
| julia | gpu | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,281/338,100 bit-equal) |
| julia | gpu | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| julia | gpu | f32 | 1000000 | totals_1000000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| julia | gpu | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| rust | loop | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,415/14,700 bit-equal) |
| rust | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal) |
| rust | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (4,637/14,700 bit-equal) |
| rust | loop | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| rust | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| rust | gpu | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,471/14,700 bit-equal) |
| rust | gpu | f64 | 1000000 | totals_1000000.bin | 2.91e-10 at withdrawals month 212 (3,416/14,700 bit-equal) |
| rust | gpu | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,334/338,100 bit-equal) |
| rust | gpu | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| rust | gpu | f32 | 1000000 | totals_1000000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| rust | gpu | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| dotnet | loop | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,425/14,700 bit-equal) |
| dotnet | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,288/338,100 bit-equal) |
| dotnet | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (4,652/14,700 bit-equal) |
| dotnet | loop | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| dotnet | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| dotnet | gpu | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,458/14,700 bit-equal) |
| dotnet | gpu | f64 | 1000000 | totals_1000000.bin | 2.91e-10 at withdrawals month 212 (3,436/14,700 bit-equal) |
| dotnet | gpu | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,318/338,100 bit-equal) |
| dotnet | gpu | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| dotnet | gpu | f32 | 1000000 | totals_1000000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| dotnet | gpu | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| codon | loop | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,416/14,700 bit-equal) |
| codon | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal) |
| codon | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (4,637/14,700 bit-equal) |
| codon | loop | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| codon | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| codon | gpu | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,431/14,700 bit-equal) |
| codon | gpu | f64 | 1000000 | totals_1000000.bin | 2.91e-10 at withdrawals month 212 (3,423/14,700 bit-equal) |
| codon | gpu | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,318/338,100 bit-equal) |
| codon | gpu | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| codon | gpu | f32 | 1000000 | totals_1000000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| codon | gpu | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| mojo | loop | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,416/14,700 bit-equal) |
| mojo | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal) |
| mojo | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (4,637/14,700 bit-equal) |
| mojo | loop | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| mojo | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| mojo | gpu | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,455/14,700 bit-equal) |
| mojo | gpu | f64 | 1000000 | totals_1000000.bin | 2.91e-10 at withdrawals month 212 (3,439/14,700 bit-equal) |
| mojo | gpu | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal) |
| mojo | gpu | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| mojo | gpu | f32 | 1000000 | totals_1000000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| mojo | gpu | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| cpp | loop | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,417/14,700 bit-equal) |
| cpp | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,268/338,100 bit-equal) |
| cpp | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (4,637/14,700 bit-equal) |
| cpp | loop | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| cpp | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| cpp | gpu | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,473/14,700 bit-equal) |
| cpp | gpu | f64 | 1000000 | totals_1000000.bin | 2.91e-10 at withdrawals month 212 (3,435/14,700 bit-equal) |
| cpp | gpu | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,318/338,100 bit-equal) |
| cpp | gpu | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| cpp | gpu | f32 | 1000000 | totals_1000000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| cpp | gpu | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| jax | loop | f64 | 25000 | totals_25000.bin | 2.91e-10 at withdrawals month 212 (3,472/14,700 bit-equal) |
| jax | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (235,893/338,100 bit-equal) |
| jax | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (3,424/14,700 bit-equal) |
| jax | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| jax | loop | f32 | timing | va_totals.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| jax | gpu | f64 | 100000 | totals_100000.bin | 2.91e-10 at withdrawals month 212 (3,687/14,700 bit-equal) |
| jax | gpu | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (235,891/338,100 bit-equal) |
| jax | gpu | f32 | 100000 | totals_100000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| jax | gpu | f32 | 1000000 | totals_1000000.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| jax | gpu | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|
| julia | f64 | 100000 | totals_100000.bin | 6.10e-12 at net_cf month 149 (3,456/14,700 bit-equal) |
| julia | f64 | shipped | va_results.bin | 1.38e-13 at net_cf month 191 policy 6 (314,759/338,100 bit-equal) |
| julia | f32 | 100000 | totals_100000.bin | 6.51e-06 at net_cf month 149 (3,428/14,700 bit-equal) |
| julia | f32 | shipped | va_results.bin | 1.31e-05 at net_cf month 64 policy 19 (313,319/338,100 bit-equal) |
| rust | f64 | 100000 | totals_100000.bin | 4.66e-13 at net_cf month 149 (3,530/14,700 bit-equal) |
| rust | f64 | shipped | va_results.bin | 1.47e-13 at net_cf month 188 policy 6 (321,123/338,100 bit-equal) |
| rust | f32 | 100000 | totals_100000.bin | 6.51e-06 at net_cf month 149 (3,696/14,700 bit-equal) |
| rust | f32 | shipped | va_results.bin | 1.31e-05 at net_cf month 64 policy 19 (322,730/338,100 bit-equal) |
| dotnet | f64 | 100000 | totals_100000.bin | 2.20e-13 at net_cf month 149 (3,486/14,700 bit-equal) |
| dotnet | f64 | shipped | va_results.bin | 1.38e-13 at net_cf month 191 policy 6 (303,901/338,100 bit-equal) |
| dotnet | f32 | 100000 | totals_100000.bin | 6.51e-06 at net_cf month 149 (3,434/14,700 bit-equal) |
| dotnet | f32 | shipped | va_results.bin | 1.31e-05 at net_cf month 64 policy 19 (312,125/338,100 bit-equal) |
| codon | f64 | 100000 | totals_100000.bin | 3.37e-13 at net_cf month 146 (3,516/14,700 bit-equal) |
| codon | f64 | shipped | va_results.bin | 1.47e-13 at net_cf month 188 policy 6 (321,454/338,100 bit-equal) |
| codon | f32 | 100000 | totals_100000.bin | 6.51e-06 at net_cf month 149 (3,618/14,700 bit-equal) |
| codon | f32 | shipped | va_results.bin | 1.31e-05 at net_cf month 64 policy 19 (325,293/338,100 bit-equal) |
| mojo | f64 | 100000 | totals_100000.bin | 1.70e-12 at net_cf month 149 (3,523/14,700 bit-equal) |
| mojo | f64 | shipped | va_results.bin | 1.47e-13 at net_cf month 188 policy 6 (321,086/338,100 bit-equal) |
| mojo | f32 | 100000 | totals_100000.bin | 6.23e-06 at net_cf month 149 (3,606/14,700 bit-equal) |
| mojo | f32 | shipped | va_results.bin | 1.45e-04 at net_cf month 107 policy 3 (326,415/338,100 bit-equal) |
| cpp | f64 | 100000 | totals_100000.bin | 1.53e-12 at net_cf month 149 (3,481/14,700 bit-equal) |
| cpp | f64 | shipped | va_results.bin | 1.47e-13 at net_cf month 188 policy 6 (321,412/338,100 bit-equal) |
| cpp | f32 | 100000 | totals_100000.bin | 6.51e-06 at net_cf month 149 (3,618/14,700 bit-equal) |
| cpp | f32 | shipped | va_results.bin | 1.31e-05 at net_cf month 64 policy 19 (325,265/338,100 bit-equal) |
| jax | f64 | shipped | va_results.bin | 1.47e-13 at net_cf month 188 policy 6 (302,474/338,100 bit-equal) |
| jax | f32 | shipped | va_results.bin | 3.70e-04 at net_cf month 191 policy 6 (295,432/338,100 bit-equal) |

### (c) platform against platform, f64 (row against column)

loop, shipped, va_results.bin:

| | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| julia | = | 1.5e-13 | 2.1e-15 | 1.5e-13 | 1.5e-13 | 1.5e-13 | 1.5e-13 |
| rust | 1.5e-13 | = | 1.5e-13 | bit-identical | bit-identical | 4.0e-16 | 6.6e-14 |
| dotnet | 2.1e-15 | 1.5e-13 | = | 1.5e-13 | 1.5e-13 | 1.5e-13 | 1.5e-13 |
| codon | 1.5e-13 | bit-identical | 1.5e-13 | = | bit-identical | 4.0e-16 | 6.6e-14 |
| mojo | 1.5e-13 | bit-identical | 1.5e-13 | bit-identical | = | 4.0e-16 | 6.6e-14 |
| cpp | 1.5e-13 | 4.0e-16 | 1.5e-13 | 4.0e-16 | 4.0e-16 | = | 6.6e-14 |
| jax | 1.5e-13 | 6.6e-14 | 1.5e-13 | 6.6e-14 | 6.6e-14 | 6.6e-14 | = |

gpu, shipped, va_results.bin:

| | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| julia | = | 4.8e-15 | 4.8e-15 | 4.8e-15 | 5.7e-14 | 4.8e-15 | 6.6e-14 |
| rust | 4.8e-15 | = | 4.5e-15 | 4.5e-15 | 5.7e-14 | 4.5e-15 | 6.6e-14 |
| dotnet | 4.8e-15 | 4.5e-15 | = | bit-identical | 5.7e-14 | bit-identical | 6.6e-14 |
| codon | 4.8e-15 | 4.5e-15 | bit-identical | = | 5.7e-14 | bit-identical | 6.6e-14 |
| mojo | 5.7e-14 | 5.7e-14 | 5.7e-14 | 5.7e-14 | = | 5.7e-14 | 6.6e-14 |
| cpp | 4.8e-15 | 4.5e-15 | bit-identical | bit-identical | 5.7e-14 | = | 6.6e-14 |
| jax | 6.6e-14 | 6.6e-14 | 6.6e-14 | 6.6e-14 | 6.6e-14 | 6.6e-14 | = |

### (d) recursive against loop f64, shipped book

- julia va_results.bin: 3.18e-10 at sa_pp_1 month 251 policy 4 (236,322/338,100 bit-equal)
- rust va_results.bin: 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal)
- dotnet va_results.bin: 3.18e-10 at sa_pp_1 month 251 policy 4 (236,288/338,100 bit-equal)
- codon va_results.bin: 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal)
- mojo va_results.bin: 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal)
- incumbent va_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## dv01

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|
| julia | loop | f64 | shipped | liability_pv.bin | bit-identical |
| julia | loop | f64 | shipped | dv01.bin | bit-identical |
| julia | loop | f64 | shipped | cs01.bin | bit-identical |
| julia | loop | f64 | twins1050 | liability_pv.bin | bit-identical |
| julia | loop | f64 | twins1050 | dv01.bin | bit-identical |
| julia | loop | f64 | twins1050 | cs01.bin | 1.24e-14 (0/36 bit-equal) |
| julia | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| julia | loop | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| julia | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| julia | gpu | f64 | shipped | liability_pv.bin | 3.05e-15 (167/546 bit-equal) |
| julia | gpu | f64 | shipped | dv01.bin | 4.68e-10 (18/36 bit-equal) |
| julia | gpu | f64 | shipped | cs01.bin | 5.85e-16 (16/36 bit-equal) |
| julia | gpu | f64 | twins1050 | liability_pv.bin | 3.05e-15 (6,750/40,950 bit-equal) |
| julia | gpu | f64 | twins1050 | dv01.bin | 5.29e-10 (19/36 bit-equal) |
| julia | gpu | f64 | twins1050 | cs01.bin | 1.18e-14 (1/36 bit-equal) |
| julia | gpu | f32 | shipped | liability_pv.bin | 1.06e-05 (26/546 bit-equal) |
| julia | gpu | f32 | shipped | dv01.bin | 1.60e-01 (0/36 bit-equal) |
| julia | gpu | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| julia | gpu | f32 | twins1050 | liability_pv.bin | 1.06e-05 (0/40,950 bit-equal) |
| julia | gpu | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| julia | gpu | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| rust | loop | f64 | shipped | liability_pv.bin | 3.04e-15 (179/546 bit-equal) |
| rust | loop | f64 | shipped | dv01.bin | 3.02e-10 (19/36 bit-equal) |
| rust | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| rust | loop | f64 | twins1050 | liability_pv.bin | 3.04e-15 (8,700/40,950 bit-equal) |
| rust | loop | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| rust | loop | f64 | twins1050 | cs01.bin | 1.24e-14 (0/36 bit-equal) |
| rust | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| rust | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| rust | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| rust | gpu | f64 | shipped | liability_pv.bin | 3.05e-15 (173/546 bit-equal) |
| rust | gpu | f64 | shipped | dv01.bin | 3.02e-10 (18/36 bit-equal) |
| rust | gpu | f64 | shipped | cs01.bin | 5.85e-16 (16/36 bit-equal) |
| rust | gpu | f64 | twins1050 | liability_pv.bin | 3.05e-15 (7,950/40,950 bit-equal) |
| rust | gpu | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| rust | gpu | f64 | twins1050 | cs01.bin | 1.20e-14 (1/36 bit-equal) |
| rust | gpu | f32 | shipped | liability_pv.bin | 1.06e-05 (26/546 bit-equal) |
| rust | gpu | f32 | shipped | dv01.bin | 1.60e-01 (0/36 bit-equal) |
| rust | gpu | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| rust | gpu | f32 | twins1050 | liability_pv.bin | 1.06e-05 (0/40,950 bit-equal) |
| rust | gpu | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| rust | gpu | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| dotnet | loop | f64 | shipped | liability_pv.bin | bit-identical |
| dotnet | loop | f64 | shipped | dv01.bin | bit-identical |
| dotnet | loop | f64 | shipped | cs01.bin | bit-identical |
| dotnet | loop | f64 | twins1050 | liability_pv.bin | bit-identical |
| dotnet | loop | f64 | twins1050 | dv01.bin | bit-identical |
| dotnet | loop | f64 | twins1050 | cs01.bin | 1.24e-14 (0/36 bit-equal) |
| dotnet | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| dotnet | loop | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| dotnet | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| dotnet | gpu | f64 | shipped | liability_pv.bin | 3.05e-15 (173/546 bit-equal) |
| dotnet | gpu | f64 | shipped | dv01.bin | 3.02e-10 (18/36 bit-equal) |
| dotnet | gpu | f64 | shipped | cs01.bin | 1.37e-13 (4/36 bit-equal) |
| dotnet | gpu | f64 | twins1050 | liability_pv.bin | 3.05e-15 (7,950/40,950 bit-equal) |
| dotnet | gpu | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| dotnet | gpu | f64 | twins1050 | cs01.bin | 1.08e-13 (1/36 bit-equal) |
| dotnet | gpu | f32 | shipped | liability_pv.bin | 1.06e-05 (26/546 bit-equal) |
| dotnet | gpu | f32 | shipped | dv01.bin | 1.60e-01 (0/36 bit-equal) |
| dotnet | gpu | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| dotnet | gpu | f32 | twins1050 | liability_pv.bin | 1.06e-05 (0/40,950 bit-equal) |
| dotnet | gpu | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| dotnet | gpu | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| codon | loop | f64 | shipped | liability_pv.bin | 3.04e-15 (179/546 bit-equal) |
| codon | loop | f64 | shipped | dv01.bin | 3.02e-10 (19/36 bit-equal) |
| codon | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| codon | loop | f64 | twins1050 | liability_pv.bin | 3.04e-15 (8,700/40,950 bit-equal) |
| codon | loop | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| codon | loop | f64 | twins1050 | cs01.bin | 1.25e-14 (0/36 bit-equal) |
| codon | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| codon | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| codon | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| codon | gpu | f64 | shipped | liability_pv.bin | 3.18e-15 (169/546 bit-equal) |
| codon | gpu | f64 | shipped | dv01.bin | 3.02e-10 (19/36 bit-equal) |
| codon | gpu | f64 | shipped | cs01.bin | 1.37e-13 (5/36 bit-equal) |
| codon | gpu | f64 | twins1050 | liability_pv.bin | 3.18e-15 (7,950/40,950 bit-equal) |
| codon | gpu | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| codon | gpu | f64 | twins1050 | cs01.bin | 1.08e-13 (1/36 bit-equal) |
| codon | gpu | f32 | shipped | liability_pv.bin | 1.06e-05 (26/546 bit-equal) |
| codon | gpu | f32 | shipped | dv01.bin | 1.60e-01 (0/36 bit-equal) |
| codon | gpu | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| codon | gpu | f32 | twins1050 | liability_pv.bin | 1.06e-05 (0/40,950 bit-equal) |
| codon | gpu | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| codon | gpu | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| mojo | loop | f64 | shipped | liability_pv.bin | 3.04e-15 (179/546 bit-equal) |
| mojo | loop | f64 | shipped | dv01.bin | 3.02e-10 (19/36 bit-equal) |
| mojo | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| mojo | loop | f64 | twins1050 | liability_pv.bin | 3.04e-15 (8,700/40,950 bit-equal) |
| mojo | loop | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| mojo | loop | f64 | twins1050 | cs01.bin | 1.26e-14 (0/36 bit-equal) |
| mojo | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| mojo | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| mojo | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| mojo | gpu | f64 | shipped | liability_pv.bin | 3.04e-15 (166/546 bit-equal) |
| mojo | gpu | f64 | shipped | dv01.bin | 1.52e-10 (20/36 bit-equal) |
| mojo | gpu | f64 | shipped | cs01.bin | 9.73e-14 (9/36 bit-equal) |
| mojo | gpu | f64 | twins1050 | liability_pv.bin | 3.04e-15 (7,800/40,950 bit-equal) |
| mojo | gpu | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| mojo | gpu | f64 | twins1050 | cs01.bin | 1.08e-13 (1/36 bit-equal) |
| mojo | gpu | f32 | shipped | liability_pv.bin | 1.07e-05 (26/546 bit-equal) |
| mojo | gpu | f32 | shipped | dv01.bin | 1.14e-01 (0/36 bit-equal) |
| mojo | gpu | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| mojo | gpu | f32 | twins1050 | liability_pv.bin | 1.07e-05 (0/40,950 bit-equal) |
| mojo | gpu | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| mojo | gpu | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| cpp | loop | f64 | shipped | liability_pv.bin | 3.56e-15 (219/546 bit-equal) |
| cpp | loop | f64 | shipped | dv01.bin | 4.68e-10 (15/36 bit-equal) |
| cpp | loop | f64 | shipped | cs01.bin | 5.85e-16 (18/36 bit-equal) |
| cpp | loop | f64 | twins1050 | liability_pv.bin | 3.56e-15 (9,300/40,950 bit-equal) |
| cpp | loop | f64 | twins1050 | dv01.bin | 2.83e-10 (28/36 bit-equal) |
| cpp | loop | f64 | twins1050 | cs01.bin | 1.24e-14 (0/36 bit-equal) |
| cpp | loop | f32 | twins1050 | liability_pv.bin | 9.70e-06 (0/40,950 bit-equal) |
| cpp | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| cpp | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| cpp | gpu | f64 | shipped | liability_pv.bin | 3.18e-15 (169/546 bit-equal) |
| cpp | gpu | f64 | shipped | dv01.bin | 3.02e-10 (19/36 bit-equal) |
| cpp | gpu | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| cpp | gpu | f64 | twins1050 | liability_pv.bin | 3.18e-15 (7,950/40,950 bit-equal) |
| cpp | gpu | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| cpp | gpu | f64 | twins1050 | cs01.bin | 1.18e-14 (1/36 bit-equal) |
| cpp | gpu | f32 | shipped | liability_pv.bin | 1.06e-05 (26/546 bit-equal) |
| cpp | gpu | f32 | shipped | dv01.bin | 1.60e-01 (0/36 bit-equal) |
| cpp | gpu | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| cpp | gpu | f32 | twins1050 | liability_pv.bin | 1.06e-05 (0/40,950 bit-equal) |
| cpp | gpu | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| cpp | gpu | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| jax | loop | f64 | shipped | liability_pv.bin | 4.22e-15 (160/546 bit-equal) |
| jax | loop | f64 | shipped | dv01.bin | 4.68e-10 (22/36 bit-equal) |
| jax | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| jax | loop | f64 | twins1050 | liability_pv.bin | 4.22e-15 (7,800/40,950 bit-equal) |
| jax | loop | f64 | twins1050 | dv01.bin | 5.29e-10 (10/36 bit-equal) |
| jax | loop | f64 | twins1050 | cs01.bin | 1.21e-14 (0/36 bit-equal) |
| jax | loop | f32 | twins1050 | liability_pv.bin | 9.35e-06 (0/40,950 bit-equal) |
| jax | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| jax | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| jax | gpu | f64 | shipped | liability_pv.bin | 1.69e-15 (496/546 bit-equal) |
| jax | gpu | f64 | shipped | dv01.bin | 5.99e-10 (29/36 bit-equal) |
| jax | gpu | f64 | shipped | cs01.bin | 1.37e-13 (7/36 bit-equal) |
| jax | gpu | f64 | twins1050 | liability_pv.bin | 7.30e-16 (39,450/40,950 bit-equal) |
| jax | gpu | f64 | twins1050 | dv01.bin | bit-identical |
| jax | gpu | f64 | twins1050 | cs01.bin | 1.08e-13 (0/36 bit-equal) |
| jax | gpu | f32 | shipped | liability_pv.bin | 9.41e-06 (26/546 bit-equal) |
| jax | gpu | f32 | shipped | dv01.bin | 2.01e-01 (0/36 bit-equal) |
| jax | gpu | f32 | shipped | cs01.bin | 1.43e-03 (0/36 bit-equal) |
| jax | gpu | f32 | twins1050 | liability_pv.bin | 9.41e-06 (0/40,950 bit-equal) |
| jax | gpu | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| jax | gpu | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|
| julia | f64 | shipped | liability_pv.bin | 3.05e-15 (167/546 bit-equal) |
| julia | f64 | shipped | dv01.bin | 4.68e-10 (18/36 bit-equal) |
| julia | f64 | shipped | cs01.bin | 5.85e-16 (16/36 bit-equal) |
| julia | f64 | twins1050 | liability_pv.bin | 3.05e-15 (6,750/40,950 bit-equal) |
| julia | f64 | twins1050 | dv01.bin | 5.29e-10 (19/36 bit-equal) |
| julia | f64 | twins1050 | cs01.bin | 1.29e-15 (3/36 bit-equal) |
| julia | f32 | twins1050 | liability_pv.bin | 3.45e-06 (9,300/40,950 bit-equal) |
| julia | f32 | twins1050 | dv01.bin | 5.49e-02 (6/36 bit-equal) |
| julia | f32 | twins1050 | cs01.bin | 3.08e-07 (0/36 bit-equal) |
| rust | f64 | shipped | liability_pv.bin | 1.90e-15 (526/546 bit-equal) |
| rust | f64 | shipped | dv01.bin | 9.03e-12 (35/36 bit-equal) |
| rust | f64 | shipped | cs01.bin | 3.77e-16 (27/36 bit-equal) |
| rust | f64 | twins1050 | liability_pv.bin | 7.30e-16 (38,550/40,950 bit-equal) |
| rust | f64 | twins1050 | dv01.bin | bit-identical |
| rust | f64 | twins1050 | cs01.bin | 8.80e-16 (7/36 bit-equal) |
| rust | f32 | twins1050 | liability_pv.bin | 2.32e-06 (11,250/40,950 bit-equal) |
| rust | f32 | twins1050 | dv01.bin | 1.03e-01 (9/36 bit-equal) |
| rust | f32 | twins1050 | cs01.bin | 2.90e-07 (0/36 bit-equal) |
| dotnet | f64 | shipped | liability_pv.bin | 3.05e-15 (173/546 bit-equal) |
| dotnet | f64 | shipped | dv01.bin | 3.02e-10 (18/36 bit-equal) |
| dotnet | f64 | shipped | cs01.bin | 1.37e-13 (4/36 bit-equal) |
| dotnet | f64 | twins1050 | liability_pv.bin | 3.05e-15 (7,950/40,950 bit-equal) |
| dotnet | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| dotnet | f64 | twins1050 | cs01.bin | 1.04e-13 (1/36 bit-equal) |
| dotnet | f32 | twins1050 | liability_pv.bin | 3.45e-06 (9,300/40,950 bit-equal) |
| dotnet | f32 | twins1050 | dv01.bin | 5.49e-02 (5/36 bit-equal) |
| dotnet | f32 | twins1050 | cs01.bin | 4.45e-05 (0/36 bit-equal) |
| codon | f64 | shipped | liability_pv.bin | 1.90e-15 (515/546 bit-equal) |
| codon | f64 | shipped | dv01.bin | 9.03e-12 (34/36 bit-equal) |
| codon | f64 | shipped | cs01.bin | 1.37e-13 (6/36 bit-equal) |
| codon | f64 | twins1050 | liability_pv.bin | 7.30e-16 (37,950/40,950 bit-equal) |
| codon | f64 | twins1050 | dv01.bin | bit-identical |
| codon | f64 | twins1050 | cs01.bin | 1.04e-13 (2/36 bit-equal) |
| codon | f32 | twins1050 | liability_pv.bin | 2.32e-06 (11,400/40,950 bit-equal) |
| codon | f32 | twins1050 | dv01.bin | 1.03e-01 (13/36 bit-equal) |
| codon | f32 | twins1050 | cs01.bin | 4.44e-05 (0/36 bit-equal) |
| mojo | f64 | shipped | liability_pv.bin | 3.60e-15 (502/546 bit-equal) |
| mojo | f64 | shipped | dv01.bin | 3.02e-10 (33/36 bit-equal) |
| mojo | f64 | shipped | cs01.bin | 9.73e-14 (19/36 bit-equal) |
| mojo | f64 | twins1050 | liability_pv.bin | 2.92e-16 (37,050/40,950 bit-equal) |
| mojo | f64 | twins1050 | dv01.bin | bit-identical |
| mojo | f64 | twins1050 | cs01.bin | 1.04e-13 (4/36 bit-equal) |
| mojo | f32 | twins1050 | liability_pv.bin | 1.92e-06 (37,800/40,950 bit-equal) |
| mojo | f32 | twins1050 | dv01.bin | 2.17e-03 (26/36 bit-equal) |
| mojo | f32 | twins1050 | cs01.bin | 6.82e-06 (0/36 bit-equal) |
| cpp | f64 | shipped | liability_pv.bin | 3.71e-15 (326/546 bit-equal) |
| cpp | f64 | shipped | dv01.bin | 4.68e-10 (14/36 bit-equal) |
| cpp | f64 | shipped | cs01.bin | 4.28e-16 (23/36 bit-equal) |
| cpp | f64 | twins1050 | liability_pv.bin | 3.71e-15 (23,400/40,950 bit-equal) |
| cpp | f64 | twins1050 | dv01.bin | 3.49e-10 (30/36 bit-equal) |
| cpp | f64 | twins1050 | cs01.bin | 1.19e-15 (5/36 bit-equal) |
| cpp | f32 | twins1050 | liability_pv.bin | 3.42e-06 (10,050/40,950 bit-equal) |
| cpp | f32 | twins1050 | dv01.bin | 1.03e-01 (5/36 bit-equal) |
| cpp | f32 | twins1050 | cs01.bin | 2.96e-07 (0/36 bit-equal) |
| jax | f64 | shipped | liability_pv.bin | 4.22e-15 (151/546 bit-equal) |
| jax | f64 | shipped | dv01.bin | 5.99e-10 (15/36 bit-equal) |
| jax | f64 | shipped | cs01.bin | 1.37e-13 (5/36 bit-equal) |
| jax | f64 | twins1050 | liability_pv.bin | 4.22e-15 (7,800/40,950 bit-equal) |
| jax | f64 | twins1050 | dv01.bin | 5.29e-10 (10/36 bit-equal) |
| jax | f64 | twins1050 | cs01.bin | 1.04e-13 (3/36 bit-equal) |
| jax | f32 | twins1050 | liability_pv.bin | 2.30e-06 (14,100/40,950 bit-equal) |
| jax | f32 | twins1050 | dv01.bin | 1.03e-01 (6/36 bit-equal) |
| jax | f32 | twins1050 | cs01.bin | 1.17e-04 (0/36 bit-equal) |

### (c) platform against platform, f64 (row against column)

loop, twins1050, dv01.bin:

| | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| julia | = | 3.5e-10 | bit-identical | 3.5e-10 | 3.5e-10 | 2.8e-10 | 5.3e-10 |
| rust | 3.5e-10 | = | 3.5e-10 | bit-identical | bit-identical | 3.5e-10 | 5.3e-10 |
| dotnet | bit-identical | 3.5e-10 | = | 3.5e-10 | 3.5e-10 | 2.8e-10 | 5.3e-10 |
| codon | 3.5e-10 | bit-identical | 3.5e-10 | = | bit-identical | 3.5e-10 | 5.3e-10 |
| mojo | 3.5e-10 | bit-identical | 3.5e-10 | bit-identical | = | 3.5e-10 | 5.3e-10 |
| cpp | 2.8e-10 | 3.5e-10 | 2.8e-10 | 3.5e-10 | 3.5e-10 | = | 5.3e-10 |
| jax | 5.3e-10 | 5.3e-10 | 5.3e-10 | 5.3e-10 | 5.3e-10 | 5.3e-10 | = |

gpu, twins1050, dv01.bin:

| | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| julia | = | 5.3e-10 | 5.3e-10 | 5.3e-10 | 5.3e-10 | 5.3e-10 | 5.3e-10 |
| rust | 5.3e-10 | = | bit-identical | bit-identical | bit-identical | bit-identical | 3.5e-10 |
| dotnet | 5.3e-10 | bit-identical | = | bit-identical | bit-identical | bit-identical | 3.5e-10 |
| codon | 5.3e-10 | bit-identical | bit-identical | = | bit-identical | bit-identical | 3.5e-10 |
| mojo | 5.3e-10 | bit-identical | bit-identical | bit-identical | = | bit-identical | 3.5e-10 |
| cpp | 5.3e-10 | bit-identical | bit-identical | bit-identical | bit-identical | = | 3.5e-10 |
| jax | 5.3e-10 | 3.5e-10 | 3.5e-10 | 3.5e-10 | 3.5e-10 | 3.5e-10 | = |

### (d) recursive against loop f64, shipped book

- julia liability_pv.bin: 6.83e-14 (26/546 bit-equal)
- julia dv01.bin: 6.05e-10 (6/36 bit-equal)
- julia cs01.bin: 3.41e-10 (0/36 bit-equal)
- rust liability_pv.bin: 7.12e-14 (27/546 bit-equal)
- rust dv01.bin: 5.99e-10 (9/36 bit-equal)
- rust cs01.bin: 3.41e-10 (0/36 bit-equal)
- dotnet liability_pv.bin: 6.83e-14 (26/546 bit-equal)
- dotnet dv01.bin: 6.05e-10 (6/36 bit-equal)
- dotnet cs01.bin: 3.41e-10 (0/36 bit-equal)
- codon liability_pv.bin: 7.12e-14 (27/546 bit-equal)
- codon dv01.bin: 5.99e-10 (9/36 bit-equal)
- codon cs01.bin: 3.41e-10 (0/36 bit-equal)
- mojo liability_pv.bin: 7.12e-14 (27/546 bit-equal)
- mojo dv01.bin: 5.99e-10 (9/36 bit-equal)
- mojo cs01.bin: 3.41e-10 (0/36 bit-equal)
- incumbent liability_pv.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- incumbent dv01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- incumbent cs01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## asset step: platform against platform (row against column; asset_months.bin)

| | julia | rust | dotnet | codon | mojo | incumbent | cpp |
|---|---|---|---|---|---|---|---|
| julia | = | bit-identical | bit-identical | bit-identical | bit-identical | bit-identical | 5.3e-11 |
| rust | bit-identical | = | bit-identical | bit-identical | bit-identical | bit-identical | 5.3e-11 |
| dotnet | bit-identical | bit-identical | = | bit-identical | bit-identical | bit-identical | 5.3e-11 |
| codon | bit-identical | bit-identical | bit-identical | = | bit-identical | bit-identical | 5.3e-11 |
| mojo | bit-identical | bit-identical | bit-identical | bit-identical | = | bit-identical | 5.3e-11 |
| incumbent | bit-identical | bit-identical | bit-identical | bit-identical | bit-identical | = | 5.3e-11 |
| cpp | 5.3e-11 | 5.3e-11 | 5.3e-11 | 5.3e-11 | 5.3e-11 | 5.3e-11 | = |

Against the reference: the checker's counts per platform are in the asset table of the summary.

