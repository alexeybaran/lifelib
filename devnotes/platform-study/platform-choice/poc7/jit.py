"""Static JIT inspection of checked C# reports. Do not infer elapsed time."""
import json
from pathlib import Path
import re
import sys
import trial

root,gold=map(Path,sys.argv[1:])
case=root.name
receipt=trial.screen.check.validate(root/'cpu'/case,case,gold=gold)
receipt.pop('checked_s')
loaded=json.loads((root/'load.jsonl').read_text().splitlines()[-1])
worker=root/'artifacts/cpu'/case.removesuffix('-2')/'Policy.dll'
if loaded['image'].lower()!=trial.screen.verify.digest(worker):
    raise ValueError('image mismatch')
assembly=(root/'jit.txt').read_text()
methods=assembly.split('; Assembly listing for method ')[1:]
run,=[method for method in methods if method.startswith('NativeStudy.Models.Projection:Run(')]
print(json.dumps(dict(case=case, image=loaded['image'], report=receipt, methods=len(methods),
                      jit_sha256=trial.screen.verify.digest(root/'jit.txt'),
                      run_bytes=int(re.search(r'Total bytes of code (\d+)',run)[1]),
                      call_sites=len(re.findall(r'^\s+call\s',run,re.M)),
                      range_check_sites=run.count('CORINFO_HELP_RNGCHKFAIL'))))
