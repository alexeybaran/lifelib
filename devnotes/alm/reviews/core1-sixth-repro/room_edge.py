"""rules.room(): how often the rep-ladder guard (cash_rep < ladder_rep -> room 0) fires while the
total cash above the floor would give a positive room (the discontinuity), on fixture rule decisions."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
hits = []
ncall = [0]
def prof(frame, event, arg):
    co = frame.f_code
    if event == 'return' and co.co_name == 'room' and co.co_filename.endswith('rules.py'):
        ncall[0] += 1
        L = frame.f_locals
        t0 = L.get('t0')
        B = frame.f_back.f_locals.get('B') if frame.f_back else None
        if t0 is not None and arg == 0.0:
            # closure variables
            cv = {n: c.cell_contents for n, c in zip(co.co_freevars, frame.f_code.co_freevars and [cell for cell in ()] or [])}
            hits.append((cur, frame.f_back.f_code.co_name))
runs = [r for r, sp in sorted(F.specs().items()) if sp.strategy.kind == 'rule']
for s in (0, 9003):
    for r in runs:
        R = m.Path[s].Run[r]
        for t in range(R.v0(), R.last() + 1):
            if R.is_decision(t) and R.decision(t)['plan'].method == 'rule':
                cur = (s, r, t)
                inp = R.Decision[t].inputs()
                sys.setprofile(prof)
                try:
                    R.strategy().decide(inp)
                finally:
                    sys.setprofile(None)
from collections import Counter
print('room() calls', ncall[0], 'returned 0 by the rep-ladder guard:', len(hits))
print(Counter(hits).most_common(20))
