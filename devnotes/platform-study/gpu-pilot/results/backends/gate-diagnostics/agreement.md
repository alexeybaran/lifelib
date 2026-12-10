# Output agreement

Worst relative difference |a - b| / |b| over all values, where it is, and how many values are bit-equal; `bit-identical` when every value is. Built from the output files the run keeps on disk.

## myga

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|
| rust | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,375/110,880 bit-equal) |
| rust | loop | f64 | timing | myga_totals.bin | 1.95e-13 at expenses month 335 (2,956/7,920 bit-equal) |
| rust | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| rust | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 178 (2,952/7,920 bit-equal) |
| dotnet | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,293/110,880 bit-equal) |
| dotnet | loop | f64 | timing | myga_totals.bin | 1.92e-13 at expenses month 335 (2,961/7,920 bit-equal) |
| dotnet | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| dotnet | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| cpp | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| cpp | loop | f64 | timing | myga_totals.bin | 1.93e-13 at expenses month 335 (2,955/7,920 bit-equal) |
| cpp | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| cpp | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

### (c) platform against platform, f64 (row against column)

loop, shipped, myga_results.bin:

| | rust | dotnet | cpp |
|---|---|---|---|
| rust | = | 5.7e-15 | 2.4e-15 |
| dotnet | 5.7e-15 | = | 5.9e-15 |
| cpp | 2.4e-15 | 5.9e-15 | = |

### (d) recursive against loop f64, shipped book

- rust myga_results.bin: 7.57e-14 at claims_death month 23 policy 1 (55,375/110,880 bit-equal)
- dotnet myga_results.bin: 7.57e-14 at claims_death month 23 policy 1 (55,293/110,880 bit-equal)
- incumbent myga_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## dv01

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|
| rust | loop | f64 | shipped | liability_pv.bin | bit-identical |
| rust | loop | f64 | shipped | dv01.bin | bit-identical |
| rust | loop | f64 | shipped | cs01.bin | bit-identical |
| rust | loop | f64 | twins1050 | liability_pv.bin | bit-identical |
| rust | loop | f64 | twins1050 | dv01.bin | bit-identical |
| rust | loop | f64 | twins1050 | cs01.bin | 1.28e-14 (1/36 bit-equal) |
| rust | loop | f32 | shipped | liability_pv.bin | 9.56e-06 (26/546 bit-equal) |
| rust | loop | f32 | shipped | dv01.bin | 1.60e-01 (0/36 bit-equal) |
| rust | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| rust | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| rust | loop | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| rust | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| dotnet | loop | f64 | shipped | liability_pv.bin | 2.99e-15 (199/546 bit-equal) |
| dotnet | loop | f64 | shipped | dv01.bin | 9.36e-10 (29/36 bit-equal) |
| dotnet | loop | f64 | shipped | cs01.bin | 9.72e-16 (11/36 bit-equal) |
| dotnet | loop | f64 | twins1050 | liability_pv.bin | 2.99e-15 (11,250/40,950 bit-equal) |
| dotnet | loop | f64 | twins1050 | dv01.bin | 3.49e-10 (23/36 bit-equal) |
| dotnet | loop | f64 | twins1050 | cs01.bin | 1.26e-14 (1/36 bit-equal) |
| dotnet | loop | f32 | shipped | liability_pv.bin | 9.84e-06 (26/546 bit-equal) |
| dotnet | loop | f32 | shipped | dv01.bin | 1.40e-01 (0/36 bit-equal) |
| dotnet | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| dotnet | loop | f32 | twins1050 | liability_pv.bin | 9.84e-06 (0/40,950 bit-equal) |
| dotnet | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| dotnet | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| cpp | loop | f64 | shipped | liability_pv.bin | 3.56e-15 (226/546 bit-equal) |
| cpp | loop | f64 | shipped | dv01.bin | 4.68e-10 (14/36 bit-equal) |
| cpp | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| cpp | loop | f64 | twins1050 | liability_pv.bin | 3.56e-15 (9,750/40,950 bit-equal) |
| cpp | loop | f64 | twins1050 | dv01.bin | 2.83e-10 (30/36 bit-equal) |
| cpp | loop | f64 | twins1050 | cs01.bin | 1.29e-14 (1/36 bit-equal) |
| cpp | loop | f32 | shipped | liability_pv.bin | 9.70e-06 (26/546 bit-equal) |
| cpp | loop | f32 | shipped | dv01.bin | 1.14e-01 (0/36 bit-equal) |
| cpp | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| cpp | loop | f32 | twins1050 | liability_pv.bin | 9.70e-06 (0/40,950 bit-equal) |
| cpp | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| cpp | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

### (c) platform against platform, f64 (row against column)

loop, twins1050, dv01.bin:

| | rust | dotnet | cpp |
|---|---|---|---|
| rust | = | 3.5e-10 | 2.8e-10 |
| dotnet | 3.5e-10 | = | 5.7e-10 |
| cpp | 2.8e-10 | 5.7e-10 | = |

### (d) recursive against loop f64, shipped book

- rust liability_pv.bin: 6.83e-14 (26/546 bit-equal)
- rust dv01.bin: 6.05e-10 (6/36 bit-equal)
- rust cs01.bin: 3.41e-10 (0/36 bit-equal)
- dotnet liability_pv.bin: 6.75e-14 (27/546 bit-equal)
- dotnet dv01.bin: 9.36e-10 (6/36 bit-equal)
- dotnet cs01.bin: 3.41e-10 (0/36 bit-equal)
- incumbent liability_pv.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- incumbent dv01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- incumbent cs01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## asset step: platform against platform (row against column; asset_months.bin)

| | rust | dotnet | incumbent | cpp |
|---|---|---|---|---|
| rust | = | bit-identical | bit-identical | 5.3e-11 |
| dotnet | bit-identical | = | bit-identical | 5.3e-11 |
| incumbent | bit-identical | bit-identical | = | 5.3e-11 |
| cpp | 5.3e-11 | 5.3e-11 | 5.3e-11 | = |

Against the reference: the checker's counts per platform are in the asset table of the summary.

