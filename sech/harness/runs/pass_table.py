"""Table of one fast-reads pass against ea86cae: per model the tables-only and released instructions per projection on
the new compiler, ratio (b), and each text's change from ea86cae. The ea86cae baseline is the latest acceptance of the
committed text: tc3 (texts changed today), else tc2, else tc (translate-only models, byte-identical sources)."""
import json, sys
from pathlib import Path
H = Path(__import__("os").environ["SECH_WORK"]); O = Path(sys.argv[1])
pp = lambda f: (lambda d: (d["a"]["per_projection"] + d["b"]["per_projection"]) / 2)(json.loads(Path(f).read_text()))
def base(M, kind):
    for d in ("tc3", "tc2", "tc"):
        p = H / d / ("w" if kind == "hi" else "rel") / M / "ir.json"
        if p.exists(): return pp(p), d
    return None, None
print(f"compiler: {(O / 'compiler.txt').read_text().strip()}\n")
print("| model | strict | compiled = live | warnings | sites | tables-only | released | (b) | (b) on ea86cae | tables-only vs ea86cae | released vs ea86cae |")
print("|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|")
for w in sorted((O / "w").iterdir()):
    M = w.name
    if M.endswith(".strict"): continue
    try:
        c = json.loads((w / "check.json").read_text()); t = pp(w / "ir.json")
        bt, _ = base(M, "hi"); br, _ = base(M, "rel")
        rp = O / "rel" / M / "ir.json"; r = pp(rp) if rp.exists() else None
        s = (O / f"{M}.sites.log").read_text().strip().splitlines()[-1]
        print(f"| {M[:-4]} | {c['strict_exit']} | {c['compiled_equals_live']} | {c['translate_warnings']} | {'OK' if s.startswith('OK') else s} | {t:,.0f} | {f"{r:,.0f}" if r else "(ea86cae)"} | {t/(r or br):.4f} | {bt/br:.4f} | {t/bt-1:+.2%} | {f"{r/br-1:+.2%}" if r else "–"} |")
    except Exception as e:
        print(f"| {M[:-4]} | ERR {e} |")
