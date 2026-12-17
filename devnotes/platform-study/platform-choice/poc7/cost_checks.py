"""Reapply each isolated deletion and verify route receipts, with no production credit."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from cost_sources import git

TRIAL_PIN="5e39f9b6b14b9022fea3fc3dd25dd6ae01a73cee"


def reductions(study,dest,measure):
    raw=Path(__file__).resolve().parent/'evidence'
    rows=[]
    for route in 'PCJ':
        name='simplify-'+route
        receipt=json.loads((raw/(name+'.json')).read_text())
        patch=(raw/(name+'.patch')).read_bytes()
        source=receipt['file']
        if source.startswith('/') or '..' in Path(source).parts:
            raise ValueError('invalid reduction path')
        if not patch.startswith(f'--- a/{source}\n+++ b/{source}\n'.encode()) or patch.count(b'\n+++ b/')!=1:
            raise ValueError('wrong reduction target')
        before=git(study,'show',TRIAL_PIN+':devnotes/platform-study/'+source)
        with tempfile.TemporaryDirectory(dir=dest) as folder:
            copy=Path(folder)/source
            copy.parent.mkdir(parents=True,exist_ok=True)
            copy.write_bytes(before)
            subprocess.run(['git','apply','--no-index','-'],cwd=folder,input=patch,check=True)
            after=copy.read_bytes()
        counts=[]
        for data,version,label in [(before,'baseline','before'),(after,'amended','after')]:
            if hashlib.sha256(data).hexdigest()!=receipt[version]:
                raise ValueError('stale reduction '+source)
            occupied,sloc,_=measure(data.decode(),Path(source).suffix[1:])
            if receipt[label]!=len(occupied):
                raise ValueError('reduction count '+source)
            counts.append(len(sloc))
        removed=sum(s.startswith(b'-') for s in patch.splitlines()[2:])
        added=sum(s.startswith(b'+') for s in patch.splitlines()[2:])
        if (receipt['route'],receipt['added'],receipt['removed'])!=(route,added,removed):
            raise ValueError('reduction receipt '+source)
        rows.append(dict(route=route,baseline=TRIAL_PIN,file=source,patch_sha256=hashlib.sha256(patch).hexdigest(),
                         before_sloc=counts[0],after_sloc=counts[1],raw_removed=removed,raw_added=added,
                         sloc_change=counts[1]-counts[0],checked_reports=len(receipt['results']),
                         credited=0))
    with (dest/'cost_reductions.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    return rows
