"""Review experiment: how many formulas of each *_SEC Projection space could the study's model
layer (relproj.py: one function of t per variable, reads at t and t-1 only, Python `if` only
on `t == 0`, arithmetic, min/max, no lookups) take as written, i.e. "line for line"?
A formula passes when it has the signature (t), every call is to another formula with the
argument t or t-1 (or to min/max/abs/float), and it has no branch other than `t == 0`, no
comparison of values, no and/or, no subscript, no loop and no raise.
Usage: python fits_tracer.py
"""
import ast, glob, os
LIB = __file__.rsplit("/devnotes/", 1)[0] + "/lifelib/libraries"
UP = "/root/alm_build/upstream-lifelib/x/lifelib/libraries"
models = sorted(glob.glob(LIB + "/uslib/products/*/*_US_SEC")) + sorted(glob.glob(UP + "/uklib/products/*/*_UK_SEC"))
print("| Model | Formulas in Projection | Pass as written | Share |"); print("|---|---|---|---|")
tot = ok_tot = 0
for m in models:
    tree = ast.parse(open(m + "/Projection/__init__.py").read())
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    ok = 0
    for f in fns.values():
        good = [a.arg for a in f.args.args] == ["t"]
        body = f.body[1:] if isinstance(f.body[0], ast.Expr) and isinstance(getattr(f.body[0], "value", None), ast.Constant) else f.body
        for n in (x for b in body for x in ast.walk(b)):
            if isinstance(n, (ast.Raise, ast.Subscript, ast.For, ast.While, ast.BoolOp, ast.ListComp, ast.GeneratorExp, ast.Attribute)): good = False
            if isinstance(n, (ast.If, ast.IfExp)) and ast.unparse(n.test) != "t == 0": good = False
            if isinstance(n, ast.Compare) and ast.unparse(n) != "t == 0": good = False
            if isinstance(n, ast.Call):
                if not isinstance(n.func, ast.Name): good = False
                elif n.func.id in fns:
                    if len(n.args) != 1 or ast.unparse(n.args[0]) not in ("t", "t - 1"): good = False
                elif n.func.id not in ("min", "max", "abs", "float"): good = False
            if isinstance(n, ast.BinOp) and isinstance(n.left, ast.Name) and n.left.id == "t" and ast.unparse(n) != "t - 1": good = False
        ok += good
    tot += len(fns); ok_tot += ok
    print(f"| {os.path.basename(m)} | {len(fns)} | {ok} | {100 * ok / len(fns):.0f}% |")
print(f"| all 19 | {tot} | {ok_tot} | {100 * ok_tot / tot:.0f}% |")
