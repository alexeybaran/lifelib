"""Generate and validate the paired C++ portfolio drivers in independent scratch trees."""
import json
import os
from pathlib import Path
import shutil
import sys
import time

import numpy as np
from incumbent import controls, change, STUDY
import csv_cpp
import manifest
import p_wide


def amend(plan, case):
    cells={c['name']:c for c in plan['month']['cells']}
    result=cells['expenses']['stmts'][-1]['else'][-1]
    if result['s']!='return' or any(cells[name]['delay'] for name in ('expenses','pols_if')):
        raise ValueError('unexpected prepared expense')
    def real(op,**kwargs):
        return dict(op=op,type='f64',p='r',**kwargs)
    def const(x):
        return real('const',value=x)
    count=real('cur',name='pols_if')
    if case=='myga-transfer':
        if result['x']['b']['b']['name']!='pols_if':
            raise ValueError('unexpected MYGA expense')
        fee=real('mul',a=const(.1875),b=count)
    elif case=='S-fee':
        order=list(cells)
        if cells['grace_mth']['delay'] or order.index('grace_mth')>=order.index('expenses'):
            raise ValueError('missing current grace count')
        active=dict(op='gt',type='bool',a=dict(op='cur',type='i64',name='grace_mth'),
                    b=dict(op='const',type='i64',value=0))
        fee=real('select',c=active,a=real('mul',a=const(.125),b=count),b=const(0.))
    else:
        raise ValueError(case)
    result['x']=real('add',a=result['x'],b=fee)


def csv_enabled(side):
    return side == 'F' and bool(os.environ.get('POC7_CSV_ROOT'))


def prepare(root,case,side,work):
    model=manifest.product(case)
    target=work/'schedule'/(model+'.json')
    target.parent.mkdir(parents=True)
    if side=='H':
        base,matched=controls.stage_loop(root)
        source=matched if case=='amount2-2' else base
        path=source/'schedule'/target.name
    elif side=='F':
        screen=root/'screen/P'/case/'cpu'
        path=screen/'artifacts'/target.name
        source,=[file.parent for file in screen.glob('tmp*/cpp') if file.is_dir()]
        if controls.digest(source/'schedule'/target.name)!=controls.digest(path):
            raise ValueError('checked schedule changed')
    else:
        raise ValueError(side)
    plan=json.loads(path.read_text())
    if side=='H' and case in ('myga-transfer','S-fee'):
        amend(plan,case)
    if side=='F' and case=='base-2':
        if [q['name'] for q in plan['quantities'][20:]]!=['lapse_wd_factor','bonus_pp']:
            raise ValueError('unexpected diagnostic columns')
        plan['quantities']=plan['quantities'][:20]
    book=STUDY/'round2'/(controls.PRODUCTS[model][1]+'-inputs')
    plan['inputs']['dir']=str(book)
    expected=json.loads((root/'gold'/(case+'.json')).read_text())['columns']
    if case=='base-2':
        expected=expected[:20]
    if [q['name'] for q in plan['quantities']]!=expected:
        raise ValueError('wrong quantity order')
    target.write_text(json.dumps(plan))
    shutil.copytree(source/'cpp',work/'cpp',ignore=shutil.ignore_patterns('build','results','.deps'))
    host=work/'cpp/host/pilot.cpp'
    change(host,'#pragma omp for schedule(dynamic, 1)','#pragma omp for schedule(static)')
    change(host,'schedule dynamic, chunk 1: a shared task counter','static assignment')
    change(host,'    for (int r = 0; r < reps(); ++r) runs.push_back(once());','''    const auto verified = totals;
    const auto reference_values = res;
    const auto decisions = disc;
    auto require_clean = [&]() {
        auto error = errors_of(wb, 4);
        if (error.flags || error.policies || totals != verified ||
            res != reference_values || disc != decisions)
            throw std::runtime_error("inconsistent warm pass");
    };
    require_clean();
    for (int r = 0; r < reps(); ++r) {
        runs.push_back(once());
        require_clean();
    }''')
    if side=='H':
        anchor='        require_clean();\n    }'
        change(host,anchor,anchor+'\n    if (shipped) write_i64(out + "/policy.bin", B->f_point_id, N);')
    env=dict(os.environ,PILOT_CXXFLAGS_EXTRA='-ffp-contract=off')
    csv=csv_cpp.stage(work,model) if csv_enabled(side) else None
    if csv is None and (work/'cpp/host/csv_data').exists():
        raise ValueError('CSV source requires POC7_CSV_ROOT')
    wide=p_wide.cpp_stage(work,env) if p_wide.enabled(side) else None
    controls.invoke(['bash',work/'cpp/run.sh','loop-build',model,'f64'],work/'build',env=env)
    report=controls.last_json(work/'build/stdout.log')
    result=dict(plan=controls.digest(target),original=controls.digest(path),build=report)
    if csv is not None:
        result['csv']=csv
    if wide is not None:
        wide.update(p_wide.cpp_check(work/'cpp/build'/model/'f64/bin/pilot',report))
        result['wide']=wide
    return result


def run(root,case,side,workers,n=None):
    model=manifest.product(case)
    key=controls.PRODUCTS[model][1]
    variant='F-wide' if p_wide.enabled(side) else side
    csv=csv_enabled(side)
    work=root/'portfolio'/case/'cpp'/(variant+'-csv' if csv else variant)
    if n is None:
        if work.exists():
            work.rename(work.with_name(work.name+'-'+str(time.time_ns())))
        provenance=prepare(root,case,side,work)
    binary=work/'cpp/build'/model/'f64/bin/pilot'
    receipt=work/'validated.json'
    artifact=controls.digest(binary)
    if n is not None:
        provenance=json.loads(receipt.read_text())
        if provenance['artifact']!=artifact:
            raise ValueError('unverified worker')
    if csv and provenance['csv']['inputs']!=csv_cpp.snapshot(model):
        raise ValueError('CSV inputs changed since validation')
    folder=work/'runs'/str(time.time_ns())
    out=folder/'out'
    out.mkdir(parents=True)
    data=STUDY/'round2'/(key+'-inputs')
    env=dict(os.environ,PILOT_DATA=str(data),PILOT_REPS='3',PILOT_CPU_SORT='0',
             OMP_NUM_THREADS=str(workers),OMP_DYNAMIC='FALSE')
    if csv:
        env.pop('PILOT_DATA',None)
        env['POC7_CSV_ROOT']=str(Path(env['POC7_CSV_ROOT']).resolve())
    else:
        env.pop('POC7_CSV_ROOT',None)
    stamp=controls.invoke([binary,'loop-run','shipped' if n is None else str(n),str(workers),out],folder,env=env)
    worker=controls.last_json(folder/'stdout.log')
    if csv:
        inputs=provenance['csv']['inputs']
        if (worker.get('input_format')!='csv' or worker['data']!=inputs['directory'] or
                inputs!=csv_cpp.snapshot(model)):
            raise ValueError('CSV worker read a different book')
    with np.load(root/'gold'/(case+'.npz')) as ref:
        expected=ref['values'][:,:20] if case=='base-2' else ref['values']
        if n is None:
            for column,name in [('discrete','discrete_shipped'),('ids','policy')]:
                if not np.array_equal(ref[column].ravel(),np.fromfile(out/(name+'.bin'),'<i8')):
                    raise ValueError(column)
    if not worker['ok'] or worker['precision']!='f64' or worker['workers']!=workers or             worker['policies']!=(n or len(expected)) or worker['errors']['flags'] or worker['errors']['policies']:
        raise ValueError(worker)
    output=out/(f'totals_{n}.bin' if n else key+'_results.bin')
    checked=controls.verify_values(output,expected,n)
    digest=checked['output_sha256']
    result=dict(runs_s=worker['runs_s'],outputs=[digest]*3,verified_output=digest,
                artifact=artifact,verified_artifact=artifact,flags=0,worker=worker,
                checked=checked,stamp=stamp,case=case,side=side)
    if n is None:
        result.update(provenance)
        receipt.write_text(json.dumps(result))
    if csv:
        result['csv']=provenance['csv']
    if p_wide.enabled(side) and n is not None:
        result['wide']=provenance['wide']
    controls.append(root/'loops.jsonl',result)
    return result


if __name__=='__main__':
    root=Path(os.environ['RUN'])
    for case in sys.argv[1:]:
        for side in ('H','F'):
            print(case,side,run(root,case,side,1)['checked'],flush=True)
