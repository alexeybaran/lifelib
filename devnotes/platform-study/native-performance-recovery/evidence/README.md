# Evidence index

Each JSONL receipt describes an observed validation or process invocation. Report files, SDKs, package caches and generated executables stay in scratch. `replay.sh` regenerates them at the recorded source pins. Candidate report receipts include source or build identity and checked output digests. The complete verification gate checks exact output sets, padding, integer and Boolean fields, IDs and error flags before continuous FP64 tolerance.

| File or directory | Evidence |
|---|---|
| `preflight.log` | Runtime versions, source pins, archive checks, quota and dependency versions |
| `oracle.jsonl` | Independent public and regression truth receipts |
| `control-checks.jsonl` | Successful and failed shipped checks for prepared and recursive controls |
| `class-count-repair.json` | Exact declaration-only ULSG metadata recovered from the pinned input table |
| `cs-independent-new1.jsonl`, `jl-independent-new1.jsonl` | Networkless structural edit builds and audited source identities |
| `cs-faults.jsonl`, `jl-faults.jsonl` | Independent release-gate fault injections and restoration |
| `frozen/` | Replayed report receipts from the final engine snapshot |
| `bench/` | Pair observations, checked candidate receipts and frozen manifests for the recorded cells |
| `ownership.jsonl` | Maintained source and reused dependency line counts, roles and hashes |

The original default /usr/bin/time probe was unavailable on the host. Subsequent invocations used the included child resource wrapper. Prepared Julia VA hit a 900-second shipped-control timeout during concurrent setup. Both events were retained alongside the follow-up checks. The C# and Julia engine directories carry model diffs, source-located refusals, memo diagnostics, emitted examples and low-level profile excerpts.
