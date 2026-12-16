"""Independent MYGA transfer controls. Only the controls read prepared plans."""
import json
import os
from pathlib import Path
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
sys.path.insert(0, str(STUDY / 'native-performance-recovery'))
from controls import PINS, ROOT, julia_inputs, last_json

BOOK = STUDY / 'round2/myga-inputs'
N = 11200


def extract(repo, rev, dest, *paths):
    dest.mkdir(parents=True)
    with sp.Popen(['git', '-C', repo, 'archive', rev, *paths], stdout=sp.PIPE) as archive:
        sp.run(['tar', 'xf', '-', '-C', dest], stdin=archive.stdout, check=True)
        if archive.wait():
            raise RuntimeError('archive failed')


def back(root):
    return root / 'handover/devnotes/platform-study/gpu-pilot/backends'


def build(root):
    extract(ROOT, PINS['LOOP'], root / 'handover', 'devnotes/platform-study/gpu-pilot/backends')
    extract(os.environ['KIT'], PINS['KIT_REVISION'], root / 'control', 'pilot/dotnet', 'pilot/julia')
    pilot = root / 'control/pilot'
    for path in (pilot / 'dotnet/src/Models/Myga/MygaTuned.g.cs', pilot / 'julia/model/myga.jl'):
        code = path.read_text()
        anchor = 'return acquisition + maintenance * pols_if(t)'
        if code.count(anchor) != 1:
            raise ValueError(path)
        path.write_text(code.replace(anchor, anchor + ' + 0.1875 * pols_if(t)'))
    path = back(root) / 'schedule/myga.json'
    plan = json.loads(path.read_text())
    expense, = [c for c in plan['month']['cells'] if c['name'] == 'expenses']
    ret = expense['stmts'][-1]['else'][-1]
    if ret['s'] != 'return' or ret['x']['b']['b']['name'] != 'pols_if':
        raise ValueError('unexpected expense')
    ret['x'] = dict(ret['x'], a=ret['x'], b=dict(ret['x']['b'],
        a=dict(op='const', type='f64', p='r', value=0.1875)))
    plan['inputs']['dir'] = str(BOOK)
    path.write_text(json.dumps(plan))
    sp.run(['bash','run.sh','loop-build','myga','f64'], cwd=back(root)/'dotnet', check=True)
    sp.run(['dotnet','build','src/Pilot/Pilot.csproj','-c','Release','--disable-build-servers'],
           cwd=pilot/'dotnet', check=True)
    sp.run([sys.executable,pilot/'dotnet/gen/make_spec.py','myga', BOOK/'results.json',root/'spec.json'], check=True)
    sp.run(['julia','--startup-file=no',f'--project={pilot}/julia','-e',
            'using Pkg; Pkg.instantiate(;allow_autoprecomp=false); using JSON, PilotMYGA'], check=True)


def run(root, lang, mode, w, out, shipped):
    pilot = root / 'control/pilot'
    env = dict(os.environ, PILOT_REPS='3', PILOT_DATA=str(BOOK), PILOT_CPU_SORT='0',
               PILOT_VARIANT='tuned-pgo', PILOT_MYGA_SPEC=str(root/'spec.json'))
    julia = ['julia','--startup-file=no',f'-t{w}','-O3',f'--project={pilot}/julia']
    if mode == 'cpu':
        backend = back(root)
        cmd = (['bash',backend/'dotnet/run.sh'] if lang=='cs' else julia+[backend/'julia/src/cli.jl'])
        cmd += ['loop-run','myga','shipped' if shipped else str(N),str(w),'f64',out]
    else:
        if lang == 'cs':
            cmd = ['dotnet',pilot/'dotnet/src/Pilot/bin/Release/net10.0/Pilot.dll','myga',BOOK]
        else:
            inputs, _ = julia_inputs(BOOK, pilot/'julia/model/myga.jl', out/'inputs')
            cmd = julia + [pilot/'julia/src/myga_main.jl',inputs]
        cmd += [out,'shipped' if shipped else f'timing{N}',str(w)]
    with (out/'stdout').open('w') as stream:
        sp.run(cmd, check=True, stdout=stream, env=env)
    if mode == 'cpu':
        r = last_json(out/'stdout')
        if (not r['ok'] or r['errors']['flags'] or r['errors']['policies'] or r['workers'] != w
                or r['precision'] != 'f64' or r['policies'] != (14 if shipped else N)):
            raise ValueError(r)
        return Path(r['out']), r['runs_s']
    r = json.loads((out/'timing_myga.json').read_text())
    if r['threads'] != w or r['book'] != cmd[-2]:
        raise ValueError(r)
    return out/('myga_results.bin' if shipped else 'myga_totals.bin'), [r['warm_run_s']]


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve())
