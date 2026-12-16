"""Rebuild on source edits, check changed output and require explicit cycle refusal."""
from pathlib import Path
import shutil
import subprocess as sp
import sys
import numpy as np
from bench import MODES, check, env_for
from control import HERE
from controls import append, digest


def run(root, gold, case, lang):
    out = root/'edits'/case/lang
    out.mkdir(parents=True)
    env = env_for(root,out)
    if lang == 'cs':
        driver = out/'driver'
        shutil.copytree(root/'build/cs/driver',driver)
        edit = driver/'edit-myga-base.cs'
        source = [sys.executable,'edit.py',case,driver/'myga.cs']
    else:
        edit = out/'edit.jl'
        source = ['julia','--startup-file=no','edit.jl',case]
        env['POC5_JULIA_EDIT'] = str(edit)
    edit.write_bytes(sp.check_output(source, cwd=HERE.parent/lang))
    for mode in MODES:
        folder = out/mode
        if lang == 'cs':
            cmd = ['dotnet',driver/'bin/Trial.dll',driver,out,'myga-base']
            env['CS_MODE'] = mode
            folder /= 'myga-base'
        else:
            cmd = ['bash',root/'native/jl/replay.sh','verify','myga-base',mode,folder]
            env['POC5_JULIA_ARTIFACTS'] = str(folder/'artifacts')
        r = sp.run(cmd, env=env, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
        (out/f'{mode}.log').write_text(r.stdout)
        if case == 'M-cycle':
            marker = 'same-tick dependency cycle' if lang == 'cs' else 'same-tick Cell cycle'
            if not r.returncode or marker not in r.stdout or (folder/'values.bin').exists():
                raise RuntimeError(r.stdout)
            result = dict(refused=marker)
        else:
            r.check_returncode()
            with np.load(gold/f'{case}.npz') as expected:
                result = check(expected,folder)
        append(root/'edits.jsonl',dict(case=case,lang=lang,mode=mode,source=digest(edit),**result))
        print(case,lang,mode,flush=True)


if __name__ == '__main__':
    root, gold = map(lambda x: Path(x).resolve(),sys.argv[1:3])
    for case in ('M-forward','M-reverse','U1','M-cycle'):
        for lang in sys.argv[3:] or ('cs','jl'):
            run(root,gold,case,lang)
