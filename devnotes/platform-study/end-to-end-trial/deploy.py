"""Measure standalone packaging of the verified edited CPU application on this host."""
from pathlib import Path
import tempfile,tarfile,subprocess,os,time,json,re
from workflow import command,digest
binary=Path(os.environ['POC4_HOME'])/'release/amount2/f64/bin/pilot'
record,=[x for x in map(json.loads,open(os.environ['RELEASE'])) if x['case']=='amount2']
if digest(binary)!=record['binary']:raise ValueError('stale worker')
book=Path('../round2/va-inputs').resolve()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    out=root/'out'
    out.mkdir()
    archive=root/'app.tgz'
    with tarfile.open(archive,'w:gz') as f:
        f.add(binary,arcname='app')
        f.add(book/'data',arcname='inputs/data')
        f.add(book/'data.json',arcname='inputs/data.json')
    start=time.perf_counter()
    with tarfile.open(archive) as f:f.extractall(root,filter='data')
    extract=time.perf_counter()-start
    libs=re.findall(r'(/[^ ]+) \(0x',subprocess.check_output(['ldd',binary],text=True))
    args=['bwrap','--unshare-all','--die-with-parent','--clearenv','--proc','/proc','--dev','/dev',
          '--ro-bind',str(root/'app'),'/app','--ro-bind',str(root/'inputs'),'/inputs','--bind',str(out),'/out',
          '--setenv','PILOT_DATA','/inputs','--setenv','PILOT_REPS','1']
    for lib in libs:args+=['--ro-bind',lib,lib]
    r=command(args+['/app','loop-run','shipped','1','/out'],os.environ.copy())
    files={f.name:digest(f) for f in out.iterdir()}
    ok=not r['exit'] and files==record['outputs'] and not json.loads(r['output'])['errors']['flags']
    print(json.dumps(dict(compressed=archive.stat().st_size,worker=binary.stat().st_size,
              installed=sum(f.stat().st_size for f in root.rglob('*') if f.is_file() and f!=archive and f.parent!=out),
              libs={lib:digest(lib) for lib in libs},extraction=extract,run=r,outputs=files,passed=ok)))
    raise SystemExit(int(not ok))
