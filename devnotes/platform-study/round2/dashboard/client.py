"""Round 2 dashboard slice: load test of server.py over HTTP. Usage: python client.py PORT"""
import json, statistics, sys, threading, time, urllib.request
port = sys.argv[1]
def get(r):
    t0 = time.perf_counter(); d = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/run?ratio={r}").read()); return (time.perf_counter() - t0) * 1e3, d
lat = []; eng = []
for k in range(60):
    ms, d = get(0.95 + 0.004 * k); lat.append(ms); eng.append(d["engine_ms"])
print(f"{d['engine']}: 60 sequential parameter changes: HTTP round trip median {statistics.median(lat):.1f} ms, p95 {sorted(lat)[56]:.1f}, max {max(lat):.1f}; engine median {statistics.median(eng):.1f} ms; final value at ratio 1.186: {d['final']!r}")
allms = []; lock = threading.Lock()
def worker(w):
    for k in range(15):
        ms, _ = get(1.0 + 0.001 * (w * 15 + k))
        with lock: allms.append(ms)
t0 = time.perf_counter(); th = [threading.Thread(target=worker, args=(w,)) for w in range(8)]
[x.start() for x in th]; [x.join() for x in th]; wall = time.perf_counter() - t0
print(f"  8 concurrent clients x 15 requests: {120 / wall:.1f} requests per second; round trip median {statistics.median(allms):.1f} ms, max {max(allms):.1f} ms (requests are served one at a time by the engine thread)")
