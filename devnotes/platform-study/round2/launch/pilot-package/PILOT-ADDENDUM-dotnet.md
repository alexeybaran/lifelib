# Pilot addendum: .NET (C#, optionally F#)

Read with `PILOT-BRIEF.md`. Your platform name is `dotnet`: directory `pilot/dotnet/`, branch `pilot/dotnet`.

## Platform
.NET 10 (LTS). C# for the direct code; for the relationship layer C# or F#, your choice: decide early and
state the choice and the reason in `REPORT.md`. Relationships are memoised methods or functions (one per
Cell) on item classes, written by hand, generated from `formulas.json` by a program you write (for example
a source generator or a script), or both. Direct code is ordinary methods.

## Installation (part of your budget; about 6 s for download, check and unpack before the pilot)
1. Read `https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json`; take the SDK
   `10.0.405` file with `rid` `linux-x64` and a `.tar.gz` name
   (`https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.405/dotnet-sdk-10.0.405-linux-x64.tar.gz`); check its
   `hash` (SHA-512) from the same file with `sha512sum`; unpack into a directory of your own. (The script at
   `https://dot.net/v1/dotnet-install.sh` also works, with `--version 10.0.405 --install-dir DIR`.)
2. Set `DOTNET_ROOT` to that directory, put it on `PATH`, and set `DOTNET_CLI_TELEMETRY_OPTOUT=1`,
   `DOTNET_NOLOGO=1`, `NUGET_PACKAGES` to a directory of your own. Packages come from NuGet
   (`api.nuget.org`, allowed). Pin the SDK with a `global.json` and commit `packages.lock.json`
   (`RestorePackagesWithLockFile`).
3. Checked before the pilot on this kind of machine: `dotnet new console`, `dotnet run -c Release` (3 s),
   an F# console project, `dotnet publish -r linux-x64 --self-contained` (80 MB) and
   `dotnet publish -r linux-x64 -p:PublishAot=true` (native executable, 1.3 MB for a trivial program; needs
   the system C compiler and the ILCompiler package from NuGet, fetched automatically) all work.

Allowed hosts besides the package indexes: `builds.dotnet.microsoft.com`, `dot.net`, `dotnet.microsoft.com`,
`api.nuget.org`.

## Starting material
The rule of the brief (section 3) applies. No published material in the repositories is written for .NET.
`INPUTS/dv01/types.json` gives, for every Cell, the Python type it returned and the range of its arguments.

## Things known about the platform (so that you do not lose time on them)
- Python semantics to reproduce: `/` on two ints gives a float, `//` and `%` floor (C# `/` and `%` on ints
  truncate), `**` on floats is the C library's `pow`, `max`/`min` return their first argument unless the
  second is strictly greater/smaller (`Math.Max` differs on NaN and signed zero), and `bool` values are used
  as numbers in a few places.
- `Math.Pow` and `Math.Exp` call the C runtime's functions on Linux (checked before the pilot: `Math.Pow`
  gave the same bits as Python on a sample). The JIT does not fuse `a*b + c` unless you call
  `Math.FusedMultiplyAdd`.
- Tiered compilation: a method is first compiled quickly and recompiled optimised after many calls;
  `warm_run_s` sees the optimised code. `DOTNET_TieredPGO`, `DOTNET_TieredCompilation` and
  `DOTNET_ReadyToRun` are the usual knobs (tuning).
- Start-up and JIT: `process_s` includes JIT compilation. ReadyToRun (`-p:PublishReadyToRun=true`) or
  Native AOT move it to the build (fair); Native AOT rejects some reflection.
- Threads: `Parallel.For` or `Thread` with your own items and caches per worker; sum results in policy order.
  Deep recursion (about 500 months times a few frames) may need a thread with a larger stack
  (`new Thread(fn, maxStackSize)`).
- Garbage collection: memoisation in `Dictionary<,>` of boxed keys allocates; dense arrays indexed by
  month avoid it.
