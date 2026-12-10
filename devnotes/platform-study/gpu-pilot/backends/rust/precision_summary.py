import json, re, glob, os, sys
R = sys.argv[1]
pat = re.compile(r"^(.*?):\s+(PASS|FAIL)\s+(?:worst(?: \(of policy max\)| rel)?\s+([0-9.e+-]+)|differing cell values (\d+))(?:, at ([^,]*?))?,?\s*(?:limit ([0-9.e+-]+))?", re.M)
def parse(txt):
    out = []
    for line in txt.replace(" | ", "\n").split("\n"):
        line = line.strip()
        m = re.match(r"^(.*?):\s+(PASS|FAIL)\s+(.*)$", line)
        if not m or line.startswith("precision"): continue
        name, res, rest = m.groups()
        w = re.search(r"worst[^0-9]*([0-9.]+e[+-]\d+|[0-9.]+)", rest) or re.match(r"\s*([0-9.]+e[+-]\d+|[0-9.]+),", rest)
        l = re.search(r"limit ([0-9.e+-]+)", rest)
        at = re.search(r"at ([^,]+?)(?:,| limit|$)", rest)
        dc = re.search(r"differing cell values (\d+)", rest)
        if w and l:
            wv, lv = float(w.group(1)), float(l.group(1))
            out.append((name, res, f"{wv:.2e}", f"{wv/lv:.2f}", at.group(1).strip() if at else ""))
        elif dc:
            out.append((name, res, f"{dc.group(1)} differ", "-", ""))
    return out
rows = []
for m in ["myga", "ulsg", "va", "dv01", "dv01_25bp"]:
    for p in ["f32"]:
        if m.startswith("dv01"):
            for b in ["shipped", "twins1050"]:
                f = f"{R}/precision-loop-{m}-{b}-{p}.txt"
                if os.path.isfile(f): rows.append((m, "loop", p, b, parse(open(f).read()), open(f).read().strip().split("\n")[-1]))
        else:
            f = f"{R}/precision-loop-{m}-{p}.txt"
            if os.path.isfile(f): rows.append((m, "loop", p, "both", parse(open(f).read()), open(f).read().strip().split("\n")[-1]))
        g = f"{R}/gpu-check-cpu-{m}-{p}.json"
        if os.path.isfile(g):
            for c in json.load(open(g))["checks"]:
                if c["what"].startswith("precision-test"):
                    b = c["what"][len("precision-test-"):] or "both"
                    rows.append((m, "GPU-on-CPU", p, b, parse(c["detail"]), c["detail"].split("|")[-1].strip()))
for m, form, p, b, tests, res in rows:
    worst = max((float(t[3]) for t in tests if t[3] != "-"), default=0)
    print(f"## {m} {form} {p} [{b}] -> {res}  (worst ratio {worst:.2f})")
    for t in tests:
        print(f"   {t[0]}: {t[1]} {t[2]} ratio {t[3]} {t[4]}")
