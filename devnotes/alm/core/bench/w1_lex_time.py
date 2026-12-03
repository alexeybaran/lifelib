"""Time of the lexicographic tie-break inside a W1 run (sixth check): the run's decisions timed
with the pass (and the pass alone, by how it ran) and without it (NOLEX=1 replaces it by the
identity).  usage: [NOLEX=1] python bench/w1_lex_time.py MODEL_DIR RUN [PACKAGE]"""
import sys, time, os
from pathlib import Path
core = str(Path(__file__).resolve().parent.parent)
sys.path[:0] = [core]
import almcore_path; almcore_path.setup()
import almcore.mandate.solve as SV
if os.environ.get('NOLEX'):
    SV.lex_pass = lambda m, lp, res, options=None, tol=None, diag=None: res
import collections
LT=collections.Counter(); LN=collections.Counter()
_orig=SV.lex_pass
def _timed(m, lp, res, options=None, tol=None, diag=None):
    a=time.perf_counter(); dd={} if diag is None else diag
    r=_orig(m, lp, res, options, tol, dd)
    k=dd.get('lex',{}).get('how','general'); LT[k]+=time.perf_counter()-a; LN[k]+=1
    return r
if not os.environ.get('NOLEX'):
    SV.lex_pass=_timed
from model import export
m=export.load(sys.argv[1], sys.argv[3] if len(sys.argv)>3 else 'core_model')
R=m.Path[0].Run[int(sys.argv[2])]
t0=time.perf_counter(); tdec=0.0
for u in range(R.v0()+1, R.last()+1):
    if R.is_decision(u):
        a=time.perf_counter(); R.decision(u); tdec+=time.perf_counter()-a
    R.trades(u)
print(dict(LN), {k:round(v,3) for k,v in LT.items()})
print('run', sys.argv[2], 'lex', not os.environ.get('NOLEX'), 'total %.2f decisions %.2f'%(time.perf_counter()-t0, tdec))
