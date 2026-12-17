#!/usr/bin/env bash
# Standalone Roslyn conversion from the native models and raw policy books.
# Verification checks IDs, finite outputs and file identities. Cross-language
# comparisons can read the emitted binary arrays independently.
set -euo pipefail

usage() {
    cat >&2 <<'USAGE'
Usage: native_cs.sh build-driver
       native_cs.sh verify CASE MODE [OUTPUT_DIR]
       native_cs.sh verify-bench CASE MODE [OUTPUT_DIR]
       native_cs.sh timing CASE MODE WORKERS N [TOTALS]
       native_cs.sh query CASE recursive ROW CELL '[typed, arguments]'
MODE is recursive or cpu. ROW is zero-based. CELL is a C# method name.
Set RUN and KIT. Extra books default to RUN/books or set POC4_BOOKS.
CS_EDIT selects a complete source file. P7_BOOK or CS_BOOK selects raw input.
Set POC7_CSV_ROOT to the source products directory for direct CSV input.
In CSV mode P7_BOOK selects only assumptions and report configuration.
CS_ASSUMPTION is a JSON object for a second query with changed assumptions.
Run verify-bench before timing with the same case, mode, flags and inputs.
USAGE
    exit 64
}
fail() { printf '%s\n' "$*" >&2; exit 1; }
action=${1:-}
case $action in
    build-driver) (( $# == 1 )) || usage ;;
    verify|verify-bench) (( $# == 3 || $# == 4 )) || usage ;;
    timing) (( $# == 5 || $# == 6 )) || usage
        [[ $4 =~ ^[1-9][0-9]*$ && $5 =~ ^[1-9][0-9]*$ ]] || usage ;;
    query) [[ $# == 6 && $3 == recursive && $4 =~ ^[0-9]+$ ]] || usage ;;
    *) usage ;;
esac
here=$(realpath "$(dirname "$0")")
engine=$(realpath "$here/../../native-performance-recovery/cs")
RUN=$(realpath -m "${RUN:?set RUN to native scratch}")
KIT=$(realpath "${KIT:?set KIT to the toolkit checkout}")
export RUN KIT POC7_HANDOVER=1 POC7_CS_BENCHMARK=1 POC7_NATIVE_DIR=$here
export POC4_BOOKS="$(realpath -m "${POC4_BOOKS:-$RUN/books}")" POC5_OUT="$RUN/native-cs"
if [[ ${CS_PILOT_REPLAY:-0} == 1 ]]; then
    export POC5_OUT="$RUN/native-cs-pilot"
fi
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 UseSharedCompilation=false
edit=${CS_EDIT:-}
custom_book=${P7_BOOK:-${CS_BOOK:-}}
unset CS_REUSE CS_REUSE_DRIVER CS_ISOLATE CS_EDIT CS_BOOK
driver="$POC5_OUT/cs/driver"
format=binary
if [[ -n ${POC7_CSV_ROOT:-} ]]; then
    POC7_CSV_ROOT=$(realpath -e "$POC7_CSV_ROOT")
    export POC7_CSV_ROOT
    format=csv
fi
if [[ $action == build-driver || ! -f $driver/native.sha256 || ! -f $driver/input-format || $(<"$driver/input-format") != "$format" ]]; then
    bash "$engine/replay.sh" build-driver >&2
    sha256sum "$here"/{stage_native_cs.sh,freeze.json} > "$driver/native.sha256"
    printf '%s\n' "$format" > "$driver/input-format"
fi
(cd "$driver"; sha256sum --quiet -c host.sha256 native.sha256)
(cd "$engine"; sha256sum --quiet -c "$driver/source.sha256")
if [[ $action == build-driver ]]; then printf '%s\n' "$driver"; exit 0; fi

id=$2 mode=$3
[[ $mode == recursive || $mode == cpu ]] || usage
jq -e --arg id "$id" '.cases | index($id) != null' "$here/freeze.json" >/dev/null ||
    fail "Unknown CASE $id. For a custom model set CS_EDIT with a supported base case."
root="$POC5_OUT/$id/$mode"
mkdir -p "$root"
data=$(mktemp -d "$root/input.XXXXXXXX")
trap 'rm -rf -- "$data"' EXIT
mkdir "$data/books"
cp "$driver"/*.cs "$driver"/*.json "$data/"
host=(dotnet "$driver/bin/Trial.dll" "$data" "$root")
width=2
case "$id" in
    myga-*|ulsg-*) name=$id ;;
    M-*|U1) name=myga-base ;;
    S-*) name=ulsg-base ;;
    V-elif) name=regression-guard ;;
    V-elif-threshold*) name=regression-threshold ;;
    V-current-fee*) name=current ;;
    V-guard-year*) name=base ;;
    V-*|U2) name=amount2 ;;
    distinct-new1-3) name=new1; width=3 ;;
    *) base=${id%-alternate}; width=${base##*-}; name=${base%-*} ;;
esac
case $name in
    myga-*|ulsg-*) product=${name%-*}; revision=${name##*-}; key=$name ;;
    *) product=va; revision=${name//-/_}; key=$name-$width ;;
esac
book="$driver/books/$product"
case $id in
    S-alt|S-fee-alt) book="$POC4_BOOKS/withdrawal" ;;
    V-elif-threshold-alt|regression-threshold-2-alternate) book="$POC4_BOOKS/threshold-alternate" ;;
    V-guard-year-alt|V-current-fee-alt|regression-annual-2-alternate) book="$POC4_BOOKS/annual-alternate" ;;
    distinct-new1-3) book="$POC4_BOOKS/distinct" ;;
    h2-3) book="$POC4_BOOKS/h2" ;;
    *-3|*-4) book="$POC4_BOOKS/$width" ;;
esac
if [[ $format == csv && $book != "$driver/books/$product" &&
      $POC7_CSV_ROOT == "$(realpath -m "$here/../../../../lifelib/libraries/uslib/products")" ]]; then
    fail "$id needs its alternate source CSV directory via POC7_CSV_ROOT and matching report metadata via P7_BOOK."
fi
book=$(realpath -e "${custom_book:-$book}")
# Materialize only the selected book. Apply assumption edits to a private copy
# so the full worker, the timing worker and queries see identical references.
selected="$data/books/$product"
mkdir "$selected"
cp "$book/refs.json" "$selected/"
if [[ $format == csv ]]; then
    case $product in
        myga) tables=fixed_deferred_annuity ;;
        va) tables=variable_annuity ;;
        ulsg) tables=guaranteed_ul ;;
    esac
    # Hash the original inputs, never a converted cache. Preserve this
    # manifest for audit and check it again after reading or executing.
    sha256sum "$POC7_CSV_ROOT/$tables"/*.csv > "$data/csv.sha256"
else
    cp -r "$book"/{data,data.json} "$selected/"
fi
jq '{points,T,timing_policies,quantities} + (if has("calls") then {calls} else {} end)' "$book/results.json" > "$selected/results.json"
case $id in
    S-grace) jq '.refs.grace_months.value=3' "$book/refs.json" > "$selected/refs.json" ;;
    S-tax) jq '.refs.premium_tax_rate.value=0.015625' "$book/refs.json" > "$selected/refs.json" ;;
    override-2) jq '.refs.phi_glwb_curr.value=0.0135' "$book/refs.json" > "$selected/refs.json" ;;
esac
ln -s "$product" "$data/books/override"
export CS_BOOK=$selected CS_MODE=$mode CS_NATIVE_WIDTH=$width CS_CACHE=${CS_CACHE:-dense}
source_file="$data/edit-$name.cs"
if [[ -n $edit ]]; then
    cp "$edit" "$source_file"
else
    "${host[@]}" --source "$product" "$revision" > "$data/base.cs"
    case $id in
        M-*|V-*|U1|U2|S-*) dotnet run --file "$here/NativeEdits.cs" -- "$id" "$data/base.cs" > "$source_file" ;;
        *) mv "$data/base.cs" "$source_file" ;;
    esac
fi
if [[ $action == query ]]; then
    cp "$source_file" "$data/edit-$product.cs"
    CS_REVISION=$revision "${host[@]}" query "$product" "$4" "$5" "$6"
    if [[ $format == csv ]]; then sha256sum --quiet -c "$data/csv.sha256"; fi
    exit 0
fi

report=full suffix= label=$name
if [[ $action != verify ]]; then
    report=benchmark
    if [[ $id == amount2-2 ]]; then report=benchmark22; label=$id; fi
    if [[ $name == base ]]; then label=base-2; fi
    suffix=-$report
    export DOTNET_gcServer=1
fi
export CS_REPORT=$report
if [[ ${POC7_ACTIVE_VECTOR:-0} == 1 ]]; then export CS_REDUCTION=active-vector; fi
if [[ ${CS_PILOT_REPLAY:-0} == 1 ]]; then
    export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 DOTNET_TieredCompilation=1 DOTNET_TieredPGO=1
    if [[ $mode == cpu ]]; then
        export DOTNET_gcServer=0 DOTNET_TC_QuickJitForLoops=0 CS_REDUCTION=month-major
    else
        export DOTNET_gcServer=1 DOTNET_TC_QuickJitForLoops=1 CS_REDUCTION=quantity-major
    fi
fi
variant=$name$suffix
if [[ $CS_CACHE != dense ]]; then variant+=-$CS_CACHE; fi
artifact="$root/artifacts/$mode/$variant"
stamp="$artifact/verified.sha256"
fingerprint() {
    (
        cd "$data"
        sha256sum "$product.json" "edit-$name.cs" books/"$product"/*.json
        if [[ $format == csv ]]; then
            cat csv.sha256
        else
            sha256sum books/"$product"/data/*.bin
        fi
        sha256sum "$driver/bin/Trial.dll" "$artifact"/{Policy.dll,identity.json,contract.json}
        if [[ ${CS_PILOT_REPLAY:-0} == 1 ]]; then
            printf 'pilot-jit=%s/%s/%s/%s/%s\n' "$DOTNET_gcServer" "$DOTNET_TC_QuickJitForLoops" \
                "$DOTNET_TieredCompilation" "$DOTNET_TieredPGO" "$DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"
        fi
        for key in "${!CS_@}"; do
            if [[ $key != CS_BOOK && $key != CS_ASSUMPTION ]]; then printf '%s=%q\n' "$key" "${!key}"; fi
        done
    ) | sha256sum
}
check_hash() {
    local actual
    actual=$(sha256sum < "$1")
    [[ ${actual%% *} == "${2,,}" ]] || fail "Digest mismatch for $1"
}
if [[ $action == timing ]]; then
    [[ -s $stamp ]] || fail "Run verify-bench $id $mode before timing"
    fingerprint > "$data/current"
    [[ $(<"$data/current") == "$(<"$stamp")" ]] || fail "Inputs or worker changed. Repeat verify-bench."
    totals=${6:-$root/totals-$4-$5.bin}
    mkdir -p "$(dirname "$totals")"
    "${host[@]}" timing "$label" "$mode" "$5" "$4" "$totals" | tee "$data/result"
    if [[ $format == csv ]]; then sha256sum --quiet -c "$data/csv.sha256"; fi
    check_hash "$totals" "$(jq -er 'select((.runs_s|length)==3) | .output' "$data/result")"
    check_hash "$artifact/Policy.dll" "$(jq -er .image "$data/result")"
    if [[ ${CS_PILOT_REPLAY:-0} == 1 ]]; then
        jq -e --arg layout "$CS_REDUCTION" --arg server "$DOTNET_gcServer" \
            '.driver=="pilot-replay" and .reduction==$layout and .server_gc==($server=="1")' "$data/result" >/dev/null
    fi
    cp "$data/result" "$totals.json"
    exit 0
fi
out=${4:-$root/$report}
mkdir -p "$out" "$artifact"
rm -f -- "$stamp"
"${host[@]}" "$name" | tee "$data/log"
tail -1 "$data/log" > "$data/receipt.json"
check_hash "$source_file" "$(jq -er .source "$data/receipt.json")"
check_hash "$artifact/Policy.dll" "$(jq -er .image "$data/receipt.json")"
if [[ ${CS_PILOT_REPLAY:-0} == 1 && $mode == cpu && $action == verify-bench ]]; then
    jq -e '.handover.fallbacks==0 and .handover.runs>0' "$data/receipt.json" >/dev/null
fi
for field in ids values flags discrete; do
    file="$root/$mode/$key$suffix/$field.bin"
    check_hash "$file" "$(jq -er ".$field" "$data/receipt.json")"
    if [[ ! $file -ef $out/$field.bin ]]; then cp "$file" "$out/"; fi
done
cp "$data/receipt.json" "$out/"
if [[ $format == csv ]]; then
    sha256sum --quiet -c "$data/csv.sha256"
    cp "$data/csv.sha256" "$out/"
fi
fingerprint > "$data/verified"
mv "$data/verified" "$stamp"
