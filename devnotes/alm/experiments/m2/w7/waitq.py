"""Wait until core 3 is idle before a timed process (other workers' jobs outside the timing lock
are not pinned and can land on core 3).  Samples /proc/stat for 1 s at a time; returns when core
3's busy share is under 0.10, or after 900 s.  Prints one line: busy share, seconds waited,
load average.  usage: python3 waitq.py [CORE]"""
import sys
import time

core = 'cpu' + (sys.argv[1] if len(sys.argv) > 1 else '3')


def sample():
    for ln in open('/proc/stat'):
        if ln.split()[0] == core:
            v = [int(x) for x in ln.split()[1:]]
            return sum(v), v[3] + v[4]
    raise SystemExit('no ' + core)


t0 = time.time()
while True:
    a_tot, a_idle = sample()
    time.sleep(1.0)
    b_tot, b_idle = sample()
    busy = 1.0 - (b_idle - a_idle) / max(1, b_tot - a_tot)
    if busy < 0.10 or time.time() - t0 > 900:
        break
print(f'[waitq] {core} busy {busy:.2f} waited {time.time() - t0:.0f} s load {open("/proc/loadavg").read().split()[:3]}')
