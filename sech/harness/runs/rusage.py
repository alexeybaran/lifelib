import os, resource, subprocess, sys, time, json
t = time.perf_counter()
p = subprocess.run(sys.argv[2:], capture_output=True, text=True)
w = time.perf_counter() - t
r = resource.getrusage(resource.RUSAGE_CHILDREN)
s = json.loads(p.stdout.strip().splitlines()[-1])["seconds"] if p.returncode == 0 else None
print(f"{sys.argv[1]:5} exit {p.returncode} report {s} s, process {w:.1f} s, maxrss {r.ru_maxrss/1024:.0f} MiB, minflt {r.ru_minflt:,}, majflt {r.ru_majflt}, user {r.ru_utime:.1f} sys {r.ru_stime:.1f}")
