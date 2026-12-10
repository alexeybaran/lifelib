"""Write REWRITES-<model>.md (beside ADJUSTMENTS.md): every site the converter's stable single-precision forms changed
(looptool/stable_forms.py), from the schedule's `rewrites` record. The model's formulas are not changed.

    python3 backends/rewrites_md.py [myga ulsg va dv01 dv01_25bp]
"""
import collections, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KIND = {"stable_rate": "(1 + x) ** c - 1 -> expm1(c * log1p(x))",
        "stable_decrement": "1 - (1 - q) ** c -> -expm1(c * log1p(-q))",
        "growth": "A * (1 + r) -> A + A * r",
        "survival": "A * (1 - q) -> A - A * q",
        "fold": "an expression of literals (References included), with **, computed once in float64"}


def md(model):
    S = json.load(open(os.path.join(HERE, "schedule", f"{model}.json")))
    parts = [("", S)] + [(f"{lv['name']} level: ", lv["schedule"]) for lv in S.get("levels", [])]
    L = [f"# {model}: what the converter rewrote", "",
         "The converter (looptool/stable_forms.py, on by default; `\"stable_forms\": false` in the model's configuration, "
         "or `--no-stable-forms` on the exporters, turns it off) writes these forms instead of the ones in the formulas. "
         "Each is an identity in exact arithmetic: the model's formulas are unchanged, and float64 results move by a "
         "few units in the last place (the checkers pass). They remove the forms that lose digits in float32 (a "
         "number near 1 formed, then the 1 removed; owner's decision after the precision study, "
         "precision-study/PRECISION-STUDY.md section 2.1).", "",
         "In the text below References and bound parameters are already replaced by their values (as the converter "
         "sees the formula), and `1/12` is `0.08333333333333333`.", ""]
    cnt = collections.Counter()
    for pre, s in parts:
        for r in s.get("rewrites", {}).get("sites", []):
            cnt[r["rewrite"]] += 1
    L += ["| rewrite | sites |", "|---|---|"] + [f"| {k}: `{KIND[k]}` | {v} |" for k, v in sorted(cnt.items())] + \
         [f"| **all** | **{sum(cnt.values())}** |", ""]
    for pre, s in parts:
        sites = s.get("rewrites", {}).get("sites", [])
        if not sites:
            continue
        L += [f"## {pre}sites" if pre else "## Sites", "", "| cell | rewrite | original | emitted |", "|---|---|---|---|"]
        for r in sorted(sites, key=lambda r: (r["cell"], r["rewrite"])):
            o = r["original"].replace("|", "\\|")
            e = r["emitted"].replace("|", "\\|")
            L.append(f"| {r['cell']} | {r['rewrite']} | `{o}` | `{e}` |")
        L.append("")
    path = os.path.join(ROOT, f"REWRITES-{model}.md")
    open(path, "w").write("\n".join(L))
    return path, sum(cnt.values())


if __name__ == "__main__":
    for m in sys.argv[1:] or ["myga", "ulsg", "va", "dv01", "dv01_25bp"]:
        print(*md(m))
