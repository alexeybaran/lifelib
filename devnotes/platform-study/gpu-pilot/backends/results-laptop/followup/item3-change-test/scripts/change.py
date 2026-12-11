"""Item 3: the formula changes, applied to the scratch copy's formulas.json (the Python formulas, the single source).

  change.py A|B|C|LOOK      A: MYGA, B: VA, C: MYGA (on top of A), LOOK: MYGA (a look-ahead the converter cannot
                            schedule, on top of the original)
Prints the unified diff of the Cell sources and writes it to ~/ctest/results/diff-<X>.txt; times the edit."""
import difflib, json, os, shutil, sys, time
t0 = time.perf_counter()
X = sys.argv[1]
R2 = os.path.expanduser("~/ctest/lifelib/devnotes/platform-study/round2")
model = {"A": "myga", "B": "va", "C": "myga", "LOOK": "myga", "LOOK2": "myga", "LOOK3": "myga"}[X]
path = f"{R2}/{model}-inputs/formulas.json"
orig = f"{R2}/{model}-inputs/formulas.orig.json"
if not os.path.exists(orig): shutil.copy(path, orig)       # the unchanged formulas, kept beside them in the scratch
base = orig if X in ("A", "B", "LOOK", "LOOK2", "LOOK3") else path           # C goes on top of A
d = json.load(open(base))
P = d["Projection"]
before = {k: P.get(k, "") for k in P}

def rep(cell, a, b):
    assert P[cell].count(a) == 1, (cell, a)
    P[cell] = P[cell].replace(a, b)

if X == "A":
    P["expense_year_load"] = '''def expense_year_load(t):
    """Per-contract monthly expense load that grows with the policy year (change test A).

    0.25 a month per contract in the first contract year and 0.25 more in each later
    year, level from the tenth contract year. Zero outside cover.
    """
    if not is_active(t):
        return 0.0
    return 0.25 * min(policy_year(t), 10)
'''
    rep("expenses", "    return acquisition + maintenance * pols_if(t)\n",
        "    return acquisition + (maintenance + expense_year_load(t)) * pols_if(t)\n")
elif X == "B":
    P["expense_year_load"] = '''def expense_year_load(t):
    """Per-contract monthly expense load that grows with the policy year (change test B).

    0.25 a month per contract in the first contract year and 0.25 more in each later
    year, level from the tenth contract year. Zero outside cover.
    """
    if not is_active(t):
        return 0.0
    return 0.25 * min(policy_year(t), 10)
'''
    rep("expenses", "    return (acq + per_contract + per_av) * pols_if(t)\n",
        "    return (acq + per_contract + per_av + expense_year_load(t)) * pols_if(t)\n")
elif X == "C":
    rep("expense_year_load", "    return 0.25 * min(policy_year(t), 10)\n",
        "    return 0.25 * min(policy_year(t), 10) * 30.0 / (duration_mth_init() - 30)\n")
elif X == "LOOK2":
    rep("pols_lapse", "    return pols_if_at(t, BEF_LAPSE) * lapse_rate_mth(t)\n",
        "    return min(pols_if_at(t, BEF_LAPSE), pols_if(t + 1)) * lapse_rate_mth(t)\n")
elif X == "LOOK3":
    rep("av_pp", "    return (opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t))\n",
        "    return (opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t)) + 0.0 * av_pp(t + 1)\n")
elif X == "LOOK":
    rep("expenses", "    return acquisition + maintenance * pols_if(t)\n",
        "    return acquisition + maintenance * pols_if(t + 1)\n")
json.dump(d, open(path, "w"), indent=1)
edit_s = time.perf_counter() - t0
ref = json.load(open(orig))["Projection"]
diff = []
for k in sorted(set(ref) | set(P)):
    a, b = ref.get(k, ""), P.get(k, "")
    if a != b:
        diff += list(difflib.unified_diff(a.splitlines(), b.splitlines(), f"formulas.json Projection/{k} (original)",
                                          f"formulas.json Projection/{k} (change {X})", lineterm=""))
txt = "\n".join(diff) + "\n"
os.makedirs(os.path.expanduser("~/ctest/results"), exist_ok=True)
open(os.path.expanduser(f"~/ctest/results/diff-{X}.txt"), "w").write(txt)
print(txt)
print(f"change {X} on {model}: edit {edit_s:.3f} s (scripted)")
