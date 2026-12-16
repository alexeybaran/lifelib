"""Publish small development receipts after all writers have stopped."""
import json
from pathlib import Path
import shutil
import sys

import diagnostics
import trial

root=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
raw=out/'evidence'
raw.mkdir(parents=True,exist_ok=True)
rows=trial.collect(root)
trial.report(out,rows)
(raw/'runs.jsonl').write_text(''.join(json.dumps(row,sort_keys=True)+'\n' for row in rows))
diagnostics.inspect(root)
for name in ('cs-structure.csv','attempts.jsonl','faults.jsonl','before-preview.json',
             'after-preview.json','before-release.json','after-release.json'):
    if (root/name).is_file():
        shutil.copyfile(root/name,raw/name)
with (raw/'references.jsonl').open('w') as stream:
    for case in trial.manifest.cases:
        if case in trial.screen.NEGATIVE:
            continue
        metadata=root/'gold'/(case+'.json')
        row=json.loads(metadata.read_text())
        print(json.dumps(dict(case=case,inputs=row['inputs'],columns=row['columns'],
                              labels=row['labels'],digests=row['digests'],
                              oracle=trial.screen.verify.digest(metadata)),sort_keys=True),file=stream)
