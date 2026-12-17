"""Stage the same native revision loader for the common JSONL trace."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(['bash', here/'stage.sh', tmp], check=True)
    stage = Path(tmp)/'native-performance-recovery/jl'
    script = stage/'replay.sh'
    code = script.read_text()
    anchor = 'cd "$stage"'
    assert code.count(anchor) == 1
    shutil.copy(here/'resident.jl', stage)
    script.write_text(code.replace(anchor, 'cp "$here/resident.jl" "$stage"\n'+anchor)
                      .replace('main.jl "$@"', 'resident.jl').replace('-O3 ', '-O0 '))
    with subprocess.Popen(['bash', script, 'verify', 'amount2-2', 'recursive', tmp],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as worker:
        for line in sys.stdin:
            req = json.loads(line)
            op, value = req['op'], req['value']
            if (op not in {'query','portfolio','pause_portfolio','series','trace','lag','rate','assumption'}
                    or (op == 'lag' and (type(value) is not int or not 1 <= value <= 120))
                    or (op in {'assumption','rate'} and (type(value) is not float or not 0 <= value <= 1))):
                print(json.dumps(dict(session=worker.pid,error='bad command or type')),flush=True)
                continue
            print(op, value if op in {'lag','assumption','rate'} else 0,
                  sep='\t',file=worker.stdin,flush=True)
            row = json.loads(worker.stdout.readline())
            if row.get('pending'):
                print(json.dumps(dict(row,session=worker.pid)),flush=True)
                decision = sys.stdin.readline().strip()
                print('continue' if decision=='continue' else 'cancel',file=worker.stdin,flush=True)
                row = json.loads(worker.stdout.readline())
            row['session'] = worker.pid
            print(json.dumps(row),flush=True)
        worker.stdin.close()
