"""Stable single-precision forms: an automatic pass over every Cell instance's formula (after References and bound
parameters are folded), on by default; model_config.json `"stable_forms": false` turns it off.

The owner approved these rewrites as a class (precision study, devnotes/platform-study/gpu-pilot/precision-study,
section 2.1). Each is an identity in exact arithmetic; in float64 the results move by a few units in the last place.
They remove the forms that lose digits in float32: a number near 1 formed, then the 1 removed.

  fold              an expression of literals (References are literals by now) including `**`
                    -> its value, computed once in float64 at conversion          (ULSG: 1.055 ** (1/12) - 1)
  stable_rate       (1 + x) ** c - 1      -> expm1(c * log1p(x))               (a monthly rate from an annual one)
  stable_decrement  1 - (1 - q) ** c      -> -expm1(c * log1p(-q))             (a monthly decrement)
  growth            A * (1 + r)           -> A + A * r                         (growth by a small rate)
  survival          A * (1 - q)           -> A - A * q                         (survival by a small decrement)

c is a literal; x, q any expression; r, q in growth and survival a name, a Cell reference or a conversion (a single
value, as the study's patterns). Rates and growth go together: the study measured MYGA worse with rates alone.
Every site is recorded (original and emitted form, as Python text) on the formula: fdef._rewrites.
"""
import ast, copy, math

FUNCS = ("expm1", "log1p")                 # the node kinds the pass introduces (BACKEND-SPEC section 3)


def _num(n):
    return isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)


def _one(n):
    return _num(n) and n.value == 1


def _call(name, arg):
    return ast.Call(func=ast.Name(id=name, ctx=ast.Load()), args=[arg], keywords=[])


class StableForms(ast.NodeTransformer):
    def __init__(self, cells):
        self.cells = cells
        self.records = []

    def _single(self, r):
        """A single value: a name, a Cell reference, or a conversion of one (not a literal, not an expression)."""
        if isinstance(r, ast.Name):
            return True
        if isinstance(r, ast.Call) and isinstance(r.func, ast.Name):
            if r.func.id in self.cells:
                return True
            if r.func.id in ("float", "int") and len(r.args) == 1:
                return self._single(r.args[0])
        return False

    def _rec(self, kind, before, after, node):
        self.records.append({"rewrite": kind, "original": before, "emitted": ast.unparse(after)})
        return ast.fix_missing_locations(ast.copy_location(after, node))

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        o = node.operand
        if isinstance(node.op, ast.USub) and _num(o) and hasattr(o, "_src"):
            c = ast.Constant(value=-o.value)
            c._src = f"-({o._src})"
            self._replace_fold(o, c)
            return ast.copy_location(c, node)
        return node

    def _replace_fold(self, children, c):
        """A literal folded from literals: one record for the whole expression (children's records merged)."""
        kids = children if isinstance(children, list) else [children]
        drop = {id(k) for k in kids if hasattr(k, "_src")}
        self.records = [r for r in self.records if r.get("_id") not in drop]
        self.records.append({"rewrite": "fold", "original": c._src, "emitted": repr(c.value), "_id": id(c)})

    def visit_BinOp(self, node):
        before = ast.unparse(node)
        self.generic_visit(node)
        a, b = node.left, node.right
        # fold: literals only, with ** among them (the loop tool's Folder already folds + - * / of literals)
        if _num(a) and _num(b) and (isinstance(node.op, ast.Pow) or hasattr(a, "_src") or hasattr(b, "_src")):
            ops = {ast.Add: lambda x, y: x + y, ast.Sub: lambda x, y: x - y, ast.Mult: lambda x, y: x * y,
                   ast.Div: lambda x, y: x / y, ast.Pow: lambda x, y: x ** y}
            if type(node.op) in ops:
                try:
                    v = ops[type(node.op)](a.value, b.value)
                except (ZeroDivisionError, OverflowError, ValueError):
                    v = None
                if isinstance(v, (int, float)) and not isinstance(v, bool) and \
                        not (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
                    c = ast.Constant(value=v)
                    sa = getattr(a, "_src", repr(a.value))
                    sb = getattr(b, "_src", repr(b.value))
                    c._src = ast.unparse(ast.BinOp(left=ast.parse(sa, mode="eval").body, op=node.op,
                                                   right=ast.parse(sb, mode="eval").body))
                    self._replace_fold([a, b], c)
                    return ast.copy_location(c, node)
        if isinstance(node.op, ast.Sub):
            # (1 + x) ** c - 1  ->  expm1(c * log1p(x))
            if _one(b) and isinstance(a, ast.BinOp) and isinstance(a.op, ast.Pow) and _num(a.right):
                base, c = a.left, a.right
                if isinstance(base, ast.BinOp) and isinstance(base.op, ast.Add):
                    x = base.right if _one(base.left) else base.left if _one(base.right) else None
                    if x is not None and not _num(x):
                        new = _call("expm1", ast.BinOp(left=ast.Constant(value=float(c.value)), op=ast.Mult(),
                                                       right=_call("log1p", x)))
                        return self._rec("stable_rate", before, new, node)
            # 1 - (1 - q) ** c  ->  -expm1(c * log1p(-q))
            if _one(a) and isinstance(b, ast.BinOp) and isinstance(b.op, ast.Pow) and _num(b.right):
                base, c = b.left, b.right
                if isinstance(base, ast.BinOp) and isinstance(base.op, ast.Sub) and _one(base.left) \
                        and not _num(base.right):
                    q = base.right
                    new = ast.UnaryOp(op=ast.USub(), operand=_call("expm1", ast.BinOp(
                        left=ast.Constant(value=float(c.value)), op=ast.Mult(),
                        right=_call("log1p", ast.UnaryOp(op=ast.USub(), operand=q)))))
                    return self._rec("stable_decrement", before, new, node)
        if isinstance(node.op, ast.Mult):
            # A * (1 + r) -> A + A * r ;  A * (1 - q) -> A - A * q   (either operand order)
            for A, f in ((a, b), (b, a)):
                if isinstance(f, ast.BinOp) and isinstance(f.op, (ast.Add, ast.Sub)):
                    if isinstance(f.op, ast.Add):
                        r = f.right if _one(f.left) else f.left if _one(f.right) else None
                    else:
                        r = f.right if _one(f.left) else None
                    if r is None or not self._single(r):
                        continue
                    op = ast.Add() if isinstance(f.op, ast.Add) else ast.Sub()
                    new = ast.BinOp(left=A, op=op, right=ast.BinOp(left=copy.deepcopy(A), op=ast.Mult(), right=r))
                    return self._rec("growth" if isinstance(f.op, ast.Add) else "survival", before, new, node)
        return node


def apply(fdef, cells):
    """Rewrite one formula in place; returns the list of sites (also kept as fdef._rewrites)."""
    t = StableForms(cells)
    fdef.body = [t.visit(s) for s in fdef.body]
    ast.fix_missing_locations(fdef)
    recs = [{k: v for k, v in r.items() if k != "_id"} for r in t.records]
    fdef._rewrites = recs
    return recs
