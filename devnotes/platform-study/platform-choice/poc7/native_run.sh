#!/usr/bin/env bash
# Standalone native conversions for the tuned release. No evaluator, reference
# output, compiled control or Python environment is required.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
route=${1:?expected C or J}
shift
export RUN=$(realpath -m "${RUN:?set RUN to native scratch}")
export KIT=$(realpath "${KIT:?set KIT to the toolkit checkout}")
export POC7_NATIVE_DIR=$here
export POC7_CSV_ROOT=$(realpath -e "${POC7_CSV_ROOT:-$here/../../../../lifelib/libraries/uslib/products}")
[[ -d $POC7_CSV_ROOT ]] || exit 1
mkdir -p "$RUN"
# Constrain lookup to the requested runtime and basic staging tools. A missing
# interpreter or tool is an error, never a request to install a package.
tools=$(mktemp -d "$RUN/tools.XXXXXXXX")
trap 'rm -rf -- "$tools"' EXIT
case $route in
    C) sdk=dotnet; entry=native_cs.sh ;;
    J) sdk=julia; entry=native_julia.sh ;;
    *) echo 'Expected C or J' >&2; exit 64 ;;
esac
for tool in "$sdk" bash env git jq cat cp cmp cut date dirname find grep head ln mkdir mktemp mv readlink realpath rm rmdir sed sha256sum sort tail tee tr wc xargs; do
    ln -s "$(type -P "$tool")" "$tools/$tool"
done
unset PYTHONHOME PYTHONPATH VIRTUAL_ENV POC7_FULL_MEMO POC7_STAGE
export PATH="$tools" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export POC7_HANDOVER=1 POC7_COMPACT=1 POC7_WIDE=1 POC7_TURBO=1 POC7_VA22=1
export POC7_PILOT_SPACE=1 POC7_FLUSH=1 POC7_INTERIOR=1 POC7_RANGE=1 POC7_DENSE=1
if [[ $route == J ]]; then
    case ${POC7_JULIA_PROFILE:-dense} in
        dense) ;;
        handover|unary)
            # Original compact schedule, checked tail and column-major accumulation.
            unset POC7_VA22 POC7_FLUSH POC7_INTERIOR POC7_RANGE POC7_DENSE ;;
        *) echo "Unknown Julia profile" >&2; exit 64 ;;
    esac
fi
export CS_HANDOVER=1 CS_SCHEDULE=compact CS_HANDOVER_HOT=1 CS_INLINE_SAFE=1 CS_WIDE=1
export CS_TURBO=1 CS_VA22=1 CS_PARTITION=24 CS_PREFIX=1 CS_FAST=1 CS_MEMO_ROWS=1 POC7_ACTIVE_VECTOR=1
if [[ ${POC7_REPLAY:-0} == 1 ]]; then
    if [[ $route == C ]]; then
        export CS_PILOT_REPLAY=1
    elif [[ ${3:-} == recursive ]]; then
        unset POC7_VA22 POC7_FLUSH POC7_INTERIOR POC7_RANGE POC7_DENSE
    fi
fi
source "$here/runtime.sh"
if [[ ${1:-} == resident ]]; then
    shift
    if [[ $route == J ]]; then
        entry=native_resident.sh
    else
        entry=../cs/resident.sh
        export POC7_RESIDENT_DRIVER=$RUN/native-cs/cs/driver
        if [[ ${CS_PILOT_REPLAY:-0} == 1 ]]; then export POC7_RESIDENT_DRIVER=$RUN/native-cs-pilot/cs/driver; fi
        if [[ -z ${POC7_CSV_ROOT:-} && ! -e $POC7_RESIDENT_DRIVER/native.sha256 ]]; then
            bash "$here/native_cs.sh" build-driver >&2
        fi
    fi
fi
bash "$here/$entry" "$@"
