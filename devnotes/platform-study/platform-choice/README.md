# PoC 6 · platform choice

Start with [the investment decision](DECISION.md), [the frozen cases](freeze.json) and [the measurement protocol](protocol.md). P is live modelx plus generated C++, C is Roslyn and managed code, J is Julia. The study leaves production modelx/Cython unchanged. The parent of the freeze commit is 4b784c4a1c39709517ed7f3c2a8692457b0b4247.

## Native performance follow-up

See the [C# and Julia release comparison](release/README.md) for the later MYGA transfer measurements using the original toolkit caches and native source-derived loops. The frozen score and historical results below are unchanged.

## Replay

Run from this directory. The offline calculation reads the checked-in JSONL files, uses Python 3.12 and NumPy, and rewrites only the derived tables. The ownership scan also needs the surrounding repository. No Julia, .NET, network or worker binaries are needed for this step.

```bash
./replay.sh score
```

For fresh work use a full checkout, Linux x86-64, GNU core utilities, g++ 14.2 with OpenMP, jq, patch, git, bubblewrap, strace and four available CPUs. Put the self-contained Julia 1.13.4 distribution and .NET SDK 10.0.405 with runtime 10.0.16 on PATH. The namespace stages require permission to create user namespaces. Keep the scratch directory outside the checkout. The C# build needs writable temporary storage and NuGet mutex support.

```bash
export RUN="$(mktemp -d)"
python3.12 -m venv "$RUN/venv"
source "$RUN/venv/bin/activate"
python -m pip install -r ../end-to-end-trial/requirements.txt
./replay.sh preflight
./replay.sh reference
./replay.sh verify --route C --case M-forward
./replay.sh verify --resume
```

The last command runs the bounded matrix for all three routes. Exit 2 indicates a selected missing, failed or refused positive, or a negative without a diagnostic. The expected Julia scheduled refusals make the full verification incomplete. Inspect `$RUN/runs.jsonl` before continuing. `--route`, `--mode` and `--case` are repeatable. Use `--collect` to recheck existing reports without launching workers. A single filtered run still writes the complete coverage ledger. Resume compares the candidate files, book, staged C# driver, logs, artifacts and a fresh independent report check to its saved receipt. Use fresh scratch after changing a runtime, inherited engine or SDK. The old scratch report is retained on a failed resume check.

```bash
./replay.sh audit
./replay.sh interactive
./replay.sh package
./replay.sh latency
./replay.sh bench
./replay.sh score --evidence "$RUN" --out "$RUN/scores"
```

`all` attempts the stages in order, preserves incomplete status and keeps fresh evidence in scratch. Use the same RUN throughout. Never run other workloads alongside latency or bench. The lock only coordinates cooperating launches in one scratch root. The optional native pair harness is documented in [BENCH.md](BENCH.md). For historical overlay controls set KIT to a separate toolkit checkout containing cac62ffaca21f09b3815764fb4bd4c7c3d3231f7 and use `./replay.sh bridges`. These checks read immutable Git objects.

## Evidence map

* [reuse.md](reuse.md) and [OWNERSHIP.md](OWNERSHIP.md) identify inherited machinery and unresolved ownership issues. [P notes](p/README.md) explain the live snapshot and compiler repair.
* [Gold](evidence/gold.jsonl) augments P5's 40 cases. [Runs](evidence/runs.jsonl) enumerates 48 cases × 2 modes × 3 routes. Missing means no primary screen report. [Separate Julia changed-book runs](evidence/alternate.jsonl) are joined only when their shipped output and revision agree with the primary run. Each pair uses one in-process Julia function.
* [Native orders](evidence/orders.jsonl), [P orders](evidence/p-order.jsonl), the three isolated ledgers, [faults](evidence/faults.jsonl) and [Python counterexamples](evidence/p-regressions.jsonl) give independent checks beyond exit status. Complete generated code, input books, open traces and native binaries stay in scratch. No approved release link is created.
* The functional session and package receipts use one full trace per route. [Latency](evidence/latency.jsonl) has separate scored samples. [Measurements](measurements.json) gives session bootstrap bands, block ratios, quantiles and order effects. [Application](evidence/application.jsonl) projects one checked report per route and applies portfolio exposure multipliers to the resulting cash flows. These represent units held, without changing policy assumptions inside the projection.
* [Scores](score.csv), [workload sensitivity](sensitivity.csv), [tail sensitivity](p95.csv) and [reuse costs](reuse.csv) are research screens. Unknowns stay open. An unsupported positive earns zero. Negative controls earn no functionality credit. Each timing row gives the numerator, observed seconds and category point ceiling. The sensitivity ranges combine evidence and unmeasured scope. They do not express a probability of winning.
