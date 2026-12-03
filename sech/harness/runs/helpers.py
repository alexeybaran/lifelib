"""Table-helper cost by function name, from callgrind dumps (ir_a), tables-only vs released, same compiler."""
import re, subprocess, sys, collections
def load(dump):
    out = subprocess.run(["callgrind_annotate", "--threshold=100", dump], capture_output=True, text=True).stdout
    c = collections.Counter()
    for line in out.splitlines():
        m = re.match(r"\s*([\d,]+) \([ \d.]+%\)\s+(.*?):(\S+) \[(.*)\]", line)
        if not m: continue
        n = int(m.group(1).replace(",", "")); fn = m.group(3); obj = m.group(4)
        if "_mx_helper" in fn or "_mx_helper" in obj or "PreparedTable" in fn:
            name = re.sub(r"^.*?_mx_helper_[0-9a-f]+_", "", fn)
            name = re.sub(r"^\d+", "", name)
            name = re.sub(r"(\.isra\.\d+|\.part\.\d+|\.constprop\.\d+|'\d+)+$", "", name)
            c[name] += n
    return c
for model, hi, rel in [("MYGA_US", __import__("os").environ["SECH_WORK"] + "/tc2/w/MYGA_US_SEC/ir_a.cg.1", __import__("os").environ["SECH_WORK"] + "/tc/rel/MYGA_US_SEC/ir_a.cg.1"),
                       ("RILA_US", __import__("os").environ["SECH_WORK"] + "/tc2/w/RILA_US_SEC/ir_a.cg.1", __import__("os").environ["SECH_WORK"] + "/tc2/rel/RILA_US_SEC/ir_a.cg.1")]:
    h, r = load(hi), load(rel)
    print(f"\n{model}: table-helper instructions in one ir_a dump (210 projections), tables-only vs released, ea86cae")
    print("| helper function | tables-only | released | difference |\n|---|---:|---:|---:|")
    for k in sorted(set(h) | set(r), key=lambda k: -(h[k] - r[k])):
        print(f"| `{k}` | {h[k]:,} | {r[k]:,} | {h[k]-r[k]:+,} |")
    print(f"| **all** | {sum(h.values()):,} | {sum(r.values()):,} | {sum(h.values())-sum(r.values()):+,} |")
