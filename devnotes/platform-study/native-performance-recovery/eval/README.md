# Independent evaluator

Run these commands from `native-performance-recovery/` with the pinned Python dependencies, .NET SDK and Julia on `PATH`. Use an absolute scratch directory outside the repository. `STUDY_JULIA` and `STUDY_DOTNET` select alternate SDK locations for the isolated build.

```bash
python eval/verify.py reference --out "$POC5_HOME"
python eval/verify.py verify --out "$POC5_HOME" --resume --jobs 3
python eval/verify.py verify --out "$POC5_HOME" --mode cpu --poison --resume
python eval/verify.py audit --out "$POC5_HOME" --resume
python eval/verify.py faults --out "$POC5_HOME" --language cs --mode recursive
python eval/verify.py boundaries --out "$POC5_HOME"
python eval/verify.py isolate --out "$POC5_HOME" --language cs --case new1-2 --mode recursive
```

`reference` runs the pinned PoC 4 evaluator before invoking either candidate. It reconciles the 31 case identifiers with the archived verified and changes receipts. The six additional truth reports cover the visible guarded fee, the dormant threshold on two books, the future event on two books, and a distinct three-position book. The distinct book permutes the original policies and adjusts their exposures. It includes adjacent Int64 IDs at `2^53` and `2^53 + 1`. Raw expectations come from the original recursive definitions with adjustments disabled. The additional cash ledgers independently add expenses and subtract the same charge from net cash flow. The annual ledger validates the raw full-year decision separately from the reported prefix.

`verify` checks both candidate modes by default. `--language`, `--mode`, `--product` and `--case` can be repeated to select a subset. The standard 124 reports and 24 additional reports are counted separately. `--jobs` parallelizes only correctness checks. Each attempt keeps stdout, stderr, output and artifact digests, the evaluator source snapshot and its receipt. Successful results can be resumed after revalidating their digests, raw book and evaluator snapshot. Alternate threshold and future-event books require a verified shipped report and the same recorded artifact identity. C# reuses its emitted assembly and checks the emitted identity against the running method receipt. Julia compares its source and generated report recipe. That receipt alone cannot establish that the generated native instructions are identical across processes.

`audit` groups the latest receipts by language, mode and coverage. It returns nonzero if any requested report is missing or failed. Adding `--resume` revalidates the saved reports and marks earlier source snapshots stale.

`verify --poison` checks demand-execution exclusion in the reported CPU artifact. For C# it checks the hashed, compiled formula source for throwing demand entries and the corresponding scheduled plan. For Julia it checks a runtime assertion that audits the model's Cell symbols for absent demand methods, bound to the identity of the evaluated report. `audit --poison` marks a CPU report without this proof unqualified.

For a frozen C# source snapshot, `--cs-driver` can reuse the host build while still compiling each source revision into its own worker. Build the host with `POC5_OUT="$POC5_HOME/cs-host" POC4_BOOKS="$POC5_HOME/books" bash cs/replay.sh build-driver`, then pass `--cs-driver "$POC5_HOME/cs-host/cs/driver"` to `verify`. The evaluator checks the staged sources, raw data, SDK host artifacts and the selected book. Alternate books still use a fresh staging directory.

`faults` mutates copies of accepted reports and build manifests. It checks stale source, plan and executable receipts where the candidate exposes them, omitted and duplicate runs, missing and malformed output, exact zeros, reordered and duplicate rows, swapped IDs, discrete decisions and flags. The original report must pass again after restoration.

`boundaries` replaces the two-position count with ten in a copy of the shipped VA book. It requires a model-width diagnostic, a nonzero exit and no output report from each requested candidate mode.

`isolate` is a separate replay for `base-2`, `amount2-2` and `new1-2`. It stages selected native sources, raw data and declared schemas into a fresh filesystem namespace with the SDK and system binaries. The namespace has no network and the worker cannot read the reference vectors. `strace` records filesystem, process and network calls. The evaluator validates the result outside the namespace and saves trace and input digests. This command requires working `bwrap` network and PID namespaces. The regular `verify` command supplies no oracle path to candidates, but its process by itself does not impose a restricted mount namespace.

## Independent model-only requests

The recursive owners declared an assessment freeze before receiving each request. The workspace was shared, so the requests were nonblind. Loop development continued separately throughout these disclosures.

```bash
python eval/verify.py reference --out "$POC5_HOME" --resume \
  --case new3-2 --case new4-2 --case new4-3
python eval/verify.py verify --out "$POC5_HOME" --resume --mode recursive \
  --case base-2 --case new3-2 --case new4-2 --case new4-3
```

The first request increased the premium history lag to 13 and used a 1.25% typed fee helper. Policy 4's month 72 premium creates a charge of 241.55801344522249 at month 85. The reference added the charge to expenses and subtracted it from net cash flow. The C# and Julia recursive implementations passed the full report on their first verified attempts.

The second request introduced a typed exposure helper. It charges one eighth of `pols_if(t)` at contract month 24 only for three-position policies. The width-two book stays dormant. Ten policies activate the helper on the width-three book, changing 20 report entries. C# reuses its width-two artifact. Julia applies the same model-only patch to the baseline revision before building both widths. The Julia adapter obtains the baseline typed declarations from the checked base artifact and applies the small checked-in diffs. Neither edit needs an oracle output vector at candidate execution.

## Fast original-worker bridges

```bash
python eval/verify_fast.py reference --out "$POC5_HOME"
python eval/verify_fast.py verify --out "$POC5_HOME"
python eval/verify_fast.py audit --out "$POC5_HOME"
python eval/verify_fast.py faults --out "$POC5_HOME"
```

The fast bridges start with the pinned prepared VA worker. The check classifies them as prepared-kernel edit bridges. The authored fee changes the effort required for the expense calculation and the lifetime of the premium read. The complete worker order still comes from the prepared schedule.

The evaluator builds base, `amount2` and `new1`, then checks every shipped value, ID, discrete decision and status flag. For each edit it reuses the same built artifact with a separate width-two book. In Julia the paired path also reuses the same loaded module. The copy doubles policy 6's exposure and adds a future withdrawal to the input tape. The independent raw ledger computes a 4,000 charge at month 2 for `amount2` and approximately 3,500 at month 5 for `new1`. The full array check includes the resulting withdrawal decisions. The evaluator hashes the compiled artifact and its plan before and after execution and retains both build and runtime receipts.

`audit` revalidates the recorded outputs and their runtime identities. `faults` changes the dimensions of a raw table while preserving its element count, changes a raw reference, then mutates a prepared plan and generated source in artifact copies. Each fault must produce a precise refusal before writing a report.
