#!/usr/bin/env bash
# Replay one checked report in a fresh process. Keep traces outside the checkout.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
root=$(realpath -m "${RUN:?set RUN to the prepared evaluation scratch path}")
export POC7_CSV_ROOT=$(realpath -e "${POC7_CSV_ROOT:-$here/../../../../lifelib/libraries/uslib/products}")
[[ -d $POC7_CSV_ROOT ]] || exit 1
folder="$root/csv-reports"
mkdir -p "$folder"
if [[ ${1:-} == audit ]]; then
    exec python "$here/csv_audit.py" "$folder" "$root/gold" --products "$POC7_CSV_ROOT"
fi
route=${1:?expected P, P-compiled, C or J}
name=${2:?expected revision}
mode=${3:?expected recursive or cpu}
case "$name" in myga-base|myga-transfer|base-2|amount2-2|ulsg-base|S-fee) ;; *) exit 64 ;; esac
case "$mode" in recursive|cpu) ;; *) exit 64 ;; esac
case "$route" in
    P-compiled)
        [[ $mode == recursive ]] || exit 64
        output="$folder/compiled-$name"
        cmd=(turbo incumbent verify --side F --case "$name" --workers 1) ;;
    P|C|J)
        export RUN=$folder
        output="$folder/$route-$name-$mode"
        cmd=(standalone "$route" verify-bench "$name" "$mode" "$output") ;;
    *) exit 64 ;;
esac
if [[ -f $output.trace || -f $output.log ]]; then
    previous=$(mktemp -d "$folder/prior.XXXXXXXX")
    for path in "$output" "$output.trace" "$output.log"; do
        if [[ -e $path ]]; then mv "$path" "$previous/"; fi
    done
fi
timeout -k 8 510 strace -f -qq -s 256 -e trace=execve,openat -o "$output.trace" \
    /bin/bash "$here/replay.sh" "${cmd[@]}" >"$output.log" 2>&1 ||
    { tail -12 "$output.log" >&2; exit 1; }
