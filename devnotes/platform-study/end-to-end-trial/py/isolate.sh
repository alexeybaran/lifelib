#!/usr/bin/env bash
# Build the changed amount2 model in a new mount/user/network namespace.
set -euo pipefail
cd "$(dirname "$0")/../.."
home=${POC4_HOME:-/workspace}
work=$(mktemp -d "$home/poc4-isolated.XXXXXX")
echo "$work" >&2
mkdir "$work/src" "$work/out"
cp --parents end-to-end-trial/py/{compiler,models}.py \
   authoring-trial/{lower,py/model}.py next/{regression,acceptance}.py \
   verified/{oracle,experiment,derive,strict/check}.py verified/{contract,bindings}.json \
   gpu-pilot/models/va/{adjustments,model_config}.json gpu-pilot/looptool/*.py \
   gpu-pilot/backends/reference/precision.py gpu-pilot/backends/cpp/{gen.py,run.sh,pyrt.h,*.cuh,host/*.h,host/pilot.cpp} \
   round2/va-inputs/{refs,formulas,types,data}.json round2/va-inputs/data/*.bin "$work/src"
python - "$work/src" <<'PY'
import json,pathlib,sys
p=pathlib.Path("round2/va-inputs/results.json")
r=json.loads(p.read_text())
(pathlib.Path(sys.argv[1])/p).write_text(json.dumps({k:r[k] for k in ("points","proj_len","T","quantities","calls","timing_policies")}))
PY
cat > "$work/src/end-to-end-trial/py/inside.py" <<'PY'
from compiler import *
root = Path("/out")
assert not (root/"schedule").exists() and not Path("/workspace").exists()
model, cfg, book, schema, cells = stage(root,"amount2")
build=e.build(root,model)
exe=root/"cpp/build/va/f64/bin/pilot"
dst=root/"result"
dst.mkdir()
run=json.loads(e.run(root,exe,"loop-run","shipped","1",dst,PILOT_DATA=str(book),PILOT_REPS="1"))
assert run["ok"] and not run["errors"]["flags"] and run["precision"]=="f64"
print(json.dumps(dict(build=build,run=run,binary=e.digest(exe),source=e.digest(root/"formulas.json"),
                      plan=e.digest(root/"schedule/va.json"),header=e.digest(exe.parent/"model.h"),
                      outputs={x.name:e.digest(x) for x in dst.iterdir()})))
PY
(cd "$work/src"; find . -type f -print0 | sort -z | xargs -0 sha256sum) > "$work/files"
py=$(python -c 'import sys;print(sys.prefix)')
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH "$py/bin:/usr/bin:/bin" \
   --setenv OPENBLAS_NUM_THREADS 1 --setenv HOME /tmp --setenv PYTHONDONTWRITEBYTECODE 1 \
   --ro-bind /etc/alternatives/awk /etc/alternatives/awk --ro-bind /usr /usr --ro-bind /lib /lib --ro-bind /lib64 /lib64 --ro-bind /bin /bin \
   --ro-bind "$py" "$py" --dev /dev --proc /proc --tmpfs /tmp \
   --ro-bind "$work/src" /src --bind "$work/out" /out --chdir /src/end-to-end-trial/py \
   strace -f -e trace=openat,execve -o /out/trace python inside.py >"$work/result.json"
cat "$work/result.json"
