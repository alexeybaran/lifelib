#!/usr/bin/env bash
# Stage raw inputs and approved model declarations without any expected outputs.
set -euo pipefail
if [[ ${1:-} == timing ]]; then JULIA_NUM_THREADS="$5"; set -- "$1" "$2" "$3" "$4" "$5" "$(realpath -m "$6")"; fi
cd "$(dirname "$0")"
study="$(cd ../.. && pwd)"
out="${POC4_OUT:-/workspace/poc4-out}/jl"
books="${POC4_BOOKS:-/workspace/poc4-books}"
julia="${STUDY_JULIA:-${JULIA:-/workspace/julia/bin/julia}}"
[[ -x $julia ]] || julia="$(command -v julia)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage"/{bin,models} "$out"
cp "$study/native-study/julia/"{NativeCells,NativeLoop,TemporalSchedule,StaticDevice}.jl "$stage"
cp "$study/native-study/julia/models/"*.jl "$stage/models"
cp "$study/authoring-trial/jl/annual.jl" "$stage/models"
cp "$study/authoring-trial/edits/"*/*.jl "$stage/models"
cp ./main.jl ./changes.jl ./bind.jl ./timing.jl "$stage"
for product in va myga ulsg; do
  book="$study/round2/${product/ulsg/unseen}-inputs"
  d="$stage/$product"; mkdir -p "$d"
  cp -r "$book/data" "$d"
  # Flatten JSON for transport only. No classification or expression parsing.
  jq -r 'to_entries[] | [.key,.value.kind,.value.dtype,.value.value,.value.shape[]?]|@tsv' "$book/data.json" > "$d/schema"
  jq -r '.refs|to_entries[] | [.key,.value.kind,.value.value]|@tsv' "$book/refs.json" > "$d/refs"
  fixture="$study/native-study/fixtures/$product.json"
  jq -r '.assumptions|to_entries[] | [.key,"number",.value]|@tsv' "$fixture" >> "$d/refs"
  jq -r '.numeric|to_entries[] | [.key,.value[]]|@tsv' "$fixture" > "$d/inline"
  jq -r '. as $m | .quantities[] | ($m.calls[.] // [.]) | @tsv' "$book/results.json" > "$d/outputs"
  jq -r '.T,.points' "$book/results.json" > "$d/shape"
  jq -r --arg product "$product" '.discrete[$product][]' "$study/verified/contract.json" > "$d/discrete"
done
for b in 3 4 h2; do
  if [[ -d "$books/$b/data" ]]; then cp -r "$books/$b/data" "$stage/$b"; fi
done
if [[ ${1:-} == diagnostics ]]; then entry=diagnostics.jl; cp diagnostics.jl "$stage"; fi
cd "$stage"
find . -type f -print0 | sort -z | xargs -0 sha256sum > "$out/inputs.sha256"
env -i HOME="$stage" PATH="$stage/bin" JULIA_DEPOT_PATH="$stage/depot:" OPENBLAS_NUM_THREADS=1 \
 "$julia" --threads="${JULIA_NUM_THREADS:-1}" -O3 --startup-file=no "${entry:-main.jl}" "$out" "$@"
