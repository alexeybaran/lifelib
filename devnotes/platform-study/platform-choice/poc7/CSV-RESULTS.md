# Source CSV results

Implementation [ae3ffa3e](https://github.com/alexeybaran/lifelib/commit/ae3ffa3e)
reads the original SEC product tables for MYGA, VA and ULSG. The six cases
cover the original and edited formulas for each product. The report checks
use the independent shipped references and the benchmark field widths.

| Worker | Reports | Values | Largest absolute difference | Failed values |
|---|---:|---:|---:|---:|
| Live modelx and generated C++ | 12 | 2,272,320 | 1.14e-13 | 0 |
| Compiled modelx with native gather | 6 | 1,136,160 | 1.46e-11 | 0 |
| C# recursive and scheduled | 12 | 2,272,320 | 1.14e-13 | 0 |
| Julia recursive and scheduled | 12 | 2,272,320 | 7.96e-7 | 0 |

All 7,953,120 values passed the exact-zero check and the per-value limit
of 1e-6 plus 1e-10 times the absolute reference. Each of the 24 native
reports also matched the earlier verified value, policy ID and flag hashes.
The .NET and Julia file traces show each required source table opened by
the native process. Neither runtime invoked Python. In a separate test,
changing the first MYGA premium to 100000.125 changed both native answers
to that amount. Removing the policy CSV caused both workers to refuse it.

The separate C++ performance builds also passed 1,136,160 shipped value
checks. For base VA this includes a 20-field build. The standalone
correctness run selects those fields from a 22-field report. These results
do not establish speed or replace the 366 historical correctness slots.

## Evidence and scope

* [42 report records](evidence/csv-reports.jsonl) include table digests,
  trace digests and maximum errors. A digest covers every observed CSV,
  including files opened for integrity checks.
* [24 native records](evidence/native-csv.jsonl) include executable names,
  authored source, artifact and output hashes.
* [Six C++ portfolio builds](evidence/csv-portfolio.jsonl) identify the
  generated plans, CSV readers, workers and checked reports.
* [Replay instructions](NATIVE.md) describe the source folder, dependencies,
  fixed schema and the boundary with historical controls.

During development a C# build caught a stale reader, the first compiled
modelx run compared a combined input digest to the image digest, and a
.NET compiler server outlived its report process under strace. The recorded
checks use rebuilt workers, separate image and input identities and a fresh
S-fee trace with shared compilation disabled. The Python reports were
repeated after deriving policy counts from source IDs and the value files
matched byte for byte.

## Timing follow-up

The [source CSV diagnostics](CSV-PERFORMANCE.md) retain every checked
pair, including regressions. Use `python source_diagnostics.py` to rebuild
the table. The [failed attempt log](evidence/csv-failures.jsonl) records a
C# ULSG recursive launcher failure when the wrapper changed during execution.
A fresh run used the same control-first order. The failed run gets no ratio.

In the first four-worker ULSG scheduled Julia comparison, the dense worker
recorded 8,000 recoveries and took 1.396 seconds on its best warm pass.
The handover profile retained the checked tail and avoided the specialized
dense layout. It recorded zero recoveries and took 0.334 seconds. Control
times changed as well, so compare each candidate with its own paired
control. The same change plus strided assignment did not close the MYGA
recursive gap. Both profiles remain available for independent replay.

## Source identity follow-up

[The native comparison](NATIVE.md#what-is-identical-to-the-handover) distinguishes
shared runtime components from generated models. The C# and Julia conversions
have distinct model source artifacts in all 12 original-product comparisons.
An in-progress unary Julia experiment was terminated when the investigation
returned to the original drivers. Its failure record is retained without timing credit.

For compiled modelx, the stock gather, worker scripts and generated class
code after removing docstrings matched for all three original products.
The single four-worker best-pass ratios were 1.078 for MYGA, 0.827 for VA
and 0.940 for ULSG. The same generated source can yield different timings
across fresh runs. These pairs do not isolate the cause or establish parity.
