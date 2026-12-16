"""One serial fresh-process edit per SDK, all packages already available."""
import os,sys,json,time,subprocess,tempfile,resource
from pathlib import Path
from controls import digest
def command(cmd,env):
    t=time.perf_counter()
    r=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    lines=r.stdout.read()
    _,status,use=os.wait4(r.pid,0)
    r.returncode=os.waitstatus_to_exitcode(status)
    return dict(cmd=cmd,wall=time.perf_counter()-t,rss_kib=use.ru_maxrss,
                output=lines,exit=r.returncode)
def measure(route):
    with tempfile.TemporaryDirectory() as home:
        out=Path(home)/'poc4-out'
        env=dict(os.environ,POC4_HOME=home,POC4_OUT=str(out),POC_OUT=str(out))
        t=time.perf_counter()
        if route=='py':
            build=command(['python','py/release.py','amount2'],env)
            Path(home,'release.jsonl').write_text(build['output'].splitlines()[-1]+'\n')
            check=['python','eval/check_release.py',home+'/release.jsonl']
        else:
            build=command(['bash','cs/replay.sh','amount2'] if route=='cs' else ['bash','jl/replay.sh','check','amount2-2'],env)
            check=['python','-c',f'import sys;sys.path.insert(0,"eval");from check import collect;sys.exit(collect(["amount2-2"],["{route}"]))']
        verify=command(check,env)
        return dict(route=route,build=build,verify=verify,checked=time.perf_counter()-t,passed=build['exit']==verify['exit']==0)
if __name__=='__main__':
    ok=True
    for route in sys.argv[1:] or ['cs','py','jl']:
        row=measure(route)
        print(json.dumps(row),flush=True)
        ok &= row['passed']
    sys.exit(int(not ok))
