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
            print(req['op'],req['value'],sep='\t',file=worker.stdin,flush=True)
            print(json.dumps(json.loads(worker.stdout.readline())),flush=True)
        worker.stdin.close()
