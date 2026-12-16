# PoC 7 development trial

This branch is a partial implementation. See [DECISION.md](DECISION.md) for gates and [reuse.md](reuse.md) for the execution paths. A passing correctness report verifies a particular report against the independent oracle. It does not certify edit isolation, speed, engine cost or release eligibility.

## Replay

Use Linux x86-64, Python 3.12, g++ 14 with OpenMP, .NET SDK 10.0.405, Julia 1.13.4, Git, Bash, jq, patch, taskset, flock, strace and bubblewrap. Put the SDK and Julia on PATH. Use a disposable workspace for these trusted research inputs and a full clone of each repository.

```bash
git clone -b poc7-platform-choice https://github.com/alexeybaran/lifelib.git
git clone https://github.com/alexeybaran/modelx-benchmark-toolkit.git kit
git -C kit switch --detach cac62ffaca21f09b3815764fb4bd4c7c3d3231f7
export KIT="$PWD/kit"
export RUN="$(mktemp -d)"
cd lifelib
python3.12 -m venv "$RUN/venv"
source "$RUN/venv/bin/activate"
python -m pip install -r devnotes/platform-study/end-to-end-trial/requirements.txt
p7=devnotes/platform-study/platform-choice/poc7
"$p7/replay.sh" preflight
"$p7/replay.sh" audit
"$p7/replay.sh" reference
"$p7/replay.sh" verify --route P --product va --mode cpu --case V-current-fee-alt
"$p7/replay.sh" verify --resume
"$p7/replay.sh" collect
```

Use a dedicated RUN per revision. Keep a clean tree for resume. The verify filters are repeatable. Alternate selections also run source prerequisites. The underlying C# driver supports multiple reports per invocation. Use a single writer per RUN. A full grid can take hours. The catalogue has 59 positive cases and two invalid revisions, each in two modes and three routes. Compare IDs, exact decisions, zero flags, all padded monthly entries and both extra VA consumers. Exact zero is mandatory. For other values the absolute tolerance is 1e-6 plus 1e-10 times the absolute reference value.

The initial audit reads the frozen Git objects and checks 128 historical entries, seven patched files, two fast emitters and eight imported runtime sources. Changes to the business models or inherited ownership file require the historical check in a clean base worktree.

## Regression probes and evidence

```bash
git worktree add --detach "$RUN/base" 972f0f869bfab125bd321c91a3c1efb3906fc79f
probe="$PWD/$p7/probe_va.py"
(cd "$RUN/base" && python -B "$probe" > "$RUN/before-preview.json") || test "$?" = 1
(cd "$RUN/base" && python -B "$probe" --release > "$RUN/before-release.json") || test "$?" = 1
"$p7/replay.sh" faults
python "$p7/diagnostics.py" "$RUN"
```

The two baseline probes should return 1, indicating wrong output. Exit 2 indicates a runner error. The repaired probes must exit 0. Faults also requires the C# driver built by verify. Probe comparisons cover 20 fields. The separate verify command compares 22 fields and decisions. The state of the initial screens is retained in evidence/initial.jsonl. Some early attempts failed during adapter development. In particular two running shell scripts changed before the invocation finished. Their retries are separate from those failures.

## Offline tables and limitations

```bash
cp "$p7/evidence/runs.jsonl" "$RUN/runs.jsonl"
"$p7/replay.sh" score || test "$?" = 2
"$p7/replay.sh" bench || test "$?" = 2
```

Use an empty scratch directory for offline replay to avoid overwriting fresh results. Score checks slot identity, writes coverage, build, performance, score and sensitivity tables, and exits 2 for incomplete qualification. Blank scores mean unknown. Bench writes seeded block orders and exits 2. It does not run the 90 matched controls. Optional confirmation.jsonl is for externally validated pairs only. The statistics code checks dimensions, pass evidence, block counts and order balance. It cannot establish independent control provenance. No confirmation file is supplied.

Profile captures static JIT diagnostics for all three C# base reports. Session first checks live modelx inheritance, a helper edit and rollback across two independent spaces. Session and package also invoke the earlier diagnostic tools. Their scope is limited to the cases supported by those tools. The all command attempts every stage and propagates an incomplete result. No speed or packaging claims follow from these commands. Large native artifacts stay in RUN.

Run `python "$p7/check_evidence.py"` from the lifelib root to replay the saved tables and cross-check probe counts, full-report dimensions, reused binaries and loaded JIT images. The earlier attempts include different revisions of the adapters. Git HEAD alone is insufficient to identify these development builds. Use the individual source, plan and executable hashes, and rerun from a clean checkout for confirmation.
