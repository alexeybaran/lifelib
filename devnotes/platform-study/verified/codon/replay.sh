#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
prefix="$PWD/build/codon"
plan="${PLAN:?set PLAN to the checked RUN/va/lag2 directory}"
toolkit="${TOOLKIT:-/workspace/toolkit}"
test "$(git -C "$toolkit" rev-parse HEAD)" = cac62ffaca21f09b3815764fb4bd4c7c3d3231f7
export PARTS_DIR="$toolkit/pilot-package/toolchains/codon"
export PILOT_CODON="$prefix/codon-0.20.8-linux-x86_64/bin/codon"
if [[ ! -x "$PILOT_CODON" ]]; then sh "$PARTS_DIR/install-codon.sh" "$prefix" >&2; fi
"$PILOT_CODON" --version >&2
run=$(mktemp -d "$prefix/work.XXXXXX")
echo "Codon work directory $run" >&2
mkdir -p "$run/schedule/runtime" "$run/codon"
src=../gpu-pilot/backends/codon
cp "$src"/*.codon "$src/run.sh" "$run/codon/"
cp "$plan/schedule/va.json" "$run/schedule/"
# run.sh checks existence at build time. Add the actual data only after compilation.
mkdir "$run/schedule/runtime/data"
export PILOT_BUILD_DIR="$run/build" PILOT_REPS=7
sed -i 's/^LOOP_CODON_FLAGS=(-release --fp-contract=fast)/LOOP_CODON_FLAGS=(-release --fp-contract=off)/;s/--fp-contract=fast (host-native target; FMA contraction on/--fp-contract=off (host-native target; FMA contraction off/' "$run/codon/run.sh"
bash "$run/codon/run.sh" loop-build va f64
cp -r ../round2/va-inputs/{data,data.json} "$run/schedule/runtime/"
for n in 1 4; do
    bash "$run/codon/run.sh" loop-run va shipped "$n" f64 "$run/out$n" | tee "$run/report$n.json"
    python codon/verify.py "$plan" "$run" "$n"
done
