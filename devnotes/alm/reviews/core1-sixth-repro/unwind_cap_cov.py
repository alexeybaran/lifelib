"""Coverage of rules.unwind_cap (the bisection when an unwind cannot raise margin) and of the
margin re-measure loop: profile calls on rule decisions of the fixture (paths 0, 9003)."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
stats = dict(calls=0, capped=0, examples=[])
stack = {}
def prof(frame, event, arg):
    co = frame.f_code
    if co.co_name == 'unwind_cap' and co.co_filename.endswith('rules.py'):
        if event == 'call':
            stack[id(frame)] = frame.f_locals.get('u')
        elif event == 'return':
            u = stack.pop(id(frame), None)
            stats['calls'] += 1
            if u is not None and arg < u - 1e-12:
                stats['capped'] += 1
                if len(stats['examples']) < 8: stats['examples'].append((cur, round(u, 2), round(arg, 2)))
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
print(stats)
