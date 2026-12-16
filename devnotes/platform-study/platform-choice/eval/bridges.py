"""Negative controls. Do not send bridge outputs to the candidate scorer."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np

STUDY = Path(__file__).resolve().parents[2]
P5 = STUDY/'native-performance-recovery'
FAST = P5/'fast'
sys.path.insert(0,str(STUDY/'end-to-end-trial/eval'))
from reference import errors, require

PIN = 'cac62ffaca21f09b3815764fb4bd4c7c3d3231f7'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def control(root, work, language):
    cs = language=='cs'
    stock = work/('VaTuned.g.cs' if cs else 'va.jl')
    path = 'pilot/dotnet/src/Models/Va/VaTuned.g.cs' if cs else 'pilot/julia/model/va.jl'
    stock.write_bytes(subprocess.check_output(['git','-C',os.environ['KIT'],'show',PIN+':'+path]))
    driver = FAST/'recursive'
    if cs:
        base=P5/'cs/models/va.cs'
        subprocess.run(['dotnet','build',driver/'cs/Overlay.csproj','-c','Release',
                        '--artifacts-path',work/'build','--disable-build-servers'],check=True,stdout=sys.stderr)
        command=['dotnet',work/'build/bin/Overlay/release/Overlay.dll']
    else:
        base=STUDY/'native-study/julia/models/va.jl'
        command=['julia','--startup-file=no',driver/'overlay.jl']
    for case in ('amount2-2','V-upstream','V-start'):
        source = work/case
        if cs:
            original = root/'screen/C'/case/'recursive/artifacts/Source.cs'
            shutil.copyfile(original,source)
        else:
            text = (FAST/'jl/models/amount2.jl').read_text()
            if case=='V-start':
                text=text.replace('t >= 2','t >= 3')
            if case=='V-upstream':
                text+='\nfunction premiums(t::Int)::Float64\n    return is_active(t) ? premium_pp(t) * pols_if(t) * 1.01 : 0.0\nend\n'
            source.write_text(text)
        generated=work/(case+'.generated')
        proc=subprocess.run([*command,stock,base,source,generated],capture_output=True,text=True,cwd=work)
        row=dict(language=language,case=case,stock=digest(stock),source=digest(source),exit=proc.returncode)
        if case=='V-start':
            require(proc.returncode and not generated.exists() and 'guard' in proc.stderr,proc.stderr)
            row.update(status='refused',reason=proc.stderr[:500])
        else:
            require(proc.returncode==0,proc.stderr)
            row.update(generated=digest(generated),status='generated')
            if case=='V-upstream':
                require(digest(work/'amount2-2.generated')==digest(generated),'changed historical overlay')
                with np.load(root/'gold/amount2-2.npz') as before,np.load(root/'gold/V-upstream.npz') as after:
                    delta=errors(after['values'],before['values'])
                    require(delta.sum()==48,'upstream delta')
                    row.update(status='ignored upstream',required_changes=int(delta.sum()))
        print(json.dumps(row),flush=True)


if __name__=='__main__':
    for lang in ('cs','jl'):
        with tempfile.TemporaryDirectory() as work:
            control(Path(sys.argv[1]).resolve(), Path(work), lang)
