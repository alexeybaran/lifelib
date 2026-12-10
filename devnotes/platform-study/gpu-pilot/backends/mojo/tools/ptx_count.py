"""Instruction counts per kernel entry of a PTX file (check-time tool): total, float64 / float32 arithmetic, fma.
    python3 tools/ptx_count.py FILE.ptx"""
import re, sys
cur, out = None, {}
for l in open(sys.argv[1]):
    m = re.match(r"\s*\.visible\s+\.entry\s+([\w$]+)", l)
    if m:
        cur = m.group(1); out[cur] = [0, 0, 0, 0]; continue
    if l.startswith((".visible .func", ".func")):
        cur = None
    t = l.strip()
    if cur is None or not t or t.startswith(("//", ".", "{", "}", "$")) or not t.endswith(";"):
        continue
    c = out[cur]; c[0] += 1
    op = t.split()[0]
    if op.endswith(".f64") and not op.startswith(("ld", "st", "mov", "cvt", "setp", "selp")): c[1] += 1
    if op.endswith(".f32") and not op.startswith(("ld", "st", "mov", "cvt", "setp", "selp")): c[2] += 1
    if op.startswith("fma"): c[3] += 1
for k, (n, d, f, fm) in out.items():
    print(f"{re.sub(r'_Pointe?r?.*', '', k)}: instructions {n}, f64 arithmetic {d}, f32 arithmetic {f}, fma {fm}")
