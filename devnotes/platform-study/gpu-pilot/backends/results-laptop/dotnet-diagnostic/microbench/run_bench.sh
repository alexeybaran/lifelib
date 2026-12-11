#!/usr/bin/env bash
# Builds and runs both micro-benchmarks, .NET then C++ then .NET again. Usage: run_bench.sh ARGS_DIR OUT_DIR
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
B="$(cd "$HERE/../../.." && pwd)"     # backends/
ARGS="$1"; OUT="$2"; W="${BENCH_WORK:-$HOME/ddiag/mb}"
mkdir -p "$OUT" "$W"; cp "$HERE/Bench.cs" "$HERE/Bench.csproj" "$HERE/bench.cpp" "$W/"
export DOTNET_ROOT="$B/dotnet/.toolchain/dotnet" PATH="$B/dotnet/.toolchain/dotnet:$PATH" DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
export NUGET_PACKAGES="$B/dotnet/.toolchain/nuget"
(cd "$W" && dotnet build -c Release -nologo -v q -p:UseSharedCompilation=false -nodeReuse:false > build.log 2>&1) || { tail -20 "$W/build.log"; exit 1; }
CXXF="$(grep -o '^CXXFLAGS="[^$]*' "$B/cpp/run.sh" | sed 's/^CXXFLAGS="//')"
g++ $CXXF -DCXXF="\"$CXXF\"" "$W/bench.cpp" -ldl -o "$W/bench_cpp"
dotnet "$W/bin/Release/net10.0/Bench.dll" "$ARGS" > "$OUT/bench-dotnet-1.tsv"
"$W/bench_cpp" "$ARGS" > "$OUT/bench-cpp.tsv"
dotnet "$W/bin/Release/net10.0/Bench.dll" "$ARGS" > "$OUT/bench-dotnet-2.tsv"
objdump -T "$W/bench_cpp" | grep -E ' (pow|expm1|log1p|dlvsym)$' > "$OUT/bench-cpp-imports.txt" || true
cat "$OUT/bench-dotnet-1.tsv" "$OUT/bench-cpp.tsv" "$OUT/bench-dotnet-2.tsv"
