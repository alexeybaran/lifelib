"""Calls to, and inclusive Ir of, functions matching a pattern in a callgrind profile, and the total
Ir. usage: cg_calls.py FILE REGEX ...  (each call edge counted once: calls= lines whose cfn matches;
inclusive Ir summed over the edges from functions that do not themselves match)."""
import re
import sys

names = {}


def nm(kind, s):
    m = re.match(r'\((\d+)\)(?: (.*))?', s)
    if not m:
        return s
    i, n = m.groups()
    if n is not None:
        names[(kind, i)] = n
    return names.get((kind, i), i)


pats = [re.compile(p) for p in sys.argv[2:]]
calls = {p.pattern: 0 for p in pats}
incl = {p.pattern: 0 for p in pats}
fn = cfn = None
pending = None
total = 0
for line in open(sys.argv[1]):
    line = line.rstrip('\n')
    if line.startswith('summary:'):
        total = int(line.split()[1])
    if line.startswith('fn='):
        fn = nm('fn', line[3:])
        continue
    if line.startswith('cfn='):
        cfn = nm('fn', line[4:])
        continue
    if line.startswith('calls='):
        pending = int(line[6:].split()[0])
        continue
    if pending is not None and line and (line[0].isdigit() or line[0] in '+-*'):
        ir = int(line.split()[1]) if len(line.split()) > 1 else 0
        for p in pats:
            if p.search(cfn or '') and not p.search(fn or ''):
                calls[p.pattern] += pending
                incl[p.pattern] += ir
        pending = None
print('total Ir', f'{total:,}')
for p in pats:
    share = incl[p.pattern] / total * 100 if total else 0
    print(f'{p.pattern}: calls {calls[p.pattern]:,}, inclusive Ir {incl[p.pattern]:,} ({share:.1f} %)')
