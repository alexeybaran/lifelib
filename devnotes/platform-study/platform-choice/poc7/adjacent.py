"""Rebind ULSG to adjacent large labels with independent unchanged financial gold."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
import trial


def probe(root,route,mode):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        tmp=Path(tmp)
        book=tmp/'book'
        baseline=trial.options(root,'S-alt')[0]
        shutil.copytree(baseline,book)
        ids=np.fromfile(book/'data/point_id.bin','<i8')
        ids[:2]=[2**53,2**53+1]
        ids.tofile(book/'data/point_id.bin')
        gold=tmp/'gold'
        gold.mkdir()
        with np.load(root/'gold/S-alt.npz') as data:
            arrays={**data,'ids':ids}
        np.savez(gold/'S-alt.npz',**arrays)
        meta=json.loads((root/'gold/S-alt.json').read_text())
        meta['ids']=ids.tolist()
        meta['digests']['ids']=trial.screen.check.hashed(ids)
        meta['inputs']=trial.screen.reference.fingerprint(book)
        (gold/'S-alt.json').write_text(json.dumps(meta))
        work=tmp/'S-alt'/mode
        work.mkdir(parents=True)
        (tmp/'ulsg-base').symlink_to(root/'screen'/route/'ulsg-base')
        env=dict(os.environ,P7_REUSE='ulsg-base',P7_BOOK=str(book))
        command=trial.P6/trial.screen.DIRS[route]/'run.sh'
        completed=subprocess.run(['bash',command,'S-alt',mode,work/'report'],env=env,capture_output=True,text=True)
        if completed.returncode:
            raise RuntimeError((route,mode,completed.stderr[-1200:],completed.stdout[-600:]))
        result=trial.screen.check.validate(work/'report','S-alt',gold)
        result.pop('checked_s')
        if route=='J':
            trial.screen.check.validate(work/'baseline','ulsg-base',root/'gold')
        file={'P':'pilot' if mode=='cpu' else 'effective.json','C':'Policy.dll','J':'artifact.sha256'}[route]
        image=trial.screen.verify.digest(work/'artifacts'/file)
        if image!=trial.screen.verify.digest(tmp/'ulsg-base'/mode/'artifacts'/file):
            problem=Path(tempfile.mkdtemp(prefix='identity-',dir=root))
            shutil.copytree(work/'artifacts',problem/'observed')
            shutil.copytree(tmp/'ulsg-base'/mode/'artifacts',problem/'baseline')
            raise ValueError(f'worker drift {route} {mode} at {problem}')
        print(json.dumps(dict(route=route,mode=mode,first_ids=ids[:2].tolist(),artifact=image,
                              report=result),sort_keys=True),flush=True)


if __name__=='__main__':
    for route in 'CPJ':
        for mode in ('cpu','recursive'):
            probe(Path(os.environ['RUN']),route,mode)
