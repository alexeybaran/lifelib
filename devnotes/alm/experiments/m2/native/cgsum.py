"""Sum a callgrind profile by shared object (self Ir) and count calls that cross from a
non-Python object into the Python binary (C-API entries), by callee. usage: cgsum.py FILE [n]"""
import sys, re, collections as C
names = {}  # compressed name table
def nm(kind, s):
    m = re.match(r'\((\d+)\)(?: (.*))?', s)
    if not m: return s
    i, n = m.groups()
    if n is not None: names[(kind, i)] = n
    return names.get((kind, i), i)
ob = fn = cob = cfn = None
self_ob = C.Counter(); cross = C.Counter(); pending_call = None
fn_ob = {}
for line in open(sys.argv[1]):
    line = line.rstrip('\n')
    if line.startswith('ob='): ob = nm('ob', line[3:]); continue
    if line.startswith('fl=') or line.startswith('fi=') or line.startswith('fe='): continue
    if line.startswith('fn='): fn = nm('fn', line[3:]); fn_ob[fn] = ob; cob = None; continue
    if line.startswith('cob='): cob = nm('ob', line[4:]); continue
    if line.startswith('cfi=') or line.startswith('cfl='): continue
    if line.startswith('cfn='): cfn = nm('fn', line[4:]); continue
    if line.startswith('calls='):
        pending_call = int(line[6:].split()[0]); continue
    if line and (line[0].isdigit() or line[0] in '+-*'):
        parts = line.split()
        if pending_call is not None:
            callee_ob = cob or ob
            if 'python3' in (callee_ob or '') and 'python3' not in (ob or ''):
                cross[cfn] += pending_call
            pending_call = None; cob = None
        elif len(parts) > 1:
            self_ob[ob] += int(parts[1])
tot = sum(self_ob.values())
print('total Ir', tot)
for o, v in self_ob.most_common(8):
    print(f'  {v/tot*100:5.1f}%  {v:>12,}  {o.split("/")[-1] if o else o}')
k = int(sys.argv[2]) if len(sys.argv) > 2 else 15
print('C-API calls from extension code into python:', sum(cross.values()))
for f, v in cross.most_common(k):
    print(f'  {v:>9,}  {f}')
