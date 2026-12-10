"""Float64 instructions in a kernel's PTX, inside and outside its month loop (check-time tool).
    python3 tools/ptx_f64.py FILE.ptx
The month loop is the outermost loop (backward branch) holding a warp shuffle (the reduction), else the largest loop.
Device functions (.func) are counted where they are called: inside if any call site is inside the loop (with the
functions they call)."""
import re, sys

F64 = re.compile(r"\.f64\b")
lines = open(sys.argv[1]).read().splitlines()
# split into entries and funcs
blocks, cur = [], None
for i, l in enumerate(lines):
    m = re.match(r"\s*(?:\.visible\s+|\.weak\s+)?(\.entry|\.func)\s+(?:\([^)]*\)\s*)?([\w$]+)", l)
    if m:
        cur = {"kind": m.group(1), "name": m.group(2), "lines": []}
        blocks.append(cur)
    if cur is not None:
        cur["lines"].append(l)
code = lambda l: l.strip() and not l.strip().startswith("//")
funcs = {b["name"]: b for b in blocks if b["kind"] == ".func"}
def f64_count(ls):
    return sum(1 for l in ls if code(l) and F64.search(l) and not l.strip().startswith(("."+"param", ".reg", ".local")))
def calls(ls):
    return [m.group(1) for l in ls for m in [re.search(r"call(?:\.uni)?\s+(?:\([^)]*\),\s*)?([\w$]+)", l)] if m]
def closure(names):
    seen, todo = set(), list(names)
    while todo:
        n = todo.pop()
        if n in seen or n not in funcs:
            continue
        seen.add(n)
        todo += calls(funcs[n]["lines"])
    return seen
for e in [b for b in blocks if b["kind"] == ".entry"]:
    L = e["lines"]
    labels = {m.group(1): i for i, l in enumerate(L) for m in [re.match(r"\s*(\$L__\w+):", l)] if m}
    loops = []
    for i, l in enumerate(L):
        m = re.search(r"\bbra(?:\.uni)?\s+(\$L__\w+)", l)
        if m and m.group(1) in labels and labels[m.group(1)] < i:
            loops.append((labels[m.group(1)], i))
    shfl = [i for i, l in enumerate(L) if "shfl" in l]
    cand = [lp for lp in loops if any(lp[0] <= s <= lp[1] for s in shfl)]
    lp = max(cand or loops or [(0, -1)], key=lambda x: x[1] - x[0])
    inside = L[lp[0]:lp[1] + 1]
    outside = L[:lp[0]] + L[lp[1] + 1:]
    fin, fout = closure(calls(inside)), closure(calls(outside)) - closure(calls(inside))
    n_in = f64_count(inside) + sum(f64_count(funcs[f]["lines"]) for f in fin)
    n_out = f64_count(outside) + sum(f64_count(funcs[f]["lines"]) for f in fout)
    print(f"{e['name'][:60]}: f64 total {n_in + n_out}, in month loop {n_in}, outside {n_out}"
          f" (loop lines {lp[0]}-{lp[1]}; device functions in loop {len(fin)})")
