"""Checked FP64 transfer comparison on the current host."""
import argparse
import json
import os
from pathlib import Path
import subprocess as sp
import math
import numpy as np

import control
from control import N
from controls import append, digest, last_json, verify_values

MODES = ('cpu','recursive')
LANGS = ('cs','jl')


def env_for(root, out):
    return dict(os.environ, FAST_PROJECT=str(root/'libraries/pilot/julia'),
                POC5_JULIA_SCRATCH=str(root/'temp'), POC5_OUT=str(root/'build'),
                POC5_JULIA_ARTIFACTS=str(out/'artifacts'))


def candidate(root, lang, mode, w, out):
    target = out/'totals.bin'
    args = [str(N), str(w)] if lang == 'cs' else [str(w), str(N)]
    cmd = ['bash',root/f'native/{lang}/replay.sh','timing','myga-transfer',mode,*args,target]
    with (out/'stdout').open('w') as stream:
        sp.run(cmd, check=True, stdout=stream, env=env_for(root,out))
    r = last_json(out/'stdout')
    if r['flags'] or r['columns'] != 16 or r.get('n',r.get('policies')) != N or r.get('threads',r.get('workers')) != w:
        raise ValueError(r)
    return target, r['runs_s']


def check(gold, folder):
    checked = verify_values(folder/'values.bin',gold['values'])
    for k in ('discrete','ids','flags'):
        file = folder/f'{k}.bin'
        if not np.array_equal(np.fromfile(file,'<i8'), gold[k].ravel()):
            raise ValueError(file)
        checked[k] = digest(file)
    return checked


def verify(root, gold):
    rows = []
    for case in ('myga-transfer','myga-base'):
        with np.load(gold/f'{case}.npz') as expected:
            for lang in LANGS:
                for mode in MODES:
                    if lang == 'jl':
                        path = root/'verified-jl'/case/mode
                        sp.run(['bash',root/'native/jl/replay.sh','verify',case,mode,path],
                               env=env_for(root,path), check=True)
                        if case == 'myga-transfer':
                            folder = root/'verify-16'/mode
                            sp.run(['bash',root/'native/jl/replay.sh','verify-bench',case,mode,folder,'16'],
                                   env=env_for(root,folder),check=True)
                            verify_values(folder/'values.bin', expected['values'])
                    else:
                        path = root/'build/cs'/mode/case
                    rows.append(dict(case=case,lang=lang,mode=mode,**check(expected,path)))
                    if case=='myga-transfer':
                        if lang=='cs':
                            checked = verify_values(root/'build/cs'/mode/(case+'-benchmark')/'values.bin',expected['values'])
                            rows.append(dict(case='transfer-16',lang=lang,mode=mode,**checked))
                        out = root/f'shipped-{lang}-{mode}'
                        out.mkdir()
                        file, _ = control.run(root,lang,mode,1,out,True)
                        record = verify_values(file,expected['values'])
                        if mode=='cpu':
                            decisions = out/'discrete_shipped.bin'
                            if not np.array_equal(np.fromfile(decisions,'<i8'),expected['discrete'].ravel()):
                                raise ValueError(decisions)
                            record['discrete'] = digest(decisions)
                        rows.append(dict(case='control-transfer',lang=lang,mode=mode,**record))
    (root/'checks.json').write_text(json.dumps(rows,indent=2)+'\n')


def measure(root, gold, pairs):
    timings = root/'pairs.jsonl'
    checks = json.loads((root/'checks.json').read_text())
    if len(checks) != 14:
        raise ValueError('incomplete verification')
    if timings.exists():
        raise FileExistsError(timings)
    with np.load(gold/'myga-transfer.npz') as data:
        expected = data['values']
    for pair in range(pairs):
        for mode in MODES:
            for lang in LANGS:
                for w in (1,4):
                    order = ('control','candidate') if (pair+LANGS.index(lang)+(w==4))%2==0 else ('candidate','control')
                    row = dict(pair=pair,mode=mode,lang=lang,workers=w,policies=N,order=order)
                    for name in order:
                        out = root/f'pair-{pair}-{lang}-{mode}-{w}-{name}'
                        out.mkdir()
                        if name == 'control':
                            file, runs = control.run(root,lang,mode,w,out,False)
                        else:
                            file, runs = candidate(root,lang,mode,w,out)
                        if not runs or not all(math.isfinite(x) and x>0 for x in runs):
                            raise ValueError(runs)
                        row[name] = dict(runs=runs,seconds=min(runs),**verify_values(file,expected,N))
                    append(timings,row)
                    print(pair,lang,mode,w,row['control']['seconds']/row['candidate']['seconds'],flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('gold',type=Path)
    parser.add_argument('--pairs',type=int,default=2)
    args = parser.parse_args()
    root = args.root.resolve()
    for key in list(os.environ):
        if key.startswith(('PILOT_', 'CS_', 'POC5_', 'DOTNET_')):
            os.environ.pop(key)
    os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',DOTNET_gcServer='1',
                      DOTNET_TC_QuickJitForLoops='0',DOTNET_TieredPGO='1')
    if args.pairs < 2 or args.pairs % 2:
        parser.error('use a positive even pair count')
    verify(root,args.gold)
    measure(root,args.gold,args.pairs)


if __name__ == '__main__':
    main()
