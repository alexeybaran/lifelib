#!/usr/bin/env bash
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
run="${POC5_HOME:-/workspace/scratch/poc5/run}"
back="${POC5_LOOP_BACKEND:-$run/controls/loop-source/devnotes/platform-study/gpu-pilot/backends}"
back="$(realpath "$back")"
(
  cd "$back"
  sha256sum --status -c "$here/pinned-files.sha256"
)
julia="${STUDY_JULIA:-/workspace/scratch/poc5/sdk/julia/bin/julia}"
[[ -x $julia ]] || julia="$(command -v julia)"
export JULIA_DEPOT_PATH="${JULIA_DEPOT_PATH:-/workspace/scratch/poc5/julia-depot:}"
export OPENBLAS_NUM_THREADS=1
threads=1
case "${1:?expected build, run or run-pair}" in
  build)
    if [[ ${2:-} == matched-new1-2 && -z ${POC5_MATCHED_SCHEDULE:-} ]]; then
      printf 'Set POC5_MATCHED_SCHEDULE to the independent new1 prepared control.\n' >&2
      exit 2
    fi
    set -- build "${2:?expected case}" "$(realpath -m "${3:?expected artifact directory}")" "${4:-22}" \
      "${POC5_MATCHED_SCHEDULE:-$run/controls/matched/schedule/va.json}"
    ;;
  run)
    threads="${4:?expected worker count}"
    ;;
  run-pair)
    threads="${3:?expected worker count}"
    ;;
  *) printf 'Unsupported Julia prepared bridge action %s\n' "$1" >&2; exit 2 ;;
esac
exec "$julia" --startup-file=no -t "$threads" -O3 --project="$back/julia" "$here/bridge.jl" "$back" "$@"
