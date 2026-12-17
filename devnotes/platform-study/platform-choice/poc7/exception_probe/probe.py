"""One off-journal VA shipped report from a preverified worker with opt-in exception counting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HOME = Path(os.environ['RUN']).resolve()/'exception23'
SCRATCH = HOME.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def probe(root, case, mode):
    hook = HOME/'bin/Release/net10.0/ExceptionProbe.dll'
    require(hook.is_file(), 'build the standalone hook first with bash build.sh')
    engine = root/'portfolio/cs-engine/cs/driver/bin/Trial.dll'
    data = root/'screen/C'/case/mode/'driver'
    source = root/'portfolio'/case/'C'/mode
    proof = json.loads((source/'validated.json').read_text())
    name = case.removesuffix('-2')
    report = 'benchmark22' if case == 'amount2-2' else 'benchmark'
    variant = Path('artifacts')/mode/(name+'-'+report)
    report_path = Path(mode)/(case+'-'+report)
    require(proof['case'] == case and proof['mode'] == mode and proof['stamp']['exit'] == 0
            and proof['checked']['strict_errors'] == 0, 'bad shipped validation')
    dest = Path(tempfile.mkdtemp(dir=HOME, prefix=case+'-'+mode+'-'))
    print('scratch', dest, flush=True)
    shutil.copytree(source/variant, dest/variant)
    def verify():
        require(digest(engine) == proof['engine'], 'driver changed')
        require(digest(dest/variant/'Policy.dll') == proof['artifact'], 'image drift')
        require(digest(dest/variant/'Source.cs') == proof['source'], 'source drift')
    verify()
    path = dest/'throws.json'
    env = {k:v for k,v in os.environ.items() if not k.startswith(('CS_', 'DOTNET_'))}
    env.update(DOTNET_ROOT=str(SCRATCH/'dotnet'), DOTNET_gcServer='1',
               DOTNET_STARTUP_HOOKS=str(hook), P7_FIRST_CHANCE=str(path),
               CS_MODE=mode, CS_REPORT=report, CS_REUSE='1')
    cmd = [SCRATCH/'dotnet/dotnet',engine,data,dest,name]
    with (dest/'driver.stdout').open('w') as out, (dest/'driver.stderr').open('w') as err:
        with subprocess.Popen(cmd, cwd=dest, env=env, stdout=out, stderr=err) as proc:
            try:
                code = proc.wait(timeout=45)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise
            require(code == 0, 'driver failed, inspect the scratch logs')
    verify()
    summary = json.loads(path.read_text())
    require(summary['pid'] == proc.pid and summary['positiveControl'] == 1
            and summary['instrumentationErrors'] == 0 and summary['total'] == sum(summary['counts'].values()),
            'counter self-check failed')
    worker = json.loads((dest/'driver.stdout').read_text().splitlines()[-1])
    require(worker['image'].lower() == proof['artifact'] and worker['key'] == case, 'loaded image mismatch')
    for key in ('ids', 'values', 'discrete', 'flags'):
        file = report_path/(key+'.bin')
        require(digest(dest/file) == digest(source/file) == worker[key].lower()
                == proof['worker'][key].lower(), 'shipped output mismatch '+key)
    summary.update(case=case, mode=mode, root=root.name, engine=proof['engine'],
                   policy=proof['artifact'], hook=digest(hook), handover=worker['handover'],
                   shipped_identical=True, qualified=False)
    (dest/'diagnostic.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('case',choices=['base-2','amount2-2'])
    parser.add_argument('mode',choices=['cpu','recursive'],default='cpu',nargs='?')
    args = parser.parse_args()
    probe(args.root.resolve(),args.case,args.mode)
