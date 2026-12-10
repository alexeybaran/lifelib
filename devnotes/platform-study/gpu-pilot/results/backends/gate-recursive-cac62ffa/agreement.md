# Output agreement

Worst relative difference |a - b| / |b| over all values, where it is, and how many values are bit-equal; `bit-identical` when every value is. Built from the output files the run keeps on disk.

## myga

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

### (c) platform against platform, f64 (row against column)

### (d) recursive against loop f64, shipped book

- julia myga_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- rust myga_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- dotnet myga_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- codon myga_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- mojo myga_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- incumbent myga_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## ulsg

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

### (c) platform against platform, f64 (row against column)

### (d) recursive against loop f64, shipped book

- julia unseen_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- rust unseen_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- dotnet unseen_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- codon unseen_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- mojo unseen_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- incumbent unseen_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## va

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

### (c) platform against platform, f64 (row against column)

### (d) recursive against loop f64, shipped book

- julia va_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- rust va_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- dotnet va_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- codon va_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- mojo va_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- incumbent va_results.bin: cannot align: no loop output (no loop form on this platform, or it did not run)

## dv01

### (a) against the reference

| platform | form | precision | book | file | agreement |
|---|---|---|---|---|---|

### (b) loop against GPU, per platform

| platform | precision | book | file | agreement |
|---|---|---|---|---|

### (c) platform against platform, f64 (row against column)

### (d) recursive against loop f64, shipped book

- julia liability_pv.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- julia dv01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- julia cs01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- rust liability_pv.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- rust dv01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- rust cs01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- dotnet liability_pv.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- dotnet dv01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- dotnet cs01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- codon liability_pv.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- codon dv01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- codon cs01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- mojo liability_pv.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- mojo dv01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
- mojo cs01.bin: cannot align: no loop output (no loop form on this platform, or it did not run)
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

