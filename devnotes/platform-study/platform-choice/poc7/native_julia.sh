#!/usr/bin/env bash
# Standalone Julia worker. RUN holds scratch and receipts. KIT is the
# handover git checkout. POC4_BOOKS defaults to RUN/books for extra inputs.
set -euo pipefail

usage() {
    cat >&2 <<'USAGE'
Usage: native_julia.sh verify CASE MODE OUTPUT_DIR
       native_julia.sh verify-bench CASE MODE OUTPUT_DIR [COLUMNS]
       native_julia.sh timing CASE MODE WORKERS POLICIES TOTALS_FILE [COLUMNS]
       native_julia.sh query CASE recursive ROW CELL [INTEGER_KEY ...]
MODE is cpu or recursive. ROW is zero-based.
POC5_JULIA_EDIT selects an explicit Julia revision. P7_BOOK selects a book.
POC7_CSV_ROOT selects the source products directory for shipped books.
POC5_JULIA_ASSUME=NAME=VALUE additionally repeats a query with that reference.
USAGE
    exit 2
}
(( $# >= 4 )) || usage
action=$1 id=$2 mode=$3
shift 3
[[ $mode == recursive || $mode == cpu ]] || usage
here=$(cd "$(dirname "$0")" && pwd)
study=$(realpath "$here/../..")
jq -e --arg id "$id" '.cases | index($id) != null' "$here/freeze.json" >/dev/null ||
    { printf 'Unknown PoC 7 case %s\n' "$id" >&2; exit 2; }
RUN=$(realpath -m "${RUN:?set RUN to a scratch root}")
KIT=$(realpath "${KIT:?set KIT to the pinned handover checkout}")
export RUN KIT
export POC7_HANDOVER=1 POC7_REPORT_MODE=$mode POC7_JL_BENCHMARK=0
julia=${STUDY_JULIA:-$(command -v julia)}
julia=$(realpath "$julia")
# The shared staging script invokes Julia by name.
export PATH="$(dirname "$julia"):$PATH"
threads=1
case "$action" in
    verify)
        (( $# == 1 )) || usage
        args=("$(realpath -m "$1")") ;;
    verify-bench)
        (( $# <= 2 )) || usage
        POC7_JL_BENCHMARK=1
        args=("$(realpath -m "$1")")
        columns=${2:-} ;;
    timing)
        (( $# == 3 || $# == 4 )) || usage
        [[ $1 =~ ^[1-9][0-9]*$ && $2 =~ ^[1-9][0-9]*$ ]] || usage
        POC7_JL_BENCHMARK=1
        threads=$1
        args=("$(realpath -m "$3")" "$2")
        columns=${4:-} ;;
    query)
        [[ $mode == recursive && $# -ge 2 ]] || usage
        args=("$@") ;;
    *) usage ;;
esac

# Select the original native model and apply the requested source revision.
base=$id edit=
case "$id" in
    S-*) base=ulsg-base; edit="$here/edits.jl" ;;
    V-elif*|V-current-fee*|V-guard-year*) base=base-2; edit="$here/edits.jl" ;;
    M-*|U1) base=myga-base; edit="$here/../jl/edit.jl" ;;
    V-*|U2) base=amount2-2; edit="$here/../jl/edit.jl" ;;
    *-alternate) base=${id%-alternate} ;;
    distinct-new1-3) base=new1-3 ;;
esac
case "$base" in
    myga-*) product=myga ;;
    ulsg-*) product=ulsg ;;
    *) product=va ;;
esac
fixture="$study/native-study/fixtures/$product.json"
shipped="$study/round2/${product/ulsg/unseen}-inputs"
books=${POC4_BOOKS:-${POC5_BOOKS:-$RUN/books}}
book=$shipped
reuse=0
case "$id" in
    S-alt|S-fee-alt) book="$books/withdrawal"; reuse=1 ;;
    V-elif-threshold-alt) book="$books/threshold-alternate"; reuse=1 ;;
    V-guard-year-alt|V-current-fee-alt) book="$books/annual-alternate"; reuse=1 ;;
    regression-annual-2-alternate) book="$books/annual-alternate" ;;
    regression-threshold-2-alternate) book="$books/threshold-alternate" ;;
    distinct-new1-3) book="$books/distinct" ;;
    h2-3) book="$books/h2" ;;
    *-3|*-4) book="$books/${id: -1}" ;;
esac
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    if [[ $book != "$shipped" || $(realpath -m "${P7_BOOK:-$book}") != "$(realpath "$shipped")" ]]; then
        printf 'The CSV worker requires the shipped product book for %s\n' "$id" >&2
        exit 2
    fi
    POC7_CSV_ROOT=$(realpath -e "$POC7_CSV_ROOT")
else
    book=$(realpath "${P7_BOOK:-$book}")
    [[ -d $book/data ]] || { printf 'Missing input data in %s\n' "$book" >&2; exit 2; }
fi
if (( POC7_JL_BENCHMARK )); then
    if [[ -z $columns && $id == amount2-2 ]]; then columns=22; fi
    args+=("${columns:-$(jq '.quantities | length' "$book/results.json")}")
fi

mkdir -p "$RUN"
work=$(mktemp -d "$RUN/julia.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
artifacts=$(realpath -m "${POC5_JULIA_ARTIFACTS:-$RUN/julia/$id/$mode/$action/artifacts}")
bash "$here/../jl/stage.sh" "$work/tree"
engine="$work/tree/native-performance-recovery/jl"
stage="$work/worker"
mkdir -p "$stage/models"
cp "$engine/"{NativeCells,changes,main,loop,clock}.jl "$stage/"
cp "$study/native-study/julia/models/$product.jl" "$engine/models/"*.jl "$stage/models/"
if [[ -n ${POC5_JULIA_EDIT:-} ]]; then
    cp "$POC5_JULIA_EDIT" "$stage/models/override.jl"
elif [[ -n $edit ]]; then
    (cd "$engine" && "$julia" --startup-file=no "$edit" "$id") > "$stage/models/override.jl"
fi
if [[ $id == S-grace || $id == S-tax ]]; then
    change='"grace_months"=>3'
    [[ $id != S-tax ]] || change='"premium_tax_rate"=>1/64'
    pattern='Dict()'
    replacement="Dict($change)"
    applied=0
    while IFS= read -r line; do
        if [[ $line == *'product=="ulsg"'*'Dict()'* ]]; then
            line=${line/"$pattern"/"$replacement"}
            (( ++applied ))
        fi
        printf '%s\n' "$line"
    done < "$engine/changes.jl" > "$stage/changes.jl"
    (( applied == 1 )) || exit 1
fi

# Preserve the worker's file interface and hashing order for every action,
# including alternate inputs, without requiring the study harness.
cd "$stage"
csv_env=()
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    source "$engine/replay.sh"
    stage_csv_book "$product" "$engine" "$stage"
    csv_env+=("POC7_CSV_ROOT=$POC7_CSV_ROOT")
else
    cp -r "$book/data" data
    if [[ $action == verify && $reuse == 1 ]]; then cp -r "$shipped/data" baseline; fi
    jq -r 'to_entries[] | [.key,.value.kind,.value.dtype,.value.value,.value.shape[]?]|@tsv' "$book/data.json" > schema
fi
jq -r '.refs|to_entries[] | [.key,.value.kind,.value.value]|@tsv' "$book/refs.json" > refs
jq -r '.assumptions|to_entries[] | [.key,"number",.value]|@tsv' "$fixture" >> refs
jq -r '.numeric|to_entries[] | [.key,.value[]]|@tsv' "$fixture" > inline
jq -r '. as $m | .quantities[] | ($m.calls[.] // [.]) | @tsv' "$book/results.json" > outputs
jq -r '.T,.points' "$book/results.json" > shape
jq -r --arg product "$product" '.discrete[$product][]' "$study/verified/contract.json" > discrete
shopt -s globstar dotglob
for path in ./**; do
    if [[ -f $path ]]; then printf '%s\0' "$path"; fi
done | sort -z > "$work/files"
mapfile -d '' -t files < "$work/files"
sha256sum "${files[@]}" > inputs.sha256
if [[ $action == timing ]]; then
    verified="$RUN/julia/$id/$mode/verify-bench/artifacts"
    [[ $verified != "$artifacts" ]] || exit 1
    cmp "$verified/inputs.sha256" inputs.sha256
    if [[ -n ${POC7_CSV_ROOT:-} ]]; then cmp "$verified/csv.sha256" csv.sha256; fi
    target=${args[0]}
    mkdir -p "$(dirname "$target")"
    args[0]="$work/totals.bin"
fi
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    mkdir -p "$artifacts"
    cp csv.sha256 "$artifacts/"
    if [[ $action == query ]]; then cp inputs.sha256 "$artifacts/"; fi
    verify_csv_book "$stage"
fi
status=0
env -i HOME="$stage" JULIA_DEPOT_PATH="$stage/depot:" OPENBLAS_NUM_THREADS=1 \
    "${csv_env[@]}" \
    POC5_JULIA_ARTIFACTS="$artifacts" POC5_JULIA_ASSUME="${POC5_JULIA_ASSUME:-}" \
    "$julia" --threads="$threads" -O3 --startup-file=no main.jl \
    "$action" "$base" "$mode" "$product" "${args[@]}" || status=$?
if [[ -n ${POC7_CSV_ROOT:-} ]]; then verify_csv_book "$stage"; fi
if (( status != 0 )); then exit "$status"; fi
if [[ $action == timing ]]; then
    for stamp in inputs.sha256 artifact.sha256 revision.jl; do
        cmp "$verified/$stamp" "$artifacts/$stamp"
    done
    mv -- "$work/totals.bin" "$target"
fi
