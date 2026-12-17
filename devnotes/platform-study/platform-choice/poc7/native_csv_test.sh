#!/usr/bin/env bash
# Exercise the native source path without a Python test runner.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
root=$(realpath -m "${RUN:?set RUN to native scratch}")
mkdir -p "$root"
work=$(mktemp -d "$root/changed-csv.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
export POC7_CSV_ROOT=$work/products
name=fixed_deferred_annuity
mkdir "$POC7_CSV_ROOT"
cp -r "$here/../../../../lifelib/libraries/uslib/products/$name" "$POC7_CSV_ROOT/"
table=$POC7_CSV_ROOT/$name/model_point_table_sec.csv
sed -i '2s/,100000,/,100000.125,/' "$table"
grep -q ',100000.125,' "$table"
case ${1:-} in
    C) args=(Premiums '[0]'); result='"value":100000.125,' ;;
    J) args=(premiums 0); result='value = 100000.125,' ;;
    *) echo "Specify C or J" >&2; exit 64 ;;
esac
query() {
    RUN="$work" timeout -k 8 420 "$here/replay.sh" standalone "$1" query myga-base recursive 0 "${args[@]}"
}
query "$1" > "$work/result"
if [[ $1 == C ]]; then test "$(grep -Fc "$result" "$work/result")" = 2; else grep -q "repeat_hits = 1" "$work/result"; fi
grep -F "$result" "$work/result"
mv "$table" "$table.hidden"
if query "$1" > "$work/refusal" 2>&1; then
    echo 'Accepted missing policy table' >&2
    exit 1
fi
grep -F 'model_point_table_sec.csv' "$work/refusal"
