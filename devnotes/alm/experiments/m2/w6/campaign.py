"""W6 timing campaign: 5 fresh processes per configuration (wrun.py), pinned to one core
(taskset -c 3).  Run the whole campaign under /home/user/alm_build/quiet-run (one lock holder).
Before each configuration: wait until the 1-minute load average is below LOW (at most WAIT s),
then sample the machine's busy CPU over 5 s (all cores, from /proc/stat) and the processes using
CPU then (from /proc/*/stat); recorded with the configuration.  Around each process: external wall
(perf_counter around fork .. wait4, so interpreter start-up included) and the child's rusage.
usage: quiet-run python campaign.py TAG CONFIG-SET
CONFIG-SET: main | parts | one config "FORM/KIND/N[/parts]" ...
-> results/campaign.jsonl (per process) and results/time.jsonl (wrun's own record)
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = '/root/.venv-alm/bin/python'
LOW = float(os.environ.get('W6_LOW', '1.2'))
WAIT = float(os.environ.get('W6_WAIT', '900'))
NAT = '/root/alm_build/m2/w6/native'
NAT_T = '/root/alm_build/m2/w6/native_t'


def cpu_sample(dt=5.0):
    def rd():
        v = [int(x) for x in open('/proc/stat').readline().split()[1:]]
        return sum(v), v[3] + v[4]

    def procs():
        d = {}
        for p in os.listdir('/proc'):
            if p.isdigit():
                try:
                    s = open(f'/proc/{p}/stat').read()
                    name = s[s.index('(') + 1:s.rindex(')')]
                    f = s[s.rindex(')') + 2:].split()
                    d[p] = (name, int(f[11]) + int(f[12]))
                except (OSError, ValueError):
                    pass
        return d
    t0, i0 = rd()
    p0 = procs()
    time.sleep(dt)
    t1, i1 = rd()
    p1 = procs()
    busy = 1.0 - (i1 - i0) / max(1, t1 - t0)
    hz = os.sysconf('SC_CLK_TCK')
    top = sorted(((p1[p][1] - p0[p][1]) / hz / dt, p1[p][0]) for p in p1 if p in p0)[::-1][:5]
    return dict(busy_share_all_cores=round(busy, 4), ncpu=os.cpu_count(),
                top_procs_cpu_s_per_s=[(round(a, 3), b) for a, b in top if a > 0])


def wait_low():
    a = time.time()
    while True:
        l1 = float(open('/proc/loadavg').read().split()[0])
        if l1 < LOW or time.time() - a > WAIT:
            return dict(load1=l1, waited_s=round(time.time() - a, 1), low=l1 < LOW)
        time.sleep(15)


def one(form, kind, n, parts, tag, i):
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', ALM_NATIVE=NAT_T if parts and form != 'CT' else NAT)
    cmd = ['taskset', '-c', '3', PY, str(HERE / 'wrun.py'), form, kind, str(n), '--tag', tag]
    if parts:
        cmd.append('--parts')
    a = time.perf_counter()
    import tempfile
    with tempfile.TemporaryFile() as ef:
        p = subprocess.Popen(cmd, env=env, cwd=HERE, stdout=subprocess.PIPE, stderr=ef)
        out = p.stdout.read()
        _, status, ru = os.wait4(p.pid, 0)
        p.returncode = status
        ef.seek(0)
        err = ef.read()
    wall = time.perf_counter() - a
    rec = dict(tag=tag, form=form, kind=kind, n=n, parts=parts, i=i, wall_s=wall,
               status=status, maxrss_bytes=ru.ru_maxrss * 1024, utime=ru.ru_utime, stime=ru.ru_stime,
               stdout=out.decode()[-2000:], stderr=err.decode()[-1500:] if status else '')
    with open(HERE / 'results' / 'campaign.jsonl', 'a') as f:
        f.write(json.dumps(rec) + '\n')
    print(form, kind, n, 'parts' if parts else '', i, round(wall, 3), 'status', status,
          out.decode().strip()[-300:], flush=True)


def configs(which):
    if which == 'main':
        for n in (100, 5000):
            for form in ('K', 'C', 'KP'):
                for kind in ('cy', 'ex', 'live'):
                    if kind == 'live' and form == 'C' and n == 5000:
                        continue
                    yield form, kind, n, False
    elif which == 'parts':
        for n in (100, 5000):
            yield 'K', 'cy', n, True
            yield 'CT', 'cy', n, True
            yield 'CT', 'cy', n, False
    else:
        for c in which.split(','):
            f, k, n, *p = c.split('/')
            yield f, k, int(n), bool(p)


def main():
    tag, which = sys.argv[1], sys.argv[2]
    reps = int(os.environ.get('W6_REPS', '5'))
    for form, kind, n, parts in configs(which):
        w = wait_low()
        c = cpu_sample()
        rec = dict(tag=tag, config=[form, kind, n, parts], wait=w, cpu=c,
                   loadavg=open('/proc/loadavg').read().split()[:3], time=time.time())
        with open(HERE / 'results' / 'campaign_load.jsonl', 'a') as f:
            f.write(json.dumps(rec) + '\n')
        print('config', form, kind, n, parts, w, c, flush=True)
        for i in range(reps):
            one(form, kind, n, parts, tag, i)
    print('campaign', tag, which, 'done')


if __name__ == '__main__':
    main()
