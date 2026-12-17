#!/usr/bin/env bash
# Stage only pinned, model-independent runtime sources in a fresh driver.
# POC7_CS_BENCHMARK=1 additionally enables the portfolio timing contract.
set -euo pipefail
if (( $# != 1 )) || [[ ! -d $1 ]]; then
    echo "Usage: stage_native_cs.sh DRIVER_SOURCE_DIRECTORY" >&2
    exit 64
fi
work=$(realpath "$1")
native_dir=$(realpath "${POC7_NATIVE_DIR:-$(dirname "${BASH_SOURCE[0]}")}")
toolkit=$(jq -er '.toolkit | select(test("^[0-9a-f]{40}$"))' "$native_dir/freeze.json")
loop=0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c
: "${KIT:?Set KIT to the toolkit checkout}"
stage=$(mktemp -d "$work/.handover.XXXXXXXX")
trap 'rm -f -- "$stage"/{GapR.cs,Toolkit.cs,Util.cs,Timing.cs,records,handover.json}; rmdir -- "$stage"' EXIT

stage_runtime_source() {
    local dest=$1 repo=$2 pin=$3 path=$4 expected=$5 digest
    git --no-replace-objects -C "$repo" show "$pin:$path" > "$stage/$dest"
    digest=$(sha256sum < "$stage/$dest")
    digest=${digest%% *}
    if [[ $digest != "$expected" ]]; then
        printf 'Unexpected SHA-256 for %s at %s\n' "$path" "$pin" >&2
        exit 1
    fi
    jq -cn --arg path "$path" --arg revision "$pin" --arg sha256 "$digest" \
        '{path:$path,revision:$revision,sha256:$sha256}' >> "$stage/records"
}

if [[ ${POC7_HANDOVER:-1} == 1 ]]; then
stage_runtime_source GapR.cs "$native_dir" "$loop" \
    devnotes/platform-study/gpu-pilot/backends/dotnet/src/R.cs \
    91b922ced9787eb72a42a0026c65986a7ed03a7980dfbfaadaf2fc0ecae9c89a
stage_runtime_source Toolkit.cs "$KIT" "$toolkit" pilot/dotnet/src/Runtime/Runtime.cs \
    0fc05ba3fa17bcfec3cb81938203f5b67c0b71f0c60433e24edac98be8852750
stage_runtime_source Util.cs "$KIT" "$toolkit" pilot/dotnet/src/Runtime/Util.cs \
    df4d966c802131b597eaae74ccee319ce55c9890589acc8efdda611e0255575c
jq --indent 2 -s '.' "$stage/records" > "$stage/handover.json"
fi

# Edit the isolated source only, preserving the exact bytes around each
# anchor. A changed or duplicated anchor invalidates this benchmark stage.
replace_timing_anchor() {
    local old=$1 replacement=$2 prefix suffix
    prefix=${timing%%"$old"*}
    suffix=${timing#*"$old"}
    if [[ $prefix == "$timing" || $suffix == *"$old"* ]]; then
        printf 'Missing or ambiguous timing anchor: %s\n' "$old" >&2
        exit 1
    fi
    timing="$prefix$replacement$suffix"
}
if [[ ${POC7_CS_BENCHMARK:-0} == 1 ]]; then
    # Keep trailing newlines through shell command substitution.
    timing=$(cat "$work/Timing.cs" && printf '.')
    timing=${timing%.}
    if [[ ${POC7_HANDOVER:-1} == 1 ]]; then
    replace_timing_anchor 'for(int i=0;i<length;i++) total[i]+=values[i];' 'int i=0;
                        int stride=System.Numerics.Vector<double>.Count;
                        for(;i<=length-stride;i+=stride)
                        {
                            var acc=new System.Numerics.Vector<double>(total,i);
                            (acc+new System.Numerics.Vector<double>(values,i)).CopyTo(total,i);
                        }
                        for(;i<length;i++) total[i]+=values[i];'
    fi
    replace_timing_anchor 'var seconds=Enumerable.Range(0, mode=="recursive"?3:1).Select(_=>Pass()).ToArray();' 'var reference=(double[])sums[0].Clone();
        var seconds=new double[3];
        for (int pass=0;pass<3;pass++)
        {
            seconds[pass]=Pass();
            if (!sums[0].AsSpan().SequenceEqual(reference))
                throw new InvalidDataException("unstable pass");
        }'
    printf '%s' "$timing" > "$stage/Timing.cs"
    mv -- "$stage/Timing.cs" "$work/"
    if [[ ${CS_PILOT_REPLAY:-0} == 1 ]]; then
        timing=$(cat "$work/Program.cs" && printf '.')
        timing=${timing%.}
        replace_timing_anchor 'var run=clock.Elapsed.TotalSeconds-start;' 'var run=clock.Elapsed.TotalSeconds-start;
                if(report!="full") Timing.VerifyPilot(image,book,mode,cols,values,ids);'
        printf '%s' "$timing" > "$work/Program.cs"
    fi
fi
if [[ ${POC7_HANDOVER:-1} == 1 ]]; then
    mv -- "$stage"/{GapR.cs,Toolkit.cs,Util.cs,handover.json} "$work/"
fi
