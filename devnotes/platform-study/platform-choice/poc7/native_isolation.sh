#!/usr/bin/env bash
# Independent smoke test. The launcher receives no prior builds or reference files.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
root=$(realpath -m "${RUN:?set RUN to native scratch}")
mkdir -p "$root"
cd "$here"
run_worker() {
    local tag=$1
    shift
    timeout -k 8 480 strace -f -qq -e trace=execve -o "$root/$tag.trace" \
        /bin/bash "$here/native_run.sh" "$@" >"$root/$tag.log" 2>&1
}
digest() {
    sha256sum < "$1" | cut -d' ' -f1
}
inspect_trace() {
    local file=$1
    # Keep successful executable names only. Ignore failed PATH probes.
    sed -nE 's#^.*execve\("([^"]*)".*\) += 0$#\1#p' "$file" | sed 's@.*/@@' | sort -u |
        jq -Rsc 'split("\n") | map(select(length > 0)) |
          if length == 0 or any(test("^(python|pypy|uv$)";"i")) then error("missing trace or Python execution") else . end'
}
for route in C J; do
    for name in myga-base myga-transfer base-2 amount2-2 ulsg-base S-fee; do
        for mode in recursive cpu; do
            tag=$route-$name-$mode
            output="$root/$tag"
            if [[ ${1:-run} == run ]]; then
                run_worker "$tag" "$route" verify-bench "$name" "$mode" "$output"
            fi
            executables=$(inspect_trace "$output.trace")
            if [[ $route == C ]]; then
                source=$(jq -er '.source|ascii_downcase' "$output/receipt.json")
                image=$(jq -er '.image|ascii_downcase' "$output/receipt.json")
                runtime=dotnet
            else
                artifacts="$root/julia/$name/$mode/verify-bench/artifacts"
                source=$(digest "$artifacts/revision.jl")
                image=$(<"$artifacts/artifact.sha256")
                runtime=julia
            fi
            jq -en --argjson list "$executables" --arg runtime "$runtime" '$list|index($runtime)!=null' >/dev/null
            jq -ces --arg name "$name" --arg route "$route" --arg mode "$mode" \
                --arg src "$source" --arg image "$image" --argjson executables "$executables" \
                --arg hash "$(digest "$output/values.bin")" --arg ids "$(digest "$output/ids.bin")" \
                --arg flags "$(digest "$output/flags.bin")" \
                'map(select(.case==$name and .route==$route and .mode==$mode)) |
                 if length!=1 then error("missing or duplicate reference") else .[0] end |
                 if .full.hashes.ids!=$ids or .full.hashes.flags!=$flags or .validation.checked.strict_errors!=0 or .source!=$src or .validation.checked.output_sha256!=$hash
                 then error("source or report mismatch " + $route + " " + $name + " " + $mode) else
                 {route,case,mode,source,artifact:$image,values:.validation.checked.values,
                  sha256:$hash,ids:$ids,flags:$flags,executables:$executables} end' evidence/wide-all.jsonl
        done
    done
done
