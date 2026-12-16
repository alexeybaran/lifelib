"""Fresh Linux network and filesystem namespaces per revision and evaluation mode."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from package import HERE, STUDY, command, digest, identities, stage

sys.path.insert(0, str(STUDY / 'end-to-end-trial/eval'))
from check import validate, require

CASES = ('M-forward', 'M-reverse', 'myga-base', 'myga-transfer')


def verify(home, target, key, mode):
    inputs = STUDY / 'round2/myga-inputs/data'
    override = target / 'models/override.jl'
    override.unlink(missing_ok=True)
    label = key
    if key.startswith('M-'):
        label = 'myga-base'
        with override.open('w') as stream:
            subprocess.run(['julia', '--startup-file=no', HERE / 'edit.jl', key],
                           cwd=HERE, stdout=stream, check=True)
    paths = [*target.glob('*.jl'), *target.glob('models/*.jl'), *inputs.glob('*.bin')]
    paths.extend(target / f for f in ('schema', 'refs', 'inline', 'outputs', 'shape', 'discrete'))
    with (target / 'inputs.sha256').open('w') as stream:
        for path in sorted(paths):
            name = 'data/' + path.name if path.parent == inputs else path.relative_to(target)
            print(digest(path), name, sep='  ', file=stream)
    out = home / 'julia-isolation' / key / mode
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=out))
    extra = ['--setenv', 'POC5_JULIA_ARTIFACTS', '/out/artifacts',
             '--ro-bind', shutil.which('strace'), '/trace',
             '/trace', '-f', '-qq', '-s', '512', '-o', '/out/opens.log', '-e', 'trace=openat,execve']
    cmd = command(target, inputs, work, label, mode, '/out/report', extra)
    result = subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE)
    (work / 'stdout.log').write_text(result.stdout)
    audit(home, target, key, mode, work)


def audit(home, target, key, mode, work):
    row = validate(work / 'report', key, home / 'gold')
    require(digest(target / 'inputs.sha256') == digest(work / 'artifacts/inputs.sha256'), 'input drift')
    row.pop('checked_s')
    art = work / 'artifacts'
    original = home / 'screen/J' / key / mode / 'artifacts'
    before, after = identities(target, original, mode)
    require((art / 'artifact.sha256').read_text().strip() == after, 'code drift')
    require(digest(art / 'revision.jl') == digest(original / 'revision.jl'), 'revision drift')
    if mode == 'cpu':
        audit = json.loads((work / 'stdout.log').read_text().splitlines()[0])
        require(audit['demand_cell_methods'] == 0 and audit['artifact_sha256'] == after, 'fallback')
        row.update(audit)
    trace = work / 'opens.log'
    successful = [line for line in trace.read_text().splitlines() if ' = -1 ' not in line]
    opens = sorted(set(re.findall(r'openat\([^,]+, "([^"]+)"', '\n'.join(successful))))
    launches = [line for line in successful if 'execve(' in line]
    require(len(launches) == 1 and '/app/runtime/bin/julia' in launches[0], 'unexpected process')
    require(any('models/myga.jl' in path for path in opens), 'missing model read')
    row.update(case=key, mode=mode, screen=before, mounted=after, route='J',
               inputs=digest(art / 'inputs.sha256'), revision=digest(art / 'revision.jl'),
               trace=digest(trace), process=launches[0].split('execve(')[1], unique_opens=len(opens),
               model_files=[p for p in opens if p.endswith('.jl') and '/runtime/' not in p])
    print(json.dumps(row, sort_keys=True), flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        target, _ = stage(Path(tmp))
        for key in sys.argv[2:] or CASES:
            require(key in CASES, 'unknown case')
            for mode in ('cpu', 'recursive'):
                verify(Path(sys.argv[1]).resolve(), target, key, mode)
