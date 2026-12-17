# Standalone C# and Julia workers

From this directory, set RUN to an empty writable scratch path and KIT to the pinned toolkit checkout. Use Bash, Git, jq, coreutils, sed, grep and the appropriate .NET 10 SDK or Julia 1.13.4. The restricted launch path includes one language runtime. It does not expose a Python interpreter. The separate evaluation suite uses Python for cross-platform comparison and the modelx candidate.

```bash
./replay.sh standalone C verify-bench S-fee recursive "$RUN/c-report"
./replay.sh standalone J verify-bench S-fee recursive "$RUN/j-report"
./replay.sh standalone C query S-fee recursive 0 Expenses '[2]'
./replay.sh standalone J query S-fee recursive 0 expenses 2
./replay.sh standalone C timing S-fee recursive 1 36 "$RUN/c-totals.bin"
./replay.sh standalone J timing S-fee recursive 1 36 "$RUN/j-totals.bin"
```

Use cpu for the scheduled mode. Use verify for the complete decisions and report. The timing command requires verify-bench first. The small timing example exercises the worker protocol only. Use resident to run a long-lived VA session on standard input.

The C# worker uses Roslyn, NativeEdits.cs and a pinned .NET runtime source import. The Julia worker loads Julia expressions, changes.jl, edits.jl and the staged Cells.jl module. Both modes use the same authored source. Source and report digests for each route are compared with the earlier checked reports by native_isolation.sh. This external check needs strace. Its inspect argument reads an existing run without executing the workers again.
