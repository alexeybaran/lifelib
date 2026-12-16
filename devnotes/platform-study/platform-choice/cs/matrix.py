"""One Roslyn driver for the remaining ordinary P5 revisions."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve()
driver = root/'native/cs/driver'
cases = 'amount1 base current fee guard h1 h2 lag1 lag2 month1 month2 new1 new2 preissue withdrawal'.split()
with tempfile.TemporaryDirectory(dir=root) as tmp:
    env = dict(os.environ, CS_MODE='both', CS_REPORT='full')
    result = subprocess.run(['dotnet',driver/'bin/Trial.dll',driver,tmp,*cases], env=env,
                            capture_output=True,text=True)
    for name in cases:
        for mode in ('recursive','cpu'):
            for width in ([2,3] if name=='h2' else [2]):
                key = f'{name}-{width}'
                dest = root/'screen/C'/key/mode
                dest.mkdir(parents=True)
                for entry in ('stdout','stderr'):
                    (dest/(entry+'.log')).write_text(getattr(result,entry))
                report = Path(tmp)/mode/key
                (dest/'status').write_text('0' if report.exists() else '1')
                if report.exists():
                    import shutil
                    report.rename(dest/'report')
                    shutil.copytree(Path(tmp)/'artifacts'/mode/name,dest/'artifacts')
    result.check_returncode()
