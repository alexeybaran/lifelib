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
RAW = os.environ.get('XOPT4_RAW') or os.path.join(ROOT, 'results', 'raw')
os.makedirs(RAW, exist_ok=True)


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def cur_rss_mb():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2**20


def stats(xs):
    return dict(min=min(xs), median=statistics.median(xs), n=len(xs))


def emit(name, rec):
    rec = dict(rec, load=os.getloadavg()[0], peak_rss_mb=rss_mb(),
               python=platform.python_version(), ts=time.strftime('%Y-%m-%dT%H:%M:%S'))
    with open(os.path.join(RAW, name), 'a') as f:
        f.write(json.dumps(rec, default=float) + '\n')
    print(json.dumps(rec, default=float)[:700], flush=True)
