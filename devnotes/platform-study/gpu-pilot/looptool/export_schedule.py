"""Export the schedule of one model as a neutral JSON file (backends/schedule/<model>.json): everything a back end in
any language needs to write the loop form (CPU) or the one-thread-per-policy kernel (GPU), and nothing C#-specific.

It walks the same in-memory structures the C# emitter walks (looptool.emit_cs.Gen over looptool.schedule.build):
the same specialised instances, the same order, the same reference modes (current month, history ring, pure
function, keyed function, constant), the same delays and ring depths, and the same typing with every implicit
conversion of emit_cs written out as an explicit `cast` node. The node kinds and their semantics are in
backends/BACKEND-SPEC.md; backends/reference/interp.py executes the file.
"""
import ast, json, math
from .model import TIME, CONST, KEYED, F, I, B, join, terminates
from .emit_cs import Gen, Unsupported
from .schedule import ring_size

FORMAT = "lifelib-loop-schedule"
VERSION = 1
TY = {F: "f64", I: "i64", B: "bool"}


# ------------------------------------------------------------------------------------------------ typed nodes
def node(op, ty, **kw):
    d = {"op": op, "type": TY[ty] if ty in TY else ty}
    d.update(kw)
    return d


def lit(v):
    if isinstance(v, bool): return node("const", B, value=v), B
    if isinstance(v, int): return node("const", I, value=v), I
    if isinstance(v, float):
        if v != v: return node("const", F, value="nan"), F
        if math.isinf(v): return node("const", F, value="inf" if v > 0 else "-inf"), F
        return node("const", F, value=v), F
    raise Unsupported(f"constant {v!r}")


def zero(ty):
    return lit({F: 0.0, I: 0, B: False}[ty])[0]


def truth(x, t):
    if t == B: return x
    return node("ne", B, a=x, b=zero(t))


def cast(x, frm, to):
    """emit_cs.cast, explicit: bool<->number, int->float, float->int (truncation), number->bool (!= 0)."""
    if frm == to or to is None: return x
    if to == B: return truth(x, frm)
    return node("cast", to, x=x)


def num(x, t):
    return (cast(x, B, I), I) if t == B else (x, t)


class JTrans:
    """emit_cs.Trans with JSON nodes instead of C# text: one instance body as statements."""

    def __init__(self, ex, inst, ctx):
        self.X, self.g, self.inst, self.ctx = ex, ex.g, inst, ctx
        self.m = ex.g.m

    def ex(self, n):
        m = self.m
        if isinstance(n, ast.Constant):
            return lit(n.value)
        if isinstance(n, ast.Name):
            nm = n.id
            if nm in self.inst.locals: return node("local", self.inst.locals[nm], name=nm), self.inst.locals[nm]
            if nm == m.time_param and self.inst.kind == TIME: return node("month", I), I
            if self.inst.kind == KEYED and nm in self.inst.cell.params:
                pt = self.inst.param_types[self.inst.cell.params.index(nm)] or I
                return cast(node("param", I, name=nm), I, pt), pt          # passed as i64 (as emit_cs's long)
            if nm in getattr(self.inst, "generic", ()):
                return node("param", I, name=nm), I
            if nm == m.item_param:
                raise Unsupported(f"the policy index {nm} used as a value (only as the first index of a table)")
            raise Unsupported(f"name {nm}")
        if isinstance(n, ast.Attribute):
            if isinstance(n.value, ast.Name) and n.value.id == "data":
                t = self.g.data.dtype(n.attr)
                return node("data_scalar", t, name=n.attr), t
            raise Unsupported("attribute")
        if isinstance(n, ast.BinOp):
            a, ta = num(*self.ex(n.left))
            b, tb = num(*self.ex(n.right))
            op = type(n.op)
            if op in (ast.Add, ast.Sub, ast.Mult):
                s = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul"}[op]
                if F in (ta, tb): return node(s, F, a=cast(a, ta, F), b=cast(b, tb, F)), F
                return node(s, I, a=a, b=b), I
            if op is ast.Div:
                if isinstance(n.right, ast.Constant) and n.right.value != 0:
                    return node("div", F, a=cast(a, ta, F), b=cast(b, tb, F)), F
                return node("div_checked", F, a=cast(a, ta, F), b=cast(b, tb, F)), F
            if op is ast.FloorDiv:
                if F in (ta, tb): return node("floordiv", F, a=cast(a, ta, F), b=cast(b, tb, F)), F
                return node("floordiv", I, a=a, b=b), I
            if op is ast.Mod:
                if F in (ta, tb): return node("mod", F, a=cast(a, ta, F), b=cast(b, tb, F)), F
                return node("mod", I, a=a, b=b), I
            if op is ast.Pow:
                if F in (ta, tb): return node("pow", F, a=cast(a, ta, F), b=cast(b, tb, F)), F
                return node("pow", I, a=a, b=b), I
            raise Unsupported(ast.dump(n.op))
        if isinstance(n, ast.UnaryOp):
            a, ta = self.ex(n.operand)
            if isinstance(n.op, ast.Not): return node("not", B, x=truth(a, ta)), B
            a, ta = num(a, ta)
            if isinstance(n.op, ast.USub): return node("neg", ta, x=a), ta
            if isinstance(n.op, ast.UAdd): return a, ta
            raise Unsupported("unary op")
        if isinstance(n, ast.BoolOp):
            parts = [truth(*self.ex(v)) for v in n.values]
            return node("and" if isinstance(n.op, ast.And) else "or", B, args=parts), B
        if isinstance(n, ast.Compare):
            ops = {ast.Eq: "eq", ast.NotEq: "ne", ast.Lt: "lt", ast.LtE: "le", ast.Gt: "gt", ast.GtE: "ge"}
            vals = [self.ex(v) for v in [n.left] + n.comparators]
            parts = []
            for op, (a, x), (b, y) in zip(n.ops, vals, vals[1:]):
                if type(op) not in ops: raise Unsupported("comparison " + type(op).__name__)
                if (x == B) != (y == B):
                    a, x = num(a, x); b, y = num(b, y)
                if x != y and B not in (x, y):          # C# compares long with double as double
                    a, b = cast(a, x, F), cast(b, y, F)
                parts.append(node(ops[type(op)], B, a=a, b=b))
            return (node("and", B, args=parts) if len(parts) > 1 else parts[0]), B
        if isinstance(n, ast.IfExp):
            c, tc = self.ex(n.test)
            a, ta = self.ex(n.body)
            b, tb = self.ex(n.orelse)
            t = join(ta, tb)
            return node("select", t, c=truth(c, tc), a=cast(a, ta, t), b=cast(b, tb, t)), t
        if isinstance(n, ast.Subscript):
            return self.subscript(n)
        if isinstance(n, ast.Call):
            return self.call(n)
        raise Unsupported(type(n).__name__)

    def subscript(self, n):
        base = n.value
        if isinstance(base, ast.Call) and isinstance(base.func, ast.Attribute) and \
                isinstance(base.func.value, ast.Name) and base.func.value.id == "data":
            nm = base.func.attr
        elif isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name) and base.value.id == "data":
            nm = base.attr
        else:
            raise Unsupported("subscript of something other than data.NAME() or data.NAME")
        kind = self.g.data.kind[nm]
        t = self.g.data.dtype(nm)
        if kind == "policy":
            return node("data_policy", t, name=nm), t
        idx = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
        per_policy = nm in self.g.data.ptables
        if per_policy:
            i0 = idx[0]
            if not (isinstance(i0, ast.Name) and i0.id == self.m.item_param):
                raise Unsupported(f"per-policy table {nm} indexed first by something other than the policy")
            rest = idx[1:]
        else:
            rest = idx
        parts = [cast(*self.ex(ix), I) for ix in rest]
        return node("data_table", t, name=nm, per_policy=per_policy, idx=parts), t

    def call(self, n):
        f = n.func
        g = self.g
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "data":
            nm = f.attr
            if g.data.kind[nm] != "scalar": raise Unsupported(f"data.{nm}() used whole")
            t = g.data.dtype(nm)
            return node("data_scalar", t, name=nm), t
        if not isinstance(f, ast.Name): raise Unsupported("call")
        nm = f.id
        args = [self.ex(a) for a in n.args]
        if nm == "int":
            c, t = args[0]; return cast(c, t, I), I
        if nm == "float":
            c, t = args[0]; return cast(c, t, F), F
        if nm == "bool":
            c, t = args[0]; return truth(c, t), B
        if nm in ("min", "max"):
            t = None
            for _, ta in args: t = join(t, ta)
            t = I if t == B else t
            acc = cast(args[0][0], args[0][1], t)
            for c, ta in args[1:]:
                acc = node(nm, t, a=acc, b=cast(c, ta, t))
            return acc, t
        if nm == "abs":
            c, t = num(*args[0]); return node("abs", t, x=c), t
        if nm in ("expm1", "log1p"):                  # introduced by looptool/stable_forms.py
            c, t = args[0]; return node(nm, F, x=cast(c, t, F)), F
        if nm == "round":
            c, t = args[0]
            if len(args) == 2:
                return node("round_n", F, x=cast(c, t, F), n=cast(args[1][0], args[1][1], I)), F
            return node("round_i", I, x=cast(c, t, F)), I
        if nm in self.m.cells:
            return self.cell_ref(n, nm, args)
        raise Unsupported(f"call {nm}")

    def cell_ref(self, n, nm, args):
        g, ctx = self.g, self.ctx
        key = getattr(n, "_inst")
        callee = g.S.insts[key]
        ty = callee.type
        if callee.kind == CONST:
            return node("const_ref", ty, name=callee.name), ty
        if callee.kind == KEYED:
            return node("call_keyed", ty, name=callee.name, args=[cast(c, t, I) for c, t in args]), ty
        tt = cast(args[0][0], args[0][1], I)
        mode = g.node_mode(self.inst, n, ctx)
        key_arg = {}
        if nm in self.m.cfg.get("dense_phases", {}):
            if mode not in ("cur", "hist") or callee.generic != [callee.cell.params[1]]:
                raise Unsupported(f"{nm}: expected one scheduled integer index after the clock")
            key_arg["index"] = cast(*args[1], I)
        if mode == "cur":
            return node("cur", ty, name=callee.name, **key_arg), ty
        if mode == "hist":
            d = g.S.hist_depth[key]
            return node("hist", ty, name=callee.name, t=tt, shift=g.shift(self.inst, n, key), **key_arg), ty
        if mode == "func":
            extra = [cast(c, t, I) for (c, t), p in zip(args[1:], callee.cell.params[1:]) if p in callee.generic]
            cached = key in g.S.lazy and not callee.generic and tt == {"op": "month", "type": "i64"}
            return node("call_pure", ty, name=callee.name, t=tt, args=extra, cached=cached), ty
        raise Unsupported(f"reference to {callee.name} in mode {mode}")

    # ------------------------------------------------------------------ statements (emit_cs.Trans.block)
    def block(self, stmts):
        out = []
        for i, s in enumerate(stmts):
            if isinstance(s, ast.Return):
                if s.value is None:
                    out.append({"s": "return", "x": cast(lit(0)[0], I, self.ttype)})
                else:
                    c, t = self.ex(s.value)
                    out.append({"s": "return", "x": cast(c, t, self.ttype)})
                return out
            if isinstance(s, ast.Raise):
                out.append({"s": "raise", "cell_id": self.X.cell_id(self.inst)})
                return out
            if isinstance(s, ast.Assign):
                if len(s.targets) != 1 or not isinstance(s.targets[0], ast.Name):
                    raise Unsupported("assignment target")
                out.append(self.assign(s))
                continue
            if isinstance(s, (ast.Pass, ast.Expr)):
                continue
            if isinstance(s, ast.If):
                rest = stmts[i + 1:]
                has_ret = any(isinstance(x, (ast.Return, ast.Raise)) for x in ast.walk(s))
                c, tc = self.ex(s.test)
                if not has_ret:
                    out.append({"s": "if", "c": truth(c, tc), "then": self.block_open(s.body),
                                "else": self.block_open(s.orelse)})
                    continue
                then = s.body + ([] if terminates(s.body) else rest)
                els = s.orelse + ([] if terminates(s.orelse) else rest)
                out.append({"s": "if", "c": truth(c, tc), "then": self.block(then), "else": self.block(els)})
                return out
            raise Unsupported(type(s).__name__)
        out.append({"s": "return", "x": zero(self.ttype), "note": "no return statement (Python's None)"})
        return out

    def assign(self, s):
        if len(s.targets) != 1 or not isinstance(s.targets[0], ast.Name):
            raise Unsupported("assignment target")
        nm = s.targets[0].id
        c, t = self.ex(s.value)
        if nm in self.inst.locals:
            return {"s": "let", "name": nm, "x": cast(c, t, self.inst.locals[nm])}
        if (self.inst.kind == KEYED and nm in self.inst.cell.params) or nm in getattr(self.inst, "generic", ()):
            return {"s": "set_param", "name": nm, "x": cast(c, t, I)}      # the parameter is an i64 variable
        raise Unsupported(f"assignment to {nm}, which is neither a local nor a parameter")

    def block_open(self, stmts):
        """A branch without return or raise: assignments and nested ifs only (falls through)."""
        out = []
        for s in stmts:
            if isinstance(s, ast.Assign):
                out.append(self.assign(s))
            elif isinstance(s, ast.If):
                c, tc = self.ex(s.test)
                out.append({"s": "if", "c": truth(c, tc), "then": self.block_open(s.body),
                            "else": self.block_open(s.orelse)})
            elif isinstance(s, (ast.Pass, ast.Expr)):
                continue
            else:
                raise Unsupported(type(s).__name__)
        return out

    def body(self, ttype):
        self.ttype = ttype
        return {"locals": [{"name": nm, "type": TY[t]} for nm, t in sorted(self.inst.locals.items())],
                "stmts": self.block(self.inst.fdef.body)}


class Exporter:
    def __init__(self, S):
        self.S = S
        self.g = Gen(S)
        self.ids = {}

    def cell_id(self, inst):
        return self.ids.setdefault(inst.name, len(self.ids) + 1)

    def formula(self, inst):
        c = inst.cell
        txt = c.code_without_doc()
        if inst.bind:
            txt += "\n[specialised: " + ", ".join(f"{p} = {v[1]}" for p, v in inst.bind.items()) + \
                   "; constant tests folded]"
        return txt

    def export(self, results, *, translator=JTrans):
        S, g, m = self.S, self.g, self.g.m
        if translator is JTrans and not m.cfg.get("dense_phases"):
            g.loop()                   # compatibility check against the C# loop form
        dl = {k: S.delay.get(k, 0) for k in g.month_keys}
        dmax = max(dl.values()) if dl else 0
        fields = []
        for nm in sorted(g.data.kind):
            k, mm = g.data.kind[nm], m.data[nm]
            e = {"name": nm, "role": k, "dtype": "f64" if g.data.dtype(nm) == F else "i64"}
            if k == "scalar":
                e["value"] = mm["value"]
            else:
                e["shape"] = mm["shape"]
                if k == "table":
                    e["per_policy"] = nm in g.data.ptables
            fields.append(e)
        consts = []
        for k in S.const_order:
            i = S.insts[k]
            consts.append({"name": i.name, "type": TY[i.type], "formula": self.formula(i),
                           **translator(self, i, "init").body(i.type)})
        month = []
        for k in g.month_keys:
            i = S.insts[k]
            e = {"name": i.name, "type": TY[i.type], "delay": dl[k]}
            if i.cell.name in m.cfg.get("dense_phases", {}):
                e["dense"] = m.cfg["dense_phases"][i.cell.name]
            # Keep source-relative intervals, including reads through keyed
            # helpers. A history reference's emitted shift alone loses these.
            e["reads"] = sorted({(S.insts[r.callee].name, *r.offset)
                                 for r in S.refs[k] if r.mode in ("cur", "hist")})
            e["coordinates"] = [i.bind[p][0] if p in i.bind and type(i.bind[p][0]) is int else None
                                for p in i.cell.params[1:]]
            if k in S.hist_depth:
                e["ring_depth"] = S.hist_depth[k]
                e["ring_size"] = ring_size(S.hist_depth[k])
            e["formula"] = self.formula(i)
            e.update(translator(self, i, "month").body(i.type))
            month.append(e)
        fkeys = [k for k in S.month_order if k in S.func_needed] + [k for k in S.func_needed if k not in S.month_order]
        pure = []
        for k in fkeys:
            i = S.insts[k]
            pure.append({"name": i.name, "type": TY[i.type], "params": ["t"] + list(i.generic),
                         "month_cached": bool(k in S.lazy and not i.generic), "formula": self.formula(i),
                         **translator(self, i, "func").body(i.type)})
        keyed = []
        for k in g._keyed_order():
            i = S.insts[k]
            keyed.append({"name": i.name, "type": TY[i.type], "params": list(i.cell.params),
                          "formula": self.formula(i), **translator(self, i, "keyed").body(i.type)})
        rewrites = []
        for i in S.insts.values():
            for r in getattr(i.fdef, "_rewrites", []):
                rewrites.append({"cell": i.name, **r})
        hz = S.insts[S.horizon]
        quantities = [{"name": qn, "index": q, "cell": S.insts[S.roots[qn]].name, "delay": dl.get(S.roots[qn], 0)}
                      for q, qn in enumerate(m.quantities)]
        return {
            "scheduler": "isl",
            "format": FORMAT, "version": VERSION, "model": m.cfg.get("name"),
            "source": "generated by looptool/export_schedule.py from the model's formulas, adjustments and "
                      "model_config.json with the ISL scheduler",
            "inputs": {"dir": None, "points": results["points"], "T": results["T"],
                       "timing_policies": results["timing_policies"], "fields": fields},
            "quantities": quantities,
            "constants": consts,
            "horizon": {"constant": hz.name, "type": TY[hz.type]},
            "month": {"max_delay": dmax, "cells": month,
                      **({"start": {"constant": S.insts[(g.start_cell, ())].name,
                                    "type": TY[S.insts[(g.start_cell, ())].type]}} if g.start_cell else {})},
            "pure_functions": pure,
            "keyed_functions": keyed,
            "rewrites": {"stable_forms": bool(m.cfg.get("stable_forms", True)), "sites": rewrites,
                         "what": "the converter's stable single-precision forms (looptool/stable_forms.py); the "
                                 "model's formulas are unchanged; `formula` shows them as written"},
            "errors": {"flags": {"INDEX": 1, "DIV0": 2, "POW": 4, "RAISE": 8, "HIST": 16, "HORIZON": 32, "ROUND": 64},
                       "cell_ids": {nm: i for nm, i in sorted(self.ids.items(), key=lambda x: x[1])}},
            "counts": {"constants": len(consts), "month_cells": len(month), "pure_functions": len(pure),
                       "keyed_functions": len(keyed), "rings": sum(1 for e in month if "ring_depth" in e),
                       "delayed_cells": sum(1 for e in month if e["delay"])},
        }


def export(cfg_path, input_dir_rel=None, stable_forms=None):
    import os
    from .schedule import build
    cfg = json.load(open(cfg_path))
    if stable_forms is not None:                 # the switch; otherwise model_config.json's, default on
        cfg["stable_forms"] = bool(stable_forms)
    S = build(cfg, os.path.dirname(os.path.abspath(cfg_path)))
    if S.problems:
        raise RuntimeError("not schedulable: " + "; ".join(f"{p['cell']}: {p['what']}" for p in S.problems))
    in_dir = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(cfg_path)), cfg["model_dir"]))
    results = json.load(open(os.path.join(in_dir, cfg.get("results", "results.json"))))
    d = Exporter(S).export(results)
    d["inputs"]["dir"] = input_dir_rel
    if cfg.get("checker"):
        d["check"] = dict(cfg["checker"])      # the existing checker in the inputs folder, and its file names
    return d
