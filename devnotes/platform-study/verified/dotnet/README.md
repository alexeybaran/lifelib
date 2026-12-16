# Same VA plan on CoreCLR

From `verified`, run the smoke experiment, then pass the resulting VA lag-2 directory as the sole argument. Put .NET 10 on PATH or set STUDY_DOTNET to its dotnet executable.

```sh
python dotnet/replay.py build/<smoke-directory>/va/lag2
```

The recorded run used `build/fast/lag2`, whose plan SHA-256 also matches the smoke run. Replay copies only the original .NET generator and backend source plus the new schedule to an isolated build folder. Its sole schedule change sets the input directory to the shipped VA data. After execution it opens the single smoke C++ result pair. Each file must have the expected byte count and match the strict comparator. The temporary output path in the journal is ephemeral.

The recorded .NET 10.0.405 SDK build, with no generated product or generator binaries cached locally in the isolated folder, took 20.10 seconds including 7.692 seconds for the generator build. Runtime 10.0.16 produced byte-identical results on all 338,100 FP64 and 371,910 integer entries. Seven warm passes had median 23.20 ms on one worker. Other jobs shared the machine. This is a semantic comparison only. Two unpaired processes cannot support a performance ranking, and this trial does not measure incremental builds or C# formula capture.

A second fresh build from the smoke directory itself (`recheck.jsonl`) repeated the byte identity. Its clean wall time was 32.64 s and its seven-pass warm median 14.60 ms. Both observations are retained.
