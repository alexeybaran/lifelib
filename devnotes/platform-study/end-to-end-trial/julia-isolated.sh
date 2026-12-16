#!/usr/bin/env bash
# The normal Julia launcher has already staged all inputs before invoking this wrapper.
set -euo pipefail
export JULIA_SDK="${JULIA_SDK:-$(dirname "$(dirname "$(realpath "$(command -v julia)")")")}"
mkdir -p "$POC4_HOME/julia-isolated"
export POC4_OUT="$POC4_HOME/julia-isolated"
export STUDY_JULIA="$POC4_OUT/sandbox"
printf '#!/bin/bash\nset -euo pipefail\nsdk=%q\n' "$JULIA_SDK" > "$STUDY_JULIA"
cat >> "$STUDY_JULIA" <<'INNER'
out=$5
shift 5
/usr/bin/bwrap --unshare-all --die-with-parent --clearenv \
 --ro-bind /usr/lib /usr/lib --ro-bind /usr/lib64 /usr/lib64 \
 --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
 --ro-bind /etc/ld.so.cache /etc/ld.so.cache --ro-bind /etc/os-release /etc/os-release \
 --ro-bind /usr/bin/strace /trace --ro-bind "$sdk" /sdk \
 --proc /proc --dev /dev --tmpfs /tmp --bind "$PWD" /trial --chdir /trial --bind "$out" /result \
 --setenv HOME /trial --setenv PATH /sdk/bin --setenv JULIA_DEPOT_PATH /trial/depot: \
 --setenv OPENBLAS_NUM_THREADS 1 /trace -f -qq -e trace=openat,execve -o /result/open.log \
 /sdk/bin/julia --threads=1 -O3 --startup-file=no main.jl /result "$@"
INNER
chmod +x "$STUDY_JULIA"
bash jl/replay.sh check amount2-2
gzip -cn "$POC4_OUT/jl/open.log" > "$POC4_OUT/open.log.gz"
PYTHONPATH="eval:${PYTHONPATH:-}" python - <<'PY'
from check import collect
raise SystemExit(collect(['amount2-2'],['jl']))
PY
