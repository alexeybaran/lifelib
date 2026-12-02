import json
import os
import platform
import resource
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'portfolio')]
RAW = os.environ.get('XOPT_RAW') or os.path.join(ROOT, 'results', 'raw')
os.makedirs(RAW, exist_ok=True)


def load():
    return os.getloadavg()[0]


def stats(xs):
    return dict(min=min(xs), median=statistics.median(xs), n=len(xs))


def emit(name, rec):
    rec = dict(rec, load=load(), peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               python=platform.python_version(), ts=time.strftime('%Y-%m-%dT%H:%M:%S'))
    with open(os.path.join(RAW, name), 'a') as f:
        f.write(json.dumps(rec, default=float) + '\n')
    print(json.dumps(rec, default=float)[:600], flush=True)
