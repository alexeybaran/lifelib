"""Reconcile the inherited inventory to immutable Git blobs and staged changes."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
BASE=json.loads((HERE/'freeze.json').read_text())['base']
STUDY='devnotes/platform-study/'


def blob(name):
    return subprocess.check_output(['git','show',BASE+':'+STUDY+name])


def count(data,marker):
    return sum(bool(line.strip()) and not line.lstrip().startswith(marker)
               for line in data.decode().splitlines())


def reconcile(dest):
    rows=list(csv.DictReader(io.StringIO(blob('platform-choice/ownership.csv').decode())))
    for row in rows:
        path=row['file']
        data=blob(path)
        if hashlib.sha256(data).hexdigest()!=row['sha256']:
            raise ValueError(path)
        row['bytes']=len(data)
        row['classification']='D' if path in {'verified/contract.json',*[f'native-study/fixtures/{p}.json'
                                for p in ('va','ulsg','myga')]} else 'unknown'
    with (dest/'files.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    patch=blob('platform-choice/release/release.patch')
    files=[s[6:].decode() for s in patch.splitlines() if s.startswith(b'+++ b/')]
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        delta={'cs':0,'jl':0}
        for name in files:
            path=root/name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(blob('native-performance-recovery/'+name))
        subprocess.run(['git','apply','--no-index','-'],cwd=root,input=patch,check=True)
        for name in files:
            marker='//' if name.endswith('.cs') else '#'
            delta[name[:2]]+=count((root/name).read_bytes(),marker)-count(blob('native-performance-recovery/'+name),marker)
        delta['cs']+=count(blob('platform-choice/release/Fast.cs'),'//')
        delta['jl']+=count(blob('platform-choice/release/fast.jl'),'#')
        if delta!={'cs':117,'jl':63}:
            raise ValueError(delta)
        print('Staged historical changes',delta)


def runtimes(dest):
    kit=Path(os.environ['KIT'])
    pin=json.loads((HERE/'freeze.json').read_text())['toolkit']
    sources = {
        'pilot/dotnet/src/Runtime/Runtime.cs':486,
        'pilot/dotnet/src/Runtime/Util.cs':131,
        'gpu-pilot/backends/dotnet/src/R.cs':243,
        'pilot/julia/PilotCore/src/PilotCore.jl':7,
        'pilot/julia/src/Cells.jl':686,
        'pilot/julia/src/Common.jl':40,
        'pilot/julia/src/ModelIO.jl':79,
        'pilot/julia/src/proj_driver.jl':115,
    }
    with (dest/'runtime.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['route','revision','path','sha256','inherited_lines','owner'])
        for path,expected in sources.items():
            toolkit=path.startswith('pilot/')
            data=subprocess.check_output(['git','-C',kit,'show',pin+':'+path]) if toolkit else blob(path)
            cs=path.endswith('.cs')
            measured=count(data,'//' if cs else '#')
            if measured!=expected:
                raise ValueError((path,measured,expected))
            writer.writerow(['C' if cs else 'J',pin if toolkit else BASE,path,
                             hashlib.sha256(data).hexdigest(),measured,'unknown'])


if __name__=='__main__':
    reconcile(Path(sys.argv[1]))
    runtimes(Path(sys.argv[1]))
    from ownership import reviewed_sources
    reviewed_sources(Path(sys.argv[1]))
