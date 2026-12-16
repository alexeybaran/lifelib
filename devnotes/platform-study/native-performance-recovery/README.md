# PoC 5 native performance recovery

Start with the [fast-worker generation track](fast/README.md). It retains the original tuned C# and Julia worker layouts and moves editable native formulas into their generation path. The sections below reproduce the earlier source-derived engines, controls and measurements.

This experiment measures editable C# and Julia actuarial models against their original native CPU drivers. It uses FP64 on Linux x86-64 and keeps the modelx/Cython production decision outside the experiment. Read [RECOVERY.md](RECOVERY.md) for measured coverage and the [decision](DECISION.md) for each language.

The lifelib base, historical archives and separate recursive toolkit are pinned in [pins.env](pins.env). The [measurement freeze](FREEZE.md) defines the correctness and throughput gates. The C# and Julia entry points stage authored model code, declared schemas and raw inputs. The evaluator generates reference vectors separately. Prepared schedules are staged only under the control directory.

## Prerequisites

Use full Git checkouts of lifelib and `alexeybaran/modelx-benchmark-toolkit`. Check out the PoC 5 branch in lifelib and detach the toolkit at `cac62ffaca21f09b3815764fb4bd4c7c3d3231f7`. Set `KIT` to the toolkit's absolute path. Install Python 3.12, .NET SDK 10.0.405, Julia 1.13.4, GNU g++ 14.2, Bash, Git, coreutils, jq, patch, taskset, flock, strace and bubblewrap. Put the SDK binaries on `PATH`. Use a Python virtual environment with the pinned PoC 4 dependencies.

```bash
study=devnotes/platform-study
trial="$study/end-to-end-trial"
poc5="$study/native-performance-recovery"
export KIT=/absolute/path/to/modelx-benchmark-toolkit
export POC5_HOME=/absolute/path/to/poc5-experiment
python3.12 -m venv "$POC5_HOME/venv"
source "$POC5_HOME/venv/bin/activate"
python -m pip install -r "$trial/requirements.txt"

bash "$poc5/replay.sh" preflight
bash "$poc5/replay.sh" reference
bash "$poc5/replay.sh" controls
bash "$poc5/replay.sh" verify --resume
bash "$poc5/replay.sh" profile --product va
```

Keep `POC5_HOME` outside tracked source. `--out DIR` also selects scratch. `--language cs|jl`, `--product va|myga|ulsg` and `--mode recursive|cpu` narrow the work. Filters can be repeated. The evaluator can resume checks against matching source and output digests and keeps failures in the raw receipts. It needs parent-user-namespace permission for the `isolate` action. Run that action outside restrictive outer sandboxes when permitted. Its candidate namespace has a staged input tree and no network.

```bash
python "$poc5/eval/verify.py" verify --out "$POC5_HOME" --resume --jobs 2 > "$POC5_HOME/receipts/verify.jsonl"
python "$poc5/eval/verify.py" verify --out "$POC5_HOME" --poison --mode cpu --resume > "$POC5_HOME/receipts/verify-poison.jsonl"
python "$poc5/eval/verify.py" isolate --out "$POC5_HOME" --case new1-2 --mode recursive
python "$poc5/eval/verify.py" faults --out "$POC5_HOME"
python "$poc5/eval/verify.py" audit --out "$POC5_HOME"
```

Direct candidate examples, cache diagnostics and plan limitations are documented with the [C# engine](cs/) and [Julia engine](jl/). The [evaluation scripts](eval/README.md) describe oracle generation and the exact matrix. The evaluator checks the same benchmark graph on shipped rows before paired timing. VA primary uses 20 fields. Select `--variant amount2` for the separate 22-field matched controls. `baselines.py` reproduces PoC 4 hybrid timings, C++ context and the stock sorted Julia control as separate series.

```bash
bash "$poc5/replay.sh" bench --phase screening --resume
bash "$poc5/replay.sh" summarize --phase screening

# Freeze the selected source and stop other CPU-intensive work before confirmation.
bash "$poc5/replay.sh" bench --phase confirmation --resume
bash "$poc5/replay.sh" bench --phase confirmation --product va --variant amount2 --resume
python "$poc5/bench.py" qualify --phase confirmation --out "$POC5_HOME" \
  --verification "$POC5_HOME/receipts/verify.jsonl" \
  --verification "$POC5_HOME/receipts/verify-poison.jsonl"
bash "$poc5/replay.sh" summarize --phase confirmation
```

Each pair has a manifest, per-command logs, timing receipt and checked aggregate digest. A resumed campaign refuses changed source or host identity. Screening observations stay separate from confirmation. `summarize` returns nonzero for an incomplete requested matrix. The manifest digest and independent verification must agree before the summary can label a complete group confirmed, below target or inconclusive. Use `profile.sh` and `baselines.py` outside the confirmation window.

```bash
python "$poc5/baselines.py" --out "$POC5_HOME" --source poc4 --product va
python "$poc5/baselines.py" --out "$POC5_HOME" --source cpp
python "$poc5/baselines.py" --out "$POC5_HOME" --source julia-stock --workers 4
python "$poc5/inventory.py" > "$POC5_HOME/ownership.jsonl"
```

`replay.sh all` attempts every stage and returns a failure status when any requested stage is incomplete. Keep full process logs in scratch and small audit receipts under [evidence](evidence/). Record the actual SDK, package versions, flags, affinity, CPU quota, failures and model/plan hashes with the results.
