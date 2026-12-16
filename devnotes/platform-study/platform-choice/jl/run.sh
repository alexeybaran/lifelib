#!/usr/bin/env bash
set -euo pipefail
case_id=$1 mode=$2 dest=$3
work=$(dirname "$dest")
cd "$(dirname "$0")/../../native-performance-recovery/jl"
export POC5_JULIA_ARTIFACTS="$work/artifacts" POC5_JULIA_SCRATCH="$work"
edit=../../platform-choice/jl/edit.jl
case $case_id in
  S-*|V-elif*|V-current-fee*|V-guard-year*)
    base=base-2
    [[ $case_id == S-* ]] && base=ulsg-base
    edit=../../platform-choice/poc7/edits.jl ;;
  *-alternate) base=${case_id%-alternate} ;;
  distinct-new1-3) base=new1-3 ;;
  M-*|U1) base=myga-base ;;
  V-*|U2) base=amount2-2 ;;
  *) base=$case_id ;;
esac
if [[ $base != "$case_id" && $case_id != *-alternate && $case_id != distinct-* ]]; then
    export POC5_JULIA_EDIT="$work/model.jl"
    julia --startup-file=no "$edit" "$case_id" > "$POC5_JULIA_EDIT"
fi
bash ../../platform-choice/jl/stage.sh "$work/tree"
if [[ $case_id == S-grace || $case_id == S-tax ]]; then
    change='"grace_months"=>3'
    [[ $case_id == S-tax ]] && change='"premium_tax_rate"=>1/64'
    sed -i "/product==\"ulsg\"/s/Dict()/Dict(${change//\//\\/})/" "$work/tree/native-performance-recovery/jl/changes.jl"
fi
data=()
if [[ -n ${P7_BOOK:-} ]]; then data=("$P7_BOOK/data"); fi
bash "$work/tree/native-performance-recovery/jl/replay.sh" verify "$base" "$mode" "$dest" "${data[@]}"
