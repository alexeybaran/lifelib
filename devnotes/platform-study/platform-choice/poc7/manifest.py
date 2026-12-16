from collections import Counter
import itertools, json
from pathlib import Path

p6 = Path(__file__).resolve().parents[1]
old = json.loads((p6 / "freeze.json").read_text())
assert len(set(old["cases"])) == len(old["cases"]) == 48
routes, modes = old["routes"], old["modes"]
assert routes == ["P", "C", "J"] and modes == ["recursive", "cpu"]
more = """V-elif V-elif-threshold V-elif-threshold-alt
V-guard-year V-guard-year-alt V-current-fee V-current-fee-alt
S-alt S-fee S-fee-alt S-grace S-restore S-tax""".split()
cases = old["cases"] + more
assert len(set(cases)) == len(cases) == 61
def product(key):
    if key == "ulsg-base" or key.startswith("S-"):
        return "ulsg"
    if key == "U1" or key.startswith(("myga-", "M-")):
        return "myga"
    return "va"

assert Counter(map(product, cases)) == {"myga": 6, "ulsg": 7, "va": 48}
checks = [dict(route=r, product=product(k), case=k, mode=m,
               expected="reject" if k in {"V-invalid", "M-cycle"} else "pass")
          for r, k, m in itertools.product(routes, cases, modes)]
assert Counter(x["expected"] for x in checks) == {"pass": 354, "reject": 12}

books = {
    "myga": ("myga-base", "myga-transfer", 11200, 16, 16),
    "va": ("base-2", "amount2-2", 6647, 20, 22),
    "ulsg": ("ulsg-base", "S-fee", 9000, 15, 15),
}
controls = {"P": ("incumbent", "cpp"), "C": ("dotnet", "dotnet"), "J": ("julia", "julia")}
timing = []
for r, m, p, w in itertools.product(routes, modes, books, (1, 4, 8)):
    base, edit, n, width, changed = books[p]
    choices = [(base, width)] if w == 8 else [(base, width), (edit, changed)]
    for case, fields in choices:
        timing.append(dict(route=r, product=p, case=case, mode=m, workers=w,
                           policies=100000 if w == 8 and m == "cpu" else n,
                           fields=fields, control=controls[r][modes.index(m)], floor=1.0))
assert Counter(x["workers"] for x in timing) == {1: 36, 4: 36, 8: 18}
assert len({(x["route"], x["case"], x["mode"], x["workers"]) for x in timing}) == 90
if __name__ == "__main__":
    print(json.dumps(dict(correctness=checks, performance=timing), indent=2))
