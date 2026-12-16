#!/usr/bin/env bash
# Linux, merged /usr, separate venv. Keep evaluator and previous cases unmounted.
set -euo pipefail
out=$(realpath -m "$1")
shift
mkdir -p "$out"
stage=$(mktemp -d "$out/source.XXXXXXXX")
cd "$(dirname "$0")/../.."
cp --parents platform-choice/p/{run,normalize}.py end-to-end-trial/py/{compiler,models}.py \
   authoring-trial/{lower,py/model}.py next/{regression,acceptance}.py \
   verified/{experiment,oracle,derive,strict/check}.py verified/contract.json \
   gpu-pilot/looptool/*.py gpu-pilot/models/myga/model_config.json \
   gpu-pilot/backends/reference/precision.py \
   gpu-pilot/backends/cpp/{gen.py,run.sh,pyrt.h,kernel*.cuh,host/*.h,host/pilot.cpp} \
   round2/myga-inputs/{formulas.json,refs.json,data.json,data/*.bin} "$stage"
jq '{points,quantities,calls,T,timing_policies,proj_len}' round2/myga-inputs/results.json > "$stage/round2/myga-inputs/results.json"
# The P3 model module eagerly opens VA files even for other products.
mkdir "$stage/round2/va-inputs"
echo '{"Projection":{}}' > "$stage/round2/va-inputs/formulas.json"
echo '{"types":{},"argkinds":{}}' > "$stage/round2/va-inputs/types.json"
echo '{"refs":{}}' > "$stage/round2/va-inputs/refs.json"
(cd "$stage" && find . -type f -print0 | sort -z | xargs -0 sha256sum) > "$out/inputs.sha256"
runtime=$(python -c 'import sys;print(sys.base_prefix)')
venv=$(python -c 'import sys;print(sys.prefix)')
for case in "${@:-myga-transfer}"; do
  for mode in recursive cpu; do
    work=$(mktemp -d "$out/$case-$mode.XXXXXXXX")
    bwrap --unshare-all --die-with-parent --clearenv --ro-bind /usr /usr \
      --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
      --ro-bind /etc/alternatives/awk /etc/alternatives/awk --dev /dev --proc /proc --tmpfs /tmp --ro-bind "$runtime" "$runtime" \
      --ro-bind "$venv" /venv --ro-bind "$stage" /src --bind "$work" /out \
      --setenv PATH /venv/bin:/usr/bin --setenv HOME /tmp --setenv OPENBLAS_NUM_THREADS 1 \
      --setenv PYTHONDONTWRITEBYTECODE 1 --chdir /out \
      /usr/bin/strace -qq -f -e trace=openat,execve -o /out/access.log \
      /venv/bin/python /src/platform-choice/p/run.py "$case" "$mode" /out/report
    echo "$work"
  done
done
