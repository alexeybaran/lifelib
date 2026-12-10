# Output agreement

Worst relative difference |a - b| / |b| over all values, where it is, and how many values are bit-equal; `bit-identical` when every value is. Built from the output files the run keeps on disk.

## myga

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|
| julia | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,375/110,880 bit-equal) |
| julia | loop | f64 | timing | myga_totals.bin | 1.97e-13 at expenses month 335 (2,959/7,920 bit-equal) |
| julia | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| julia | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 178 (2,952/7,920 bit-equal) |
| rust | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| rust | loop | f64 | timing | myga_totals.bin | 1.95e-13 at expenses month 335 (2,955/7,920 bit-equal) |
| rust | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| rust | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| dotnet | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,375/110,880 bit-equal) |
| dotnet | loop | f64 | timing | myga_totals.bin | 1.92e-13 at expenses month 335 (2,957/7,920 bit-equal) |
| dotnet | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| dotnet | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 178 (2,952/7,920 bit-equal) |
| codon | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| codon | loop | f64 | timing | myga_totals.bin | 1.93e-13 at expenses month 335 (2,957/7,920 bit-equal) |
| codon | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| codon | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| mojo | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| mojo | loop | f64 | timing | myga_totals.bin | 1.94e-13 at expenses month 335 (2,958/7,920 bit-equal) |
| mojo | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| mojo | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| cpp | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,404/110,880 bit-equal) |
| cpp | loop | f64 | timing | myga_totals.bin | 1.94e-13 at expenses month 335 (2,961/7,920 bit-equal) |
| cpp | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| cpp | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |
| jax | loop | f64 | shipped | myga_results.bin | 7.57e-14 at claims_death month 23 policy 1 (55,411/110,880 bit-equal) |
| jax | loop | f64 | timing | myga_totals.bin | 1.87e-13 at mgsv_pp month 397 (2,962/7,920 bit-equal) |
| jax | loop | f32 | shipped | myga_results.bin | 1.27e-04 at mva_pp month 178 policy 3 (54,971/110,880 bit-equal) |
| jax | loop | f32 | timing | myga_totals.bin | 1.27e-04 at mva_pp month 478 (2,952/7,920 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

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
| julia | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (90,570/102,195 bit-equal) |
| julia | loop | f64 | timing | unseen_totals.bin | 2.76e-12 at sg_pp month 111 (6,196/11,355 bit-equal) |
| julia | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| julia | loop | f32 | timing | unseen_totals.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| rust | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,573/102,195 bit-equal) |
| rust | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at net_cf month 0 (6,198/11,355 bit-equal) |
| rust | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| rust | loop | f32 | timing | unseen_totals.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| dotnet | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (90,570/102,195 bit-equal) |
| dotnet | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at net_cf month 0 (6,193/11,355 bit-equal) |
| dotnet | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| dotnet | loop | f32 | timing | unseen_totals.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| codon | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,570/102,195 bit-equal) |
| codon | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at net_cf month 0 (6,199/11,355 bit-equal) |
| codon | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| codon | loop | f32 | timing | unseen_totals.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| mojo | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,573/102,195 bit-equal) |
| mojo | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at net_cf month 0 (6,206/11,355 bit-equal) |
| mojo | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| mojo | loop | f32 | timing | unseen_totals.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| cpp | loop | f64 | shipped | unseen_results.bin | 9.19e-12 at mth_deduction_forgone_pp month 244 policy 1 (89,568/102,195 bit-equal) |
| cpp | loop | f64 | timing | unseen_totals.bin | 1.46e-13 at net_cf month 0 (6,198/11,355 bit-equal) |
| cpp | loop | f32 | shipped | unseen_results.bin | 6.92e-04 at sg_pp month 502 policy 1 (81,834/102,195 bit-equal) |
| cpp | loop | f32 | timing | unseen_totals.bin | 6.27e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |
| jax | loop | f64 | shipped | unseen_results.bin | 8.08e-12 at mth_deduction_forgone_pp month 250 policy 2 (86,083/102,195 bit-equal) |
| jax | loop | f64 | timing | unseen_totals.bin | 9.25e-13 at sg_pp month 111 (6,197/11,355 bit-equal) |
| jax | loop | f32 | shipped | unseen_results.bin | 7.04e-04 at mth_deduction_forgone_pp month 244 policy 1 (81,834/102,195 bit-equal) |
| jax | loop | f32 | timing | unseen_totals.bin | 5.97e-04 at sg_pp month 111 (6,184/11,355 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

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
| julia | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,322/338,100 bit-equal) |
| julia | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (3,424/14,700 bit-equal) |
| julia | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| julia | loop | f32 | timing | va_totals.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| rust | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal) |
| rust | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (3,419/14,700 bit-equal) |
| rust | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| rust | loop | f32 | timing | va_totals.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| dotnet | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,288/338,100 bit-equal) |
| dotnet | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (3,428/14,700 bit-equal) |
| dotnet | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| dotnet | loop | f32 | timing | va_totals.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| codon | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal) |
| codon | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (3,419/14,700 bit-equal) |
| codon | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| codon | loop | f32 | timing | va_totals.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| mojo | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,275/338,100 bit-equal) |
| mojo | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (3,429/14,700 bit-equal) |
| mojo | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| mojo | loop | f32 | timing | va_totals.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| cpp | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (236,268/338,100 bit-equal) |
| cpp | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (3,426/14,700 bit-equal) |
| cpp | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| cpp | loop | f32 | timing | va_totals.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |
| jax | loop | f64 | shipped | va_results.bin | 3.18e-10 at sa_pp_1 month 251 policy 4 (235,893/338,100 bit-equal) |
| jax | loop | f64 | timing | va_totals.bin | 2.91e-10 at withdrawals month 212 (3,424/14,700 bit-equal) |
| jax | loop | f32 | shipped | va_results.bin | 2.40e-02 at surr_benefit_pp month 211 policy 15 (226,058/338,100 bit-equal) |
| jax | loop | f32 | timing | va_totals.bin | 2.40e-02 at withdrawals month 212 (3,385/14,700 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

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
| julia | loop | f64 | twins1050 | cs01.bin | 1.28e-14 (1/36 bit-equal) |
| julia | loop | f32 | shipped | liability_pv.bin | 9.56e-06 (26/546 bit-equal) |
| julia | loop | f32 | shipped | dv01.bin | 1.60e-01 (0/36 bit-equal) |
| julia | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| julia | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| julia | loop | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| julia | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| rust | loop | f64 | shipped | liability_pv.bin | 3.04e-15 (179/546 bit-equal) |
| rust | loop | f64 | shipped | dv01.bin | 3.02e-10 (19/36 bit-equal) |
| rust | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| rust | loop | f64 | twins1050 | liability_pv.bin | 3.04e-15 (8,700/40,950 bit-equal) |
| rust | loop | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| rust | loop | f64 | twins1050 | cs01.bin | 1.28e-14 (0/36 bit-equal) |
| rust | loop | f32 | shipped | liability_pv.bin | 9.56e-06 (26/546 bit-equal) |
| rust | loop | f32 | shipped | dv01.bin | 1.14e-01 (0/36 bit-equal) |
| rust | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| rust | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| rust | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| rust | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| dotnet | loop | f64 | shipped | liability_pv.bin | bit-identical |
| dotnet | loop | f64 | shipped | dv01.bin | bit-identical |
| dotnet | loop | f64 | shipped | cs01.bin | bit-identical |
| dotnet | loop | f64 | twins1050 | liability_pv.bin | bit-identical |
| dotnet | loop | f64 | twins1050 | dv01.bin | bit-identical |
| dotnet | loop | f64 | twins1050 | cs01.bin | 1.28e-14 (1/36 bit-equal) |
| dotnet | loop | f32 | shipped | liability_pv.bin | 9.56e-06 (26/546 bit-equal) |
| dotnet | loop | f32 | shipped | dv01.bin | 1.60e-01 (0/36 bit-equal) |
| dotnet | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| dotnet | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| dotnet | loop | f32 | twins1050 | dv01.bin | 1.79e-01 (0/36 bit-equal) |
| dotnet | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| codon | loop | f64 | shipped | liability_pv.bin | 3.04e-15 (179/546 bit-equal) |
| codon | loop | f64 | shipped | dv01.bin | 3.02e-10 (19/36 bit-equal) |
| codon | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| codon | loop | f64 | twins1050 | liability_pv.bin | 3.04e-15 (8,700/40,950 bit-equal) |
| codon | loop | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| codon | loop | f64 | twins1050 | cs01.bin | 1.29e-14 (1/36 bit-equal) |
| codon | loop | f32 | shipped | liability_pv.bin | 9.56e-06 (26/546 bit-equal) |
| codon | loop | f32 | shipped | dv01.bin | 1.14e-01 (0/36 bit-equal) |
| codon | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| codon | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| codon | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| codon | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| mojo | loop | f64 | shipped | liability_pv.bin | 3.04e-15 (179/546 bit-equal) |
| mojo | loop | f64 | shipped | dv01.bin | 3.02e-10 (19/36 bit-equal) |
| mojo | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| mojo | loop | f64 | twins1050 | liability_pv.bin | 3.04e-15 (8,700/40,950 bit-equal) |
| mojo | loop | f64 | twins1050 | dv01.bin | 3.49e-10 (28/36 bit-equal) |
| mojo | loop | f64 | twins1050 | cs01.bin | 1.29e-14 (0/36 bit-equal) |
| mojo | loop | f32 | shipped | liability_pv.bin | 9.56e-06 (26/546 bit-equal) |
| mojo | loop | f32 | shipped | dv01.bin | 1.14e-01 (0/36 bit-equal) |
| mojo | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| mojo | loop | f32 | twins1050 | liability_pv.bin | 9.56e-06 (0/40,950 bit-equal) |
| mojo | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| mojo | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| cpp | loop | f64 | shipped | liability_pv.bin | 3.56e-15 (219/546 bit-equal) |
| cpp | loop | f64 | shipped | dv01.bin | 4.68e-10 (15/36 bit-equal) |
| cpp | loop | f64 | shipped | cs01.bin | 5.85e-16 (14/36 bit-equal) |
| cpp | loop | f64 | twins1050 | liability_pv.bin | 3.56e-15 (9,300/40,950 bit-equal) |
| cpp | loop | f64 | twins1050 | dv01.bin | 2.83e-10 (28/36 bit-equal) |
| cpp | loop | f64 | twins1050 | cs01.bin | 1.28e-14 (1/36 bit-equal) |
| cpp | loop | f32 | shipped | liability_pv.bin | 9.70e-06 (26/546 bit-equal) |
| cpp | loop | f32 | shipped | dv01.bin | 1.13e-01 (0/36 bit-equal) |
| cpp | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| cpp | loop | f32 | twins1050 | liability_pv.bin | 9.70e-06 (0/40,950 bit-equal) |
| cpp | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| cpp | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |
| jax | loop | f64 | shipped | liability_pv.bin | 4.22e-15 (160/546 bit-equal) |
| jax | loop | f64 | shipped | dv01.bin | 4.68e-10 (22/36 bit-equal) |
| jax | loop | f64 | shipped | cs01.bin | 5.85e-16 (15/36 bit-equal) |
| jax | loop | f64 | twins1050 | liability_pv.bin | 4.22e-15 (7,800/40,950 bit-equal) |
| jax | loop | f64 | twins1050 | dv01.bin | 5.29e-10 (10/36 bit-equal) |
| jax | loop | f64 | twins1050 | cs01.bin | 1.21e-14 (0/36 bit-equal) |
| jax | loop | f32 | shipped | liability_pv.bin | 9.35e-06 (26/546 bit-equal) |
| jax | loop | f32 | shipped | dv01.bin | 1.16e-01 (0/36 bit-equal) |
| jax | loop | f32 | shipped | cs01.bin | 1.22e-03 (0/36 bit-equal) |
| jax | loop | f32 | twins1050 | liability_pv.bin | 9.35e-06 (0/40,950 bit-equal) |
| jax | loop | f32 | twins1050 | dv01.bin | 1.69e-01 (0/36 bit-equal) |
| jax | loop | f32 | twins1050 | cs01.bin | 1.08e-03 (0/36 bit-equal) |

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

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

