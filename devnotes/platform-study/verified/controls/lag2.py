"""Cross-check an already derived VA revision with the pinned Julia worker."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


root = Path(__file__).resolve().parents[2]
journal = Path(sys.argv[1]).resolve()
revision = journal / 'va/lag2'
plan = revision / 'schedule/va.json'
receipt = json.loads((journal/'va-lag2.json').read_text())
run_info, = (r for r in receipt['runs'] if r['workers'] == 1 and r['book'] == 'shipped')
reference = revision / Path(run_info['out']).name / 'va_results.bin'
if digest(plan) != receipt['schedule_sha256'] or any(
        digest(reference.with_name(name)) != run_info['hashes'][name]
        for name in ['va_results.bin','discrete_shipped.bin']):
    raise ValueError('stale comparison input')
data = root / 'round2/va-inputs'
source = root / 'gpu-pilot/backends/julia'
with tempfile.TemporaryDirectory(dir=revision.parent) as tmp:
    work = Path(tmp)
    project = work / 'julia'
    shutil.copytree(source / 'src', project / 'src')
    for item in ['Project.toml', 'Manifest.toml', 'LocalPreferences.toml']:
        shutil.copyfile(source / item, project / item)
    schedule = work / 'schedule/va.json'
    schedule.parent.mkdir()
    body = json.loads(plan.read_text())
    body['inputs']['dir'] = os.path.relpath(data, schedule.parent)
    schedule.write_text(json.dumps(body))
    env = dict(os.environ, PILOT_DATA=str(data), PILOT_BUILD_DIR=str(work / 'build'),
               PILOT_REPS='3', PILOT_IN_MEMORY='0', PILOT_CPU_SORT='0', PILOT_PIN='0')
    args = [env.get('STUDY_JULIA','julia'), '--startup-file=no', '--threads=1', '-O3',
            '--project=julia', 'julia/src/cli.jl', 'loop-run', 'va', 'shipped', '1', 'f64', 'out']
    start = time.perf_counter()
    run = subprocess.run(args, cwd=work, env=env, text=True, stdout=subprocess.PIPE, check=True)
    stats = json.loads(run.stdout.splitlines()[-1])
    if (not stats['ok'] or stats['errors']['policies'] or stats['errors']['flags']
            or stats['precision'] != 'f64' or stats['policies'] != 23):
        raise RuntimeError(stats)
    result = work / 'out/va_results.bin'
    shape = (23,20,735)
    def read(path):
        if path.stat().st_size != np.prod(shape)*8:
            raise ValueError(path)
        a = np.fromfile(path, '<f8').reshape(shape)
        if not np.isfinite(a).all():
            raise ValueError(path)
        return a
    left = reference.with_name('discrete_shipped.bin')
    right = result.with_name(left.name)
    if left.stat().st_size != 23*22*735*8 or left.read_bytes() != right.read_bytes():
        raise ValueError('missing or unequal discrete states')
    ref, candidate = read(reference), read(result)
    errors = abs(candidate - ref)
    bad = (errors > 1e-6 + 1e-10*abs(ref)) | ((ref == 0) & (candidate != 0))
    print(json.dumps(dict(plan_sha256=digest(plan), cpp_sha256=digest(reference),
                          julia_sha256=digest(result), discrete_sha256=digest(right), shape=shape, stats=stats,
                          wall_checked_s=time.perf_counter()-start, failures=int(bad.sum()),
                          error_quantiles=np.quantile(errors,[0.5,0.95,1]).tolist())))
    if bad.any():
        raise ValueError(np.argwhere(bad)[0])
