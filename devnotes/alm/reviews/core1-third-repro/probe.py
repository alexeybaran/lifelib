import time
from common import *
print([n for n in dir(m.Scenarios) if not n.startswith('_')][:80])
t0=time.time()
R=m.Path[0].Run[0]
print(R.decision(11)['plan'].diagnostics)
print('time', time.time()-t0)
print(sorted(F.specs().keys()))
