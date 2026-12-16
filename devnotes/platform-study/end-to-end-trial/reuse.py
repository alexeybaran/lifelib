"""Fresh release, full external validation and repeated runs of exactly that binary."""
import tempfile,time,subprocess,sys,os,json,statistics
from pathlib import Path
import numpy as np
from benchmark import aggregate,digest
from workflow import command
with tempfile.TemporaryDirectory() as work:
    env=dict(os.environ,POC4_HOME=work,PILOT_REPS='10',PILOT_DATA=str(Path('../round2/va-inputs').resolve()))
    t=time.perf_counter()
    build=command(['python','py/release.py','amount2'],env)
    line=build['output'].splitlines()[-1]
    row=json.loads(line)
    receipt=Path(work)/'receipt'
    receipt.write_text(line+'\n')
    check=command(['python','eval/check_release.py',str(receipt)],env)
    checked=time.perf_counter()-t
    if build['exit'] or check['exit']:raise ValueError(build,check)
    print(json.dumps(dict(build=build,check=check,checked=checked)),flush=True)
    binary=Path(work)/'release/amount2/f64/bin/pilot'
    expected,_=aggregate('amount2-2',6647)
    for w in [1,4]:
        out=Path(work)/str(w)
        out.mkdir()
        if digest(binary)!=row['binary']:raise ValueError('artifact')
        measured=command([str(binary),'loop-run','timing',str(w),str(out)],env)
        worker=json.loads(measured['output'])
        arr=np.fromfile(out/'va_totals.bin','<f8').reshape(expected.shape)
        if measured['exit'] or not worker['ok'] or worker['errors']['flags'] or len(worker['runs_s'])!=10 or not np.isfinite(arr).all() or (abs(expected-arr)>1e-6+1e-10*abs(expected)).any():raise ValueError(measured)
        times=worker['runs_s']
        print(json.dumps(dict(workers=w,binary=row['binary'],measured=measured,output=digest(out/'va_totals.bin'),
                              checked_plus_one=checked+times[0],checked_plus_ten=checked+sum(times),
                              estimate_100=checked+100*statistics.median(times))),flush=True)
