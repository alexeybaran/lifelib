"""Balanced release MYGA transfer screen. Never reuse preview measurements."""
import argparse
from itertools import permutations
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time

import numpy as np

from paired import HERE, P5, SEED, PRODUCTS, append, bench, digest, verify_values
from controls import invoke, last_json
sys.path.insert(0,str(HERE.parent/'end-to-end-trial/eval'))
import check

CASE = 'myga-transfer'
COUNT = 11200
ROUTES = ('p','cs','jl')


def prepare(root, folder, language):
    start = time.perf_counter()
    if language == 'p':
        stamp = invoke([sys.executable,HERE/'p/run.py',CASE,'cpu',folder/'report'], folder,
                       env=dict(os.environ,P6_RELEASE='1'))
        reference = check.validate(folder/'report',CASE,root/'gold')
        binary = folder/'artifacts/pilot'
        status = json.loads((folder/'artifacts/status.json').read_text())
        flags = status['toolchain']['cflags']
        if '-O1' in flags or '-O3' not in flags or '-ffp-contract=off' not in flags:
            raise ValueError(flags)
        proof = dict(identity={'pilot':digest(binary)},shipped=reference,invocation=stamp,flags=flags)
    else:
        if language == 'cs':
            driver = root/'native/cs/driver'
            link = folder/'build/cs/driver'
            link.parent.mkdir(parents=True,exist_ok=True)
            link.symlink_to(driver)
            os.environ['CS_REUSE_DRIVER'] = str(driver)
        proof = bench.prepare_candidate(root,(language,'cpu','myga',1,'base'),folder,False)
    proof['through_check_s'] = time.perf_counter()-start
    (folder/'checked.json').write_text(json.dumps(proof))
    return proof


def cpp(root, folder, validated, workers):
    binary = validated/'artifacts/pilot'
    identity = json.loads((validated/'checked.json').read_text())['identity']
    check.require(digest(binary)==identity['pilot'],'stale executable')
    env = dict(os.environ,PILOT_DATA=str(HERE.parent/'round2/myga-inputs'),PILOT_REPS='1',
               OMP_NUM_THREADS=str(workers))
    stamp = invoke([binary,'loop-run','timing',str(workers),folder],folder,env=env)
    worker = last_json(folder/'stdout.log')
    check.require(worker['ok'] and worker['errors']['flags']==worker['errors']['policies']==0
                  and worker['precision']=='f64' and worker['workers']==workers
                  and worker['policies']==COUNT and worker['warmup_s']>0, 'bad run')
    seconds, = worker['runs_s']
    check.require(seconds>0,'bad timer')
    (folder/'myga_totals.bin').rename(folder/'totals.bin')
    with np.load(root/'gold/myga-transfer.npz') as gold:
        checked = verify_values(folder/'totals.bin',gold['values'],COUNT)
    return dict(seconds=seconds,policies=COUNT,worker=worker,**stamp,**identity,**checked)


def run(root, stage, resume, limit):
    PRODUCTS['myga'] = (COUNT,'myga',CASE,16)
    out = root/'triad'
    out.mkdir(exist_ok=True)
    subprocess.run(['bash',HERE/'jl/stage.sh',stage],check=True)
    bench.HERE = stage/P5.name
    (bench.HERE/'cs').symlink_to(P5/'cs')
    main = bench.HERE/'jl/main.jl'
    marker = '    planner = mode =='
    code = main.read_text()
    check.require(code.count(marker)==1,'driver drift')
    main.write_text(code.replace(marker,'    native = replace(native, "#= $(pwd())/loop.jl:" => "#= loop.jl:")\n'+marker))
    manifest = dict(host=bench.host_identity(), gold=digest(root/'gold/myga-transfer.npz'),
                    paths={str(p.relative_to(HERE)):digest(p) for p in
                           (Path(__file__),HERE/'p/run.py',HERE/'jl/stage.sh',HERE/'p/normalize.py')},
                    driver=digest(root/'native/cs/driver/bin/Trial.dll'),julia=digest(main),
                    base=json.loads((HERE/'freeze.json').read_text())['base'],seed=SEED)
    manifest = json.loads(json.dumps(manifest))
    path = out/'manifest.json'
    if path.exists():
        check.require(resume and json.loads(path.read_text())==manifest,'stale benchmark')
    else:
        path.write_text(json.dumps(manifest,sort_keys=True))
    for language in ROUTES:
        folder = out/language
        if not (folder/'checked.json').exists():
            folder.mkdir(exist_ok=True)
            proof = prepare(root,folder,language)
            append(out/'builds.jsonl',dict(language=language,**proof))
    orders = list(permutations(ROUTES))
    random.Random(SEED).shuffle(orders)
    journal = out/'blocks.jsonl'
    blocks = list(bench.read_rows(journal)) if journal.exists() else []
    grid = [(i,w,o) for i,o in enumerate(orders) for w in ([1,4] if i%2==0 else [4,1])]
    for k,(i,w,order) in enumerate(grid):
        target = out/str(i)/str(w)
        if k<len(blocks):
            row = blocks[k]
            check.require((row['block'],row['workers'],tuple(row['order']))==(i,w,order)
                          and row['manifest']==digest(path),'block drift')
            with np.load(root/'gold/myga-transfer.npz') as gold:
                for lang in order:
                    result = verify_values(target/lang/'totals.bin',gold['values'],COUNT)
                    check.require(result['output_sha256']==row[lang]['output_sha256'],'totals drift')
            continue
        if k >= len(blocks)+limit:
            raise SystemExit('Incomplete screen')
        row = dict(block=i,workers=w,order=order,manifest=digest(path))
        for lang in order:
            print(i,w,lang,flush=True)
            if lang=='p':
                row[lang] = cpp(root,target/lang,out/lang,w)
            else:
                row[lang] = bench.candidate(root,(lang,'cpu','myga',w,'base'),target/lang,out/lang)
        append(journal,row)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--limit',type=int,default=12)
    args=parser.parse_args()
    root=args.root.resolve()
    for key in list(os.environ):
        if key.startswith(('CS_','POC5_JULIA_','PILOT_')):
            del os.environ[key]
    os.environ.update(OPENBLAS_NUM_THREADS='1',PILOT_CPU_SORT='0',POC5_JULIA_SCRATCH=str(root/'tmp'))
    with bench.processor_lock(root), tempfile.TemporaryDirectory(dir=root/'tmp') as tmp:
        run(root,Path(tmp),args.resume,args.limit)
