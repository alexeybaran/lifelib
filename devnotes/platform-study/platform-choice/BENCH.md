# MYGA transfer timing

Use the Python environment from preflight with dotnet and julia on PATH. Set RUN to the scratch root containing gold/myga-transfer.npz and native/cs/driver. From platform-choice, after all builds and other work have stopped, run

```bash
python eval/paired.py --out "$RUN" --mode cpu
python eval/paired.py --out "$RUN" --mode recursive
```

The CPU command runs W1 and W4. Select one with `--workers 1` or `--workers 4`. Use `--max-new-pairs 1` for one diagnostic pair per selected cell in a separate scratch root. It exits incomplete. Use `--resume` after a checkpoint. Only use `--confirm` for a new 20-pair series after qualification. Run copies from different scratch roots separately because the lock covers one root.

The harness points the P5 workload registry at myga-transfer in a private process. Both drivers use the release benchmark graph with 16 original columns. The benchmark excludes discrete diagnostics. P5 checks every shipped continuous value, IDs, flags and absence of discrete work, ties the worker identity to that build, then verifies each cyclic aggregate against independent accumulation using the pilot tolerance. Julia uses jl/stage.sh to retain the repaired demand audit. C# reuses the staged driver and compiles the model into a new artifact. This tests each worker in a fresh process. No namespace isolation is claimed.

The scheduled statistic is one measured synchronized 11,200-policy pass after a full warmup. Recursion retains the legacy minimum of three on both sides after one warmup, with 14 policies. Each screening series has three pairs in each order. Nothing is excluded by elapsed time. Resume checks the host, source and driver manifest and recomputes aggregate checks. Preserve the scratch tree. Each paired/{screen,confirm}/MODE-wW directory contains a manifest, validation records and pairs.jsonl plus invocation logs. A completed summary prints [minimum, Q1, median, Q3, maximum] seconds by route, a ratio of medians with 10,000 paired bootstrap draws, and median per-pair C#/Julia time ratios by order and half. Ratios above one indicate longer C# time. Treat an incomplete or contended run as diagnostic only.

The initial unscored W1 trial in evidence/diagnostic-pair.jsonl detected a Julia identity difference despite zero strict aggregate errors. The generated @inbounds macro comments retained a fresh absolute staging prefix in loop.jl line annotations. The private timing stage now strips that prefix from those comments before hashing, retaining the filename and line number. The C# and Julia identities then matched the respective checked report builds in evidence/diagnostic-recheck.jsonl. Both trials overlapped other work and the second stopped at one pair. Neither supplies a speed ranking.
