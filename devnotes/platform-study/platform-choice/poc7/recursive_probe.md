# C# demand cache probes

The handover recursive worker passed 14 checks on a small editable C# model. All five baseline cache settings failed the three floating-key checks. The receipts in recursive_probe.jsonl include the generated plan, source and image digests, the handover results, and one comparison per baseline cache setting. Compilation durations were collected during concurrent correctness builds and provide no speed evidence.

## Replay

From platform-choice/poc7 use the README environment with a dedicated RUN, the pinned KIT checkout and the .NET 10 SDK. A handover driver built in this RUN can be reused by running only the last command.

```bash
export POC7_HANDOVER=1 CS_HANDOVER=1
export POC5_OUT="$RUN/native" POC4_BOOKS="$RUN/books"
source runtime.sh
bash ../../native-performance-recovery/cs/replay.sh build-driver
bash recursive_probe.sh
```

The runner checks the driver's host hashes and matches the imported toolkit source to the frozen revision. It copies the probe to a unique scratch directory, compiles the model with Roslyn and calls its real generated demand methods through typed delegates. It leaves generated source, plans, policy images and checks.jsonl inside that directory. The comparison turns off the handover switch and recompiles the same model with each baseline cache setting. Check outcomes and artifact identities on replay. Compiler durations vary.

## Findings

The tuned generator uses Pilot.Runtime.MemoF, MemoL and MemoF2 from the toolkit in native wrappers. Values equal to a reserved sentinel stay in a per-worker side table. Each active dense slot is guarded during its fill and released even after an exception. Out-of-layout keys retain their full tuple in sparse storage. Only bound direct current-month reads can use the single-value specialization. A different month requires an exact match or recomputation.

The historically checked dense, column, mono, sparse and legacy paths use .NET dictionary equality on double keys. It considers the two signed zeros equal and collapses distinct NaN payloads. The probe returns the native argument bits so incorrect reuse is visible. The handover path derives its integer dictionary key from the complete floating-point bit pattern, including within composite keys. The baseline defect is retained here for controlled comparison. No baseline receives qualification credit.

The signed-zero check constructs the negative value from its FP64 bits and binds a typed delegate. An initial diagnostic using a dynamic call with a negative-zero literal passed positive zero into the worker. The typed calls test the cache on the intended inputs. NaNs appear only as keys in this synthetic diagnostic and never as accepted report values.

The remaining checks cover current-month demand out of order, lazy branches, exact integer and tuple overflow, reserved values, cycles in scalar, current, dense and overflow paths, retry after a native exception, per-policy invalidation and refusal at epoch exhaustion. This probe does not establish a performance advantage.
