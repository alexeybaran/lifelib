"""Shared helpers: load average, environment record, min/median summaries."""
import os, platform, statistics, sys, time


def load():
    return os.getloadavg()


def env():
    return {'python': sys.version.split()[0], 'gil': getattr(sys, '_is_gil_enabled', lambda: True)(),
            'executable': sys.executable, 'machine': platform.machine(),
            'affinity': sorted(os.sched_getaffinity(0)), 'loadavg_start': load()}


def summary(times, scale=1.0):
    """min / median / max of times (seconds) * scale, plus the load average at the end."""
    xs = [t * scale for t in times]
    return {'min': min(xs), 'median': statistics.median(xs), 'max': max(xs), 'n': len(xs),
            'load': load()}


def timeit(fn, repeats, warmup=1):
    w = []
    for _ in range(warmup):
        t = time.perf_counter(); fn(); w.append(time.perf_counter() - t)
    ts = []
    for _ in range(repeats):
        t = time.perf_counter(); fn(); ts.append(time.perf_counter() - t)
    return w, ts
