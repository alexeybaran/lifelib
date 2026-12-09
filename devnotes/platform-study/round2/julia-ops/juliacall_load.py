"""Round 2: juliacall (Python calling Julia in-process) under load. Model: the translated VA_US_SEC (23 points,
14,398 policy-months per call). Modes:
  single     one Python thread, 300 calls: latency distribution (GC pauses show as the tail)
  threads    4 Python threads calling Julia directly at the same time (no queue), 50 calls each
  queue      4 Python threads sending work to one thread that owns Julia
  process    report start-up time and peak memory of this one process (run 4 of these at once for the process test)
Usage: PYTHON_JULIAPKG_EXE=.../julia python juliacall_load.py MODE GENERATED_VA.jl
"""
import os, queue, resource, statistics, sys, threading, time
T0 = time.perf_counter()
mode, gen = sys.argv[1], sys.argv[2]
from juliacall import Main as jl
t_start = time.perf_counter() - T0
jl.include(gen)
jl.seval("""function run_va(scale::Float64)
    p = Proj(); a = 0.0
    for pt in 0:length(D_point_id.a)-1; reset!(p, pt); for t in 0:C_proj_len(p)-1; a += C_net_cf(p, t); end; end
    return a * scale
end""")
t0 = time.perf_counter(); ref = jl.run_va(1.0); t_first = time.perf_counter() - t0
t_ready = time.perf_counter() - T0
def call(k): 
    t0 = time.perf_counter(); r = jl.run_va(1.0); assert r == ref; return (time.perf_counter() - t0) * 1e3
if mode == "single":
    lat = [call(k) for k in range(300)]
    print(f"single: start {t_start:.2f} s, ready {t_ready:.2f} s; 300 calls: median {statistics.median(lat):.2f} ms, p99 {sorted(lat)[296]:.2f}, max {max(lat):.2f} ms")
elif mode == "threads":
    lat = []; err = []
    def w():
        try:
            for k in range(50): lat.append(call(k))
        except Exception as e: err.append(repr(e)[:200])
    t0 = time.perf_counter(); th = [threading.Thread(target=w) for _ in range(4)]; [x.start() for x in th]; [x.join() for x in th]
    print(f"threads: 4 Python threads calling Julia directly: {len(lat)} calls completed in {time.perf_counter() - t0:.2f} s, errors {err[:2]}; median {statistics.median(lat) if lat else float('nan'):.2f} ms, max {max(lat) if lat else float('nan'):.2f} ms")
elif mode == "queue":
    q = queue.Queue(); lat = []
    def w():
        for k in range(50):
            ev = threading.Event(); t0 = time.perf_counter(); q.put(ev); ev.wait(); lat.append((time.perf_counter() - t0) * 1e3)
    th = [threading.Thread(target=w) for _ in range(4)]; t0 = time.perf_counter(); [x.start() for x in th]
    for _ in range(200):
        ev = q.get(); jl.run_va(1.0); ev.set()
    [x.join() for x in th]
    print(f"queue: 4 Python threads through one Julia-owning thread: 200 calls in {time.perf_counter() - t0:.2f} s; median wait {statistics.median(lat):.2f} ms, max {max(lat):.2f} ms")
else:
    t0 = time.perf_counter(); n = 0
    while time.perf_counter() - t0 < 5.0: call(n); n += 1
    print(f"process {os.getpid()}: ready {t_ready:.2f} s; {n / 5.0:.0f} calls per second; peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB")
