#!/usr/bin/env bash
# Run in a clean exported tree. Supply STUDY_DOTNET, TOOLKIT and optionally STUDY_JULIA and JULIA_DEPOT_PATH.
set -euo pipefail
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
dest=$(mktemp -d "${PWD}/controls.XXXXXX")
echo "Controls in $dest"
git -C "$repo" archive d6c569c8311c1f702e93863d30e2adf5a64b228e devnotes/platform-study | tar -xf - -C "$dest"
cd "$dest/devnotes/platform-study/native-study"
export PATH="$(dirname "$STUDY_DOTNET"):$PATH"
"$STUDY_DOTNET" build cs/NativeStudy.csproj -c Release
run_suite() {
  local platform=$1 bridge=$2 suffix=$3
  python bench_loops.py --book 256 --workers 1 --reps 3 --pilot "$platform" --pilot "$bridge" --out "build/control$suffix"
  python study.py run --platform "$platform" --mode fast --book shipped --out "build/shipped$suffix"
  python check_native_loop.py --platform "$platform" --mode fast --points 128 --out "build/edits$suffix"
  for book in shipped 256; do
    python bench_loops.py --platform "$platform" --mode native-recursive --mode fast --book "$book" --workers 1 --reps 3 --out "build/native${book%shipped}$suffix"
  done
}
run_suite cs cs-roslyn ""
if [[ -n ${STUDY_JULIA:-} ]]; then
  run_suite julia julia-memory "-jl"
fi
python "$repo/devnotes/platform-study/verified/controls/check_controls.py" cs control native native256
if [[ -n ${STUDY_JULIA:-} ]]; then
  python "$repo/devnotes/platform-study/verified/controls/check_controls.py" julia control native native256
fi
python bench_loops.py --platform cs --mode native-recursive --mode fast --book timing --workers 1 --reps 1 --out build/timing
python "$repo/devnotes/platform-study/verified/controls/check_controls.py" cs timing
test "$(git -C "$TOOLKIT" rev-parse HEAD)" = cac62ffaca21f09b3815764fb4bd4c7c3d3231f7
for task in va unseen; do
  test -e "$TOOLKIT/pilot-package/$task-inputs" || ln -s "$PWD/../round2/$task-inputs" "$TOOLKIT/pilot-package/$task-inputs"
done
for m in myga va ulsg; do
  bash "$TOOLKIT/pilot/dotnet/run.sh" build "$m"
done
python bench_loops.py --book shipped --workers 1 --pilot-recursive cs --pilot-toolkit "$TOOLKIT" --out build/original
python "$repo/devnotes/platform-study/verified/controls/check_controls.py" cs original
if [[ -n ${STUDY_JULIA:-} ]]; then
  PILOT_MYGA_INPUTS="" PILOT_UNSEEN_INPUTS="" PILOT_VA_INPUTS="" \
    python bench_loops.py --book shipped --workers 1 --model myga --model va --pilot-recursive julia --pilot-toolkit "$TOOLKIT" --out build/original-jl
  python "$repo/devnotes/platform-study/verified/controls/ulsg_fixture.py" "$TOOLKIT"
  mkdir -p build/ulsg-fix
  PILOT_UNSEEN_INPUTS="" "$STUDY_JULIA" --startup-file=no --threads=1 -O3 --project="$TOOLKIT/pilot/julia" \
    "$TOOLKIT/pilot/julia/src/unseen_main.jl" "$PWD/build/ulsg-inputs" "$PWD/build/ulsg-fix" shipped 1 tuned
  python ../round2/unseen-inputs/check_unseen.py shipped build/ulsg-fix ../round2/unseen-inputs
  python "$repo/devnotes/platform-study/verified/controls/check_toolkit_jl.py" build/original-jl
fi
