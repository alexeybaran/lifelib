"""usage: runcheck.py RUNTIME(live|export|compiled) T sids OUT.pkl [dir]"""
import sys, time, pickle
import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import almcore_path
from model import run as R, replay
rt, T, sids, outp = sys.argv[1], int(sys.argv[2]), [int(x) for x in sys.argv[3].split(',')], sys.argv[4]
R.instrument()
t0 = time.perf_counter()
if rt == 'live':
    from model import build
    m = build.build_model(horizon=T)
else:
    from model import export
    m = export.load(sys.argv[5], 'xint_model' if rt == 'export' else 'xint_model_cy')
setup = time.perf_counter() - t0
res = {}
for s in sids:
    R.reset()
    ph, out = R.run(m, s, T)
    log = R.trade_log(m, s, T)
    rp = replay.replay(log)
    res[s] = dict(phases=ph, pkg=dict(R.TIMED), counts=dict(R.COUNTS), out=out, summary=R.summary(out), replay=rp)
    print(rt, s, {k: round(v, 3) for k, v in ph.items() if not k.startswith('_')}, R.summary(out), rp, flush=True)
res['setup'] = setup; res['peak_rss_mb'] = R.peak_rss_mb()
pickle.dump(res, open(outp, 'wb'))
print('peak rss', R.peak_rss_mb())
