"""Fresh .NET builds under the P5 read-only SDK mount and no network."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
study = here.parents[1]
sys.path.insert(0,str(study/'end-to-end-trial/eval'))
from check import validate, require, e

root = Path(sys.argv[1]).resolve()
for case in ('myga-base','myga-transfer','M-forward','M-reverse','U1'):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        name = case if case.startswith('myga') else 'myga-base'
        env = dict(os.environ, POC5_OUT=tmp, CS_ISOLATE='1', CS_MODE='both', CS_REPORT='full')
        for k in ('CS_EDIT','CS_BOOK','CS_REUSE','CS_REUSE_DRIVER','CS_SCRATCH'):
            env.pop(k,None)
        driver = study / 'native-performance-recovery/cs'
        if name != case:
            edit = work/'model.cs'
            edit.write_bytes(subprocess.check_output(['dotnet','run','--file',here/'../poc7/NativeEdits.cs','--',case,driver/'models/myga.cs']))
            env['CS_EDIT'] = str(edit)
        result = subprocess.run(['bash',driver/'replay.sh',name],env=env,check=True,capture_output=True,text=True)
        logs = [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]
        trace = work/'cs/open.log'
        for mode in ('recursive','cpu'):
            report = work/'cs'/mode/name
            row = validate(report,case,gold=root/'gold')
            row.pop('checked_s')
            actual, = [r for r in logs if r.get('key')==name and r.get('mode')==mode]
            src = root/'screen/C'/case/mode/'artifacts/Source.cs'
            require(actual['source'].lower()==e.digest(src),'screen source drift')
            require(all(actual[k].lower()==v for k,v in row['hashes'].items()),'runtime output drift')
            row.update(route='C',mode=mode,case=case,source=actual['source'],image=actual['image'],
                       plan=actual['plan'],trace=e.digest(trace),opens=trace.read_text().count('openat('),
                       launches=[line for line in trace.read_text().splitlines() if 'execve(' in line])
            print(json.dumps(row),flush=True)
        (root/f'{case}-cs-open.log').write_bytes(trace.read_bytes())
