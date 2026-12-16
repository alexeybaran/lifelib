#!/usr/bin/env bash
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
study="$(cd "$here/../.." && pwd)"
# Scratch contains raw inputs and native source only.
scratch="${POC5_JULIA_SCRATCH:-${TMPDIR:-/workspace/scratch/poc5/julia}}"
mkdir -p "$scratch"
stage="$(mktemp -d "$scratch/candidate.XXXXXXXX")"
trap 'rm -rf "$stage"' EXIT

action="${1:?expected verify, verify-bench, timing or profile}"
case_label="${2:?expected case label}"
mode="${3:?expected recursive or cpu}"
product=va
case "$case_label" in myga-*) product=myga ;; ulsg-*) product=ulsg ;; esac
book="$study/round2/${product/ulsg/unseen}-inputs"
fixture="$study/native-study/fixtures/$product.json"
default_columns=$(jq '.quantities | length' "$book/results.json")
books="${POC5_BOOKS:-/workspace/scratch/poc5/run/books}"
dataset="$book/data"
case "$case_label" in
  h2-3) dataset="$books/h2/data" ;;
  *-3) dataset="$books/3/data" ;;
  *-4) dataset="$books/4/data" ;;
esac
threads=1
case "$action" in
  query)
    set -- "$action" "$case_label" "$mode" "$product" "${4:?expected zero-based policy row}" "${@:5}"
    ;;
  verify)
    dest="$(realpath -m "${4:?expected output directory}")"
    dataset="${5:-$dataset}"
    set -- "$action" "$case_label" "$mode" "$product" "$dest"
    ;;
  verify-bench)
    dest="$(realpath -m "${4:?expected output directory}")"
    set -- "$action" "$case_label" "$mode" "$product" "$dest" "${5:-$default_columns}"
    ;;
  timing|profile)
    threads="${4:?expected worker count}"
    policies="${5:?expected timing policy count}"
    dest="$(realpath -m "${6:?expected totals file}")"
    columns="${7:-$default_columns}"
    set -- "$action" "$case_label" "$mode" "$product" "$dest" "$policies" "$columns"
    ;;
  *) printf 'Unsupported Julia action %s\n' "$action" >&2; exit 2 ;;
esac
julia="${STUDY_JULIA:-/workspace/scratch/poc5/sdk/julia/bin/julia}"
[[ -x $julia ]] || julia="$(command -v julia)"
cp "$here/"{NativeCells,changes,main,loop,clock}.jl "$stage"
if [[ $action == profile ]]; then cp "$here/profile.jl" "$stage"; fi
mkdir "$stage/models"
cp "$study/native-study/julia/models/$product.jl" "$stage/models/$product.jl"
cp "$here/models/"*.jl "$stage/models"
if [[ -n ${POC5_JULIA_EDIT:-} ]]; then
  cp "$POC5_JULIA_EDIT" "$stage/models/override.jl"
fi
cp -r "$dataset" "$stage/data"
if [[ $action == verify && ${P7_REUSE:-} != "" ]]; then
    cp -r "$book/data" "$stage/baseline"
fi
jq -r 'to_entries[] | [.key,.value.kind,.value.dtype,.value.value,.value.shape[]?]|@tsv' "$book/data.json" > "$stage/schema"
jq -r '.refs|to_entries[] | [.key,.value.kind,.value.value]|@tsv' "$book/refs.json" > "$stage/refs"
jq -r '.assumptions|to_entries[] | [.key,"number",.value]|@tsv' "$fixture" >> "$stage/refs"
jq -r '.numeric|to_entries[] | [.key,.value[]]|@tsv' "$fixture" > "$stage/inline"
jq -r '. as $m | .quantities[] | ($m.calls[.] // [.]) | @tsv' "$book/results.json" > "$stage/outputs"
jq -r '.T,.points' "$book/results.json" > "$stage/shape"
jq -r --arg product "$product" '.discrete[$product][]' "$study/verified/contract.json" > "$stage/discrete"
case "$case_label" in
  *-3|*-4)
    if [[ -f "$dataset/../data.json" ]]; then
      jq -r 'to_entries[] | [.key,.value.kind,.value.dtype,.value.value,.value.shape[]?]|@tsv' "$dataset/../data.json" > "$stage/schema"
    fi
    ;;
esac
cd "$stage"
find . -type f -print0 | sort -z | xargs -0 sha256sum > inputs.sha256
artifact_env=()
if [[ -n ${POC5_JULIA_ARTIFACTS:-} ]]; then
  artifact_env+=("POC5_JULIA_ARTIFACTS=$(realpath -m "$POC5_JULIA_ARTIFACTS")")
fi
if [[ -n ${POC5_JULIA_ASSUME:-} ]]; then
  artifact_env+=("POC5_JULIA_ASSUME=$POC5_JULIA_ASSUME")
fi
env -i HOME="$stage" JULIA_DEPOT_PATH="$stage/depot:" OPENBLAS_NUM_THREADS=1 "${artifact_env[@]}" \
  "$julia" --threads="$threads" -O3 --startup-file=no main.jl "$@"
