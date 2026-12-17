#!/usr/bin/env bash
# Test the same disposable native tree used by verification and timing.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
source "$here/runtime.sh"
stage=$(mktemp -d "$RUN/handcheck.XXXXXXXX")
POC7_HANDOVER=1 bash "$here/../jl/stage.sh" "$stage"
(
    cd "$stage/native-performance-recovery/jl"
    julia -O0 --startup-file=no "$here/pilot_recursion.jl"
)
julia -O0 --startup-file=no "$here/j_handover_test.jl"
julia -O0 --startup-file=no -e 'const POC7_HANDOVER=true; include(ARGS[1])' "$here/j_keys_test.jl"
for mode in cpu recursive; do
    tree=$(mktemp -d "$RUN/compactcheck.XXXXXXXX")
    POC7_HANDOVER=1 POC7_COMPACT=1 POC7_PILOT_SPACE=1 POC7_REPORT_MODE=$mode \
        bash "$here/../jl/stage.sh" "$tree"
    (
        cd "$tree/native-performance-recovery/jl"
        test_file=compact_test.jl
        if [[ $mode == recursive ]]; then test_file=pilot_space_test.jl; fi
        julia -O0 --startup-file=no "$here/$test_file"
    )
done
