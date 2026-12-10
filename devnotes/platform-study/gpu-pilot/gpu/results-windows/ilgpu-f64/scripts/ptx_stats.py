"""PTX statistics: per function (.func / .entry) the instruction count, f64/f32 arithmetic, 64-bit integer ops,
local-memory loads/stores, calls, branches; plus the instruction mix of the whole file.
    python ptx_stats.py FILE.ptx [FILE.ptx ...]"""
import re, sys, collections, json

def stats(path):
    txt = open(path, encoding="utf-8", errors="replace").read()
    funcs, cur, body = [], None, []
    depth = 0
    for ln in txt.splitlines():
        s = ln.strip()
        m = re.match(r"^(?:\.visible\s+|\.weak\s+)?(\.func|\.entry)\s*(?:\([^)]*\)\s*)?([\w$.]+)", s)
        if m and depth == 0:
            cur = m.group(2); body = []
        if cur is not None:
            body.append(s)
        depth += s.count("{") - s.count("}")
        if cur is not None and depth == 0 and s.endswith("}"):
            funcs.append((cur, body)); cur = None
    out = []
    for name, b in funcs:
        ins = [x for x in b if x and not x.startswith(("//", ".", "{", "}", "$")) and not x.endswith(":")]
        ops = collections.Counter(re.split(r"[\s;]", x.lstrip("@!%p0123456789 "))[0] for x in ins)
        def c(pred): return sum(v for k, v in ops.items() if pred(k))
        out.append({"func": name, "instructions": len(ins),
                    "f64_arith": c(lambda k: k.endswith(".f64") and not k.startswith(("ld", "st", "mov", "cvt", "setp", "selp"))),
                    "f32_arith": c(lambda k: k.endswith(".f32") and not k.startswith(("ld", "st", "mov", "cvt", "setp", "selp"))),
                    "f64_div": c(lambda k: k.startswith("div") and k.endswith(".f64")),
                    "f64_fma": c(lambda k: k.startswith("fma") and k.endswith(".f64")),
                    "i64_arith": c(lambda k: re.match(r"(add|sub|mul|mad|div|rem|shl|shr|and|or|xor)\b.*\.(s|u|b)64$", k) is not None),
                    "ld_local": c(lambda k: k.startswith("ld.local")), "st_local": c(lambda k: k.startswith("st.local")),
                    "ld_generic": c(lambda k: re.match(r"ld\.(u|s|b|f)", k) is not None),
                    "st_generic": c(lambda k: re.match(r"st\.(u|s|b|f)", k) is not None),
                    "call": c(lambda k: k.startswith("call")), "bra": c(lambda k: k.startswith("bra")),
                    "cvt": c(lambda k: k.startswith("cvt"))})
    return out

if __name__ == "__main__":
    res = {}
    for p in sys.argv[1:]:
        st = stats(p)
        res[p] = st
        tot = collections.Counter()
        for f in st:
            for k, v in f.items():
                if k != "func": tot[k] += v
        print(f"== {p}: {len(st)} functions; totals {dict(tot)}")
        for f in sorted(st, key=lambda f: -f["instructions"])[:12]:
            print("   ", json.dumps(f))
