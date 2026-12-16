"""Recheck measured files and match the timed workers to the 16-column validation runs."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import numpy as np

from bench import MODES, env_for, N, control
from controls import digest, last_json, verify_values, PINS


def generated(path):
    # Macro line comments retain the temporary source directory. Keep line numbers.
    code = (path/'report.jl').read_text()
    stable = re.sub(r'#= [^\n]*?/candidate\.[a-zA-Z0-9]+/(loop|fast)\.jl:', r'#= \1.jl:', code)
    return dict(code=hashlib.sha256(stable.encode()).hexdigest(),
                revision=digest(path/'revision.jl'), inputs=digest(path/'inputs.sha256'))


def audit(root, gold):
    data = np.load(gold/'myga-transfer.npz')
    expected = data['values']
    info = dict(cpu=next(line.split(':')[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                         if line.startswith('model name')), affinity=sorted(os.sched_getaffinity(0)),
                quota=Path('/sys/fs/cgroup/cpu.max').read_text().strip(),
                pins={k:PINS[k] for k in ('LOOP','KIT_REVISION')},
                sdk=sp.check_output(['dotnet','--version'],text=True).strip(),
                julia=sp.check_output(['julia','--version'],text=True).strip(),
                gold={k:digest(gold/(k+'.npz')) for k in ('myga-base','myga-transfer','M-forward','M-reverse','U1')})
    for mode in MODES:
        folder = root/'verify-16'/mode
        if not folder.exists():
            sp.run(['bash', root/'native/jl/replay.sh','verify-bench','myga-transfer',mode,folder,'16'],
                   env=env_for(root,folder),check=True)
        for key in ('ids','flags'):
            if not np.array_equal(np.fromfile(folder/(key+'.bin'),'<i8'),data[key].ravel()):
                raise ValueError(key)
        info['jl-'+mode] = dict(generated(folder/'artifacts'),**verify_values(folder/'values.bin',expected))
        image = root/f'build/cs/artifacts/{mode}/myga-transfer-benchmark'
        info['cs-'+mode] = {key:digest(image/key) for key in ('Policy.dll','Source.cs','Generated.cs','plan.json')}
    info['controls'] = {str(f.relative_to(root)):digest(f) for f in [
        control.back(root)/'schedule/myga.json',control.back(root)/'dotnet/build/myga/loop-f64/bin/Release/net10.0/Backend.dll',
        root/'control/pilot/dotnet/src/Pilot/bin/Release/net10.0/Pilot.dll',root/'control/pilot/julia/model/myga.jl']}
    for line in (root/'pairs.jsonl').read_text().splitlines():
        row = json.loads(line)
        mode,lang,w = row['mode'], row['lang'], row['workers']
        for who in row['order']:
            out = root/f"pair-{row['pair']}-{lang}-{mode}-{w}-{who}"
            file, = out.glob('*.bin')
            for k,v in verify_values(file,expected,N).items():
                if row[who][k] != v:
                    raise ValueError((out,k))
            if who == 'candidate':
                r = last_json(out/'stdout')
                if lang == 'jl':
                    if generated(out/'artifacts') != generated(root/'verify-16'/mode/'artifacts'):
                        raise ValueError(f'Julia worker changed in {out}')
                elif r['image'].lower() != info['cs-'+mode]['Policy.dll']:
                    raise ValueError(f'C# image changed in {out}')
    (root/'audit.json').write_text(json.dumps(info,indent=2,sort_keys=True)+'\n')


if __name__ == '__main__':
    audit(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
