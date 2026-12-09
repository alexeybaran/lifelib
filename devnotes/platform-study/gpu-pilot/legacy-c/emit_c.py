"""Generate C from the schedule: the loop kernel body (per-policy constants + one month, every Cell one block with
its formula as a comment above it) and, from the same formulas, the memoised-recursion baseline.

The generated text uses only C99 that MSVC, gcc and NVRTC all accept, includes no header, and calls only the
helpers of runtime/pyrt.h and the C library's pow/floor/fmod/fabs/copysign."""
import ast, json
from .model import TIME, CONST, KEYED, F, I, B, join, Instance, fold_cell, TypeInfer, terminates
from .schedule import ring_size

CT = {F: "double", I: "i64", B: "int"}


class Unsupported(Exception):
    pass


def c_comment(text, ind):
    lines = text.replace("*/", "* /").splitlines()
    return [ind + "/* " + lines[0]] + [ind + " * " + l for l in lines[1:]] + [ind + " */"]


def lit(v):
    if isinstance(v, bool): return ("1" if v else "0"), B
    if isinstance(v, int):
        return (str(v) + ("LL" if abs(v) >= 2 ** 31 else "")), I
    if isinstance(v, float):
        if v != v: return "PILOT_NAN", F
        if v in (float("inf"), float("-inf")): return ("PILOT_INF" if v > 0 else "(-PILOT_INF)"), F
        r = repr(v)
        if "e" not in r and "." not in r: r += ".0"
        return r, F
    raise Unsupported(f"constant {v!r}")


def strip_parens(code):
    """Drop one pair of parentheses enclosing the whole expression (an if test needs none of its own)."""
    if not (code.startswith("(") and code.endswith(")")):
        return code
    depth = 0
    for i, ch in enumerate(code):
        depth += ch == "("
        depth -= ch == ")"
        if depth == 0 and i < len(code) - 1:
            return code
    return code[1:-1]


def truth(code, t):
    if t == B: return code
    if t == I: return f"({code} != 0)"
    return f"({code} != 0.0)"


def cast(code, frm, to):
    if to == F and frm != F: return f"(double)({code})"
    if to == I and frm == F: return f"(i64)({code})"
    return code


class DataInfo:
    """How each data.NAME() is read: scalar, per-policy array (indexed by the item parameter), or table."""

    def __init__(self, model, all_fdefs):
        self.m = model
        self.kind = {}
        meta = model.data
        by_item, other = set(), set()
        for fd in all_fdefs:
            for n in ast.walk(fd):
                if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Call) and \
                        isinstance(n.value.func, ast.Attribute):
                    nm = n.value.func.attr
                    if isinstance(n.slice, ast.Name) and n.slice.id == model.item_param:
                        by_item.add(nm)
                    else:
                        other.add(nm)
                elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and \
                        isinstance(n.func.value, ast.Name) and n.func.value.id == "data":
                    self.kind.setdefault(n.func.attr, None)
        for nm in sorted(self.kind):
            mm = meta[nm]
            if mm["kind"] == "scalar":
                self.kind[nm] = "scalar"
            elif nm in by_item and nm not in other and len(mm["shape"]) == 1:
                self.kind[nm] = "policy"
            else:
                self.kind[nm] = "table"

    def fields(self):
        """Book struct fields, every one 8 bytes: (name, ctype, role, data name)."""
        out = []
        for nm in sorted(self.kind):
            k, mm = self.kind[nm], self.m.data[nm]
            if k == "scalar":
                v = mm["value"]
                out.append((nm, "double" if isinstance(v, float) else "i64", "scalar", nm))
            else:
                ct = "const double*" if mm["dtype"].startswith("float") else "const i64*"
                out.append((nm, ct, k, nm))
                if k == "table":
                    for d in range(len(mm["shape"])):
                        out.append((f"{nm}_d{d}", "i64", f"dim{d}", nm))
        return out

    def dtype(self, nm):
        mm = self.m.data[nm]
        if mm["kind"] == "scalar":
            return F if isinstance(mm["value"], float) else I
        return F if mm["dtype"].startswith("float") else I


class Trans:
    """Translate one instance body to C statements that assign the Cell's value to `target` on every path."""

    def __init__(self, gen, inst, ctx, target):
        self.g, self.inst, self.ctx, self.target = gen, inst, ctx, target
        self.m = gen.m
        self.err = "&c->err" if ctx == "rec" else "&s->err"
        self.cellp = "&c->err_cell" if ctx == "rec" else "&s->err_cell"

    # ------------------------------------------------------------------ expressions
    def ex(self, n):
        g, m = self.g, self.m
        if isinstance(n, ast.Constant):
            return lit(n.value)
        if isinstance(n, ast.Name):
            nm = n.id
            if nm in self.inst.locals: return f"l_{nm}", self.inst.locals[nm]
            if nm == m.time_param and self.inst.kind == TIME: return "t", I
            if self.inst.kind == KEYED and nm in self.inst.cell.params:
                return f"k_{nm}", self.inst.param_types[self.inst.cell.params.index(nm)] or I
            if self.ctx == "rec" and nm in self.inst.cell.params:
                return f"a_{nm}", I
            if nm == m.item_param: return ("c->n" if self.ctx == "rec" else "n"), I
            raise Unsupported(f"name {nm}")
        if isinstance(n, ast.BinOp):
            a, ta = self.ex(n.left)
            b, tb = self.ex(n.right)
            op = type(n.op)
            if op in (ast.Add, ast.Sub, ast.Mult):
                s = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[op]
                if F in (ta, tb): return f"({cast(a, ta, F)} {s} {cast(b, tb, F)})", F
                return f"({a} {s} {b})", I
            if op is ast.Div:
                if isinstance(n.right, ast.Constant) and n.right.value != 0:
                    return f"({cast(a, ta, F)} / {cast(b, tb, F)})", F
                return f"py_div_f({cast(a, ta, F)}, {cast(b, tb, F)}, {self.err})", F
            if op is ast.FloorDiv:
                if F in (ta, tb): return f"py_floordiv_f({cast(a, ta, F)}, {cast(b, tb, F)}, {self.err})", F
                return f"py_floordiv_i({a}, {b}, {self.err})", I
            if op is ast.Mod:
                if F in (ta, tb): return f"py_mod_f({cast(a, ta, F)}, {cast(b, tb, F)}, {self.err})", F
                return f"py_mod_i({a}, {b}, {self.err})", I
            if op is ast.Pow:
                if F in (ta, tb): return f"py_pow({cast(a, ta, F)}, {cast(b, tb, F)}, {self.err})", F
                return f"py_ipow({a}, {b}, {self.err})", I
            raise Unsupported(ast.dump(n.op))
        if isinstance(n, ast.UnaryOp):
            a, ta = self.ex(n.operand)
            if isinstance(n.op, ast.Not): return f"(!{truth(a, ta)})", B
            if isinstance(n.op, ast.USub): return f"(-{a})", (I if ta == B else ta)
            if isinstance(n.op, ast.UAdd): return a, ta
            raise Unsupported("unary op")
        if isinstance(n, ast.BoolOp):
            parts = [self.ex(v) for v in n.values]
            s = " && " if isinstance(n.op, ast.And) else " || "
            return "(" + s.join(truth(c, t) for c, t in parts) + ")", B
        if isinstance(n, ast.Compare):
            ops = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
            vals = [self.ex(v) for v in [n.left] + n.comparators]
            parts = []
            for op, (a, _), (b, _) in zip(n.ops, vals, vals[1:]):
                if type(op) not in ops: raise Unsupported("comparison " + type(op).__name__)
                parts.append(f"({a} {ops[type(op)]} {b})")
            return ("(" + " && ".join(parts) + ")" if len(parts) > 1 else parts[0]), B
        if isinstance(n, ast.IfExp):
            c, tc = self.ex(n.test)
            a, ta = self.ex(n.body)
            b, tb = self.ex(n.orelse)
            t = join(ta, tb)
            return f"({truth(c, tc)} ? {cast(a, ta, t)} : {cast(b, tb, t)})", t
        if isinstance(n, ast.Subscript):
            return self.subscript(n)
        if isinstance(n, ast.Call):
            return self.call(n)
        raise Unsupported(type(n).__name__)

    def subscript(self, n):
        base = n.value
        if not (isinstance(base, ast.Call) and isinstance(base.func, ast.Attribute) and
                isinstance(base.func.value, ast.Name) and base.func.value.id == "data"):
            raise Unsupported("subscript of something other than data.NAME()")
        nm = base.func.attr
        kind = self.g.data.kind[nm]
        t = self.g.data.dtype(nm)
        bk = "c->B" if self.ctx == "rec" else "B"
        if kind == "policy":
            return f"{bk}->{nm}[{'c->n' if self.ctx == 'rec' else 'n'}]", t
        idx = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
        parts = []
        for d, ix in enumerate(idx):
            c, tc = self.ex(ix)
            parts.append(f"py_ix({cast(c, tc, I)}, {bk}->{nm}_d{d}, {self.err})")
        off = parts[0]
        stride = f"{bk}->{nm}_d0"
        for d in range(1, len(parts)):
            off = f"{off} + {stride} * {parts[d]}"
            stride = f"{stride} * {bk}->{nm}_d{d}"
        return f"{bk}->{nm}[{off}]", t

    def call(self, n):
        f = n.func
        g = self.g
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "data":
            nm = f.attr
            if g.data.kind[nm] != "scalar": raise Unsupported(f"data.{nm}() used whole")
            return f"{'c->B' if self.ctx == 'rec' else 'B'}->{nm}", g.data.dtype(nm)
        if not isinstance(f, ast.Name): raise Unsupported("call")
        nm = f.id
        args = [self.ex(a) for a in n.args]
        if nm == "int":
            c, t = args[0]; return (f"(i64)({c})" if t == F else c), I
        if nm == "float":
            c, t = args[0]; return cast(c, t, F), F
        if nm == "bool":
            c, t = args[0]; return truth(c, t), B
        if nm in ("min", "max"):
            t = None
            for _, ta in args: t = join(t, ta)
            fn = f"py_{nm}_{'f' if t == F else 'i'}"
            acc = cast(args[0][0], args[0][1], t)
            for c, ta in args[1:]:
                acc = f"{fn}({acc}, {cast(c, ta, t)})"
            return acc, (I if t == B else t)
        if nm == "round":
            c, t = args[0]
            if len(args) == 2:      # round(x, n): Python's correctly rounded decimal rounding, a float
                return f"py_round_n({cast(c, t, F)}, {cast(args[1][0], args[1][1], I)}, {self.err})", F
            return f"py_round_i({cast(c, t, F)}, {self.err})", I     # round(x): half to even, an int
        if nm == "abs":
            c, t = args[0]; return (f"py_abs_f({c})" if t == F else f"py_abs_i({c})"), (I if t == B else t)
        if nm in self.m.cells:
            return self.cell_ref(n, nm, args)
        raise Unsupported(f"call {nm}")

    def cell_ref(self, n, nm, args):
        g, ctx = self.g, self.ctx
        if ctx == "rec":
            cell = self.m.cells[nm]
            ty = g.rec_types[nm]
            a = ", ".join(["c"] + [cast(c, t, I) for c, t in args])
            return f"r_{nm}({a})", ty
        key = getattr(n, "_inst")
        callee = g.S.insts[key]
        ty = callee.type
        if callee.kind == CONST:
            return f"s->k_{callee.name}", ty
        if callee.kind == KEYED:
            a = ", ".join(["B", "n", "s", "t"] + [cast(c, t, I) for c, t in args])
            return f"kf_{callee.name}({a})", ty
        # time Cell
        tt, ttt = args[0]
        tt = cast(tt, ttt, I)
        mode = g.node_mode(self.inst, n, ctx)
        if mode == "cur":
            return f"c_{callee.name}", ty
        if mode == "hist":
            d = g.S.hist_depth[key]
            M = ring_size(d) - 1
            return f"s->h_{callee.name}[py_hist(t, {tt}, {d}, {M}, &s->err)]", ty
        if mode == "func":
            return f"fn_{callee.name}(B, n, s, {tt})", ty
        raise Unsupported(f"reference to {callee.name} in mode {mode}")

    # ------------------------------------------------------------------ statements
    def block(self, stmts, ind):
        out = []
        for i, s in enumerate(stmts):
            if isinstance(s, ast.Return):
                c, t = self.ex(s.value) if s.value is not None else ("0", I)
                out.append(f"{ind}{self.target} = {cast(c, t, self.ttype)};")
                return out
            if isinstance(s, ast.Raise):
                out.append(f"{ind}py_raise({self.err}, {self.cellp}, {self.g.cell_id(self.inst)}); "
                           f"{self.target} = 0;")
                return out
            if isinstance(s, ast.Assign):
                if len(s.targets) != 1 or not isinstance(s.targets[0], ast.Name):
                    raise Unsupported("assignment target")
                nm = s.targets[0].id
                c, t = self.ex(s.value)
                if nm in self.inst.locals:
                    out.append(f"{ind}l_{nm} = {cast(c, t, self.inst.locals[nm])};")
                else:                              # a parameter reassigned (keyed Cells): the C argument
                    tgt, tt = self.ex(ast.Name(id=nm, ctx=ast.Load()))
                    out.append(f"{ind}{tgt} = {cast(c, t, tt)};")
                continue
            if isinstance(s, (ast.Pass, ast.Expr)):
                continue
            if isinstance(s, ast.If):
                rest = stmts[i + 1:]
                has_ret = any(isinstance(x, (ast.Return, ast.Raise)) for x in ast.walk(s))
                if not has_ret:
                    out += self.if_lines(s, s.body, s.orelse, ind)
                    continue
                then = s.body + ([] if terminates(s.body) else rest)
                els = s.orelse + ([] if terminates(s.orelse) else rest)
                out += self.if_lines(s, then, els, ind)
                return out
            raise Unsupported(type(s).__name__)
        out.append(f"{ind}{self.target} = 0; /* no return: Python's None */")
        return out

    def if_lines(self, s, then, els, ind):
        c, tc = self.ex(s.test)
        out = [f"{ind}if ({strip_parens(truth(c, tc))}) {{"] + self.block(then, ind + "    ")
        if els:
            if len(els) == 1 and isinstance(els[0], ast.If) and \
                    any(isinstance(x, (ast.Return, ast.Raise)) for x in ast.walk(els[0])):
                e = els[0]
                sub = self.if_lines(e, e.body + ([] if terminates(e.body) else []), e.orelse, ind)
                out.append(f"{ind}}} else " + sub[0].lstrip())
                out += sub[1:]
                return out
            out.append(f"{ind}}} else {{")
            out += self.block(els, ind + "    ")
        out.append(f"{ind}}}")
        return out

    def body(self, ttype, ind):
        self.ttype = ttype
        lines = []
        for nm, t in sorted(self.inst.locals.items()):
            lines.append(f"{ind}{CT[t]} l_{nm};")
        return lines + self.block(self.inst.fdef.body, ind)


class Gen:
    def __init__(self, S):
        self.S, self.m = S, S.model
        fdefs = [i.fdef for i in S.insts.values()] + [c.fdef for c in self.m.cells.values()]
        self.data = DataInfo(self.m, fdefs)
        self.ids = {}
        self._node_modes()
        self._month_needed()

    def cell_id(self, inst):
        return self.ids.setdefault(inst.name, len(self.ids) + 1)

    def _node_modes(self):
        """Mode of each call node inside each instance body: direct references keep their own mode; nodes inside
        a keyed Cell get one mode valid for every call site (history if all sites read it so, else function)."""
        S = self.S
        self.direct = {}
        keyed_modes = {}
        for k, rs in S.refs.items():
            if S.insts[k].kind == KEYED:
                continue                      # a keyed Cell's own analysis: its call sites decide
            for r in rs:
                if r.via is None:
                    self.direct[(k, id(r.node))] = r.mode
                else:
                    keyed_modes.setdefault(id(r.node), set()).add((r.mode, r.callee))
        self.keyed_node = {}
        for nid, ms in keyed_modes.items():
            modes = {m for m, _ in ms}
            callee = next(iter(ms))[1]
            if modes == {"hist"}: self.keyed_node[nid] = "hist"
            elif S.pure.get(callee): self.keyed_node[nid] = "func"
            elif modes == {"const"}: self.keyed_node[nid] = "const"
            else: raise Unsupported(f"reference inside a keyed Cell needs modes {modes}")

    def node_mode(self, inst, n, ctx):
        if ctx == "func":
            return "func"
        if inst.kind == KEYED:
            return self.keyed_node.get(id(n), "func")
        return self.direct.get((inst.key, id(n)))

    def _month_needed(self):
        S = self.S
        need = set(S.roots.values())
        stack = list(need)
        keyed_seen = set()
        while stack:
            k = stack.pop()
            for r in S.refs[k]:
                if r.mode in ("cur", "hist") and r.callee not in need:
                    need.add(r.callee); stack.append(r.callee)
        self.month_keys = [k for k in S.month_order if k in need]

    # ------------------------------------------------------------------ generated pieces
    def book_struct(self):
        L = ["/* Book: the inputs of a run, every field 8 bytes (pointers to per-policy arrays and tables,",
             " * table dimensions, data scalars). Generated from the data the formulas read. */",
             "typedef struct {"]
        for nm, ct, role, _ in self.data.fields():
            L.append(f"    {ct} {nm};{'' if role != 'policy' else '   /* per policy */'}")
        L.append("} Book;")
        return L

    def state_struct(self):
        S = self.S
        L = ["/* State of one policy: its constants, the history rings of the time Cells read at earlier",
             " * months, and its error flags. Fixed size: no allocation in the kernel. */", "typedef struct {"]
        for k in S.const_order:
            i = S.insts[k]
            L.append(f"    {CT[i.type]} k_{i.name};")
        for k in self.month_keys:
            if k in S.hist_depth:
                i = S.insts[k]
                L.append(f"    {CT[i.type]} h_{i.name}[{ring_size(S.hist_depth[k])}];"
                         f"   /* look-back {S.hist_depth[k]} */")
        L += ["    int err;", "    int err_cell;", "} State;"]
        return L

    def formula_comment(self, inst, ind):
        c = inst.cell
        head = c.code_without_doc()
        if inst.bind:
            head += "\n[specialised: " + ", ".join(f"{p} = {v[1]}" for p, v in inst.bind.items()) + \
                    "; constant tests folded]"
        return c_comment(head, ind)

    def block_for(self, inst, ctx, target, ind, declare=True):
        tr = Trans(self, inst, ctx, target)
        L = self.formula_comment(inst, ind)
        if declare:
            L.append(f"{ind}{CT[inst.type]} {target};")
        L.append(ind + "{")
        L += tr.body(inst.type, ind + "    ")
        L.append(ind + "}")
        return L

    def kernel_body(self):
        S = self.S
        L = ["/* ===== GENERATED by looptool from formulas.json: do not edit; edit the formulas and regenerate. =====",
             f" * model: {self.m.cfg.get('space')} ; {len(self.m.cells)} Cells, {len(S.insts)} instances; "
             f"per month {len(self.month_keys)} assignments; constants {len(S.const_order)}.",
             " * Each Cell is one block below, its Python formula as the comment above it. */", ""]
        L += [f"#define PILOT_NQ {len(self.m.quantities)}", ""]
        L += self.book_struct() + [""] + self.state_struct() + [""]
        # pure functions (evaluated on demand at data-dependent months), callees first
        fkeys = [k for k in S.month_order if k in S.func_needed]
        for k in fkeys:
            L.append(f"PILOT_DEV {CT[S.insts[k].type]} fn_{S.insts[k].name}(const Book* B, i64 n, State* s, i64 t);")
        kkeys = self._keyed_order()
        for k in kkeys:
            i = S.insts[k]
            ps = ", ".join(f"i64 k_{p}" for p in i.cell.params)
            L.append(f"PILOT_DEV {CT[i.type]} kf_{i.name}(const Book* B, i64 n, State* s, i64 t, {ps});")
        L.append("")
        for k in fkeys:
            i = S.insts[k]
            L.append(f"/* pure: {i.name} evaluated at any month t on demand */")
            L.append(f"PILOT_DEV {CT[i.type]} fn_{i.name}(const Book* B, i64 n, State* s, i64 t) {{")
            L += self.block_for(i, "func", "v", "    ")
            L += ["    return v;", "}", ""]
        for k in kkeys:
            i = S.insts[k]
            ps = ", ".join(f"i64 k_{p}" for p in i.cell.params)
            L.append(f"/* keyed by {', '.join(i.cell.params)}: evaluated at its call site in month t */")
            L.append(f"PILOT_DEV {CT[i.type]} kf_{i.name}(const Book* B, i64 n, State* s, i64 t, {ps}) {{")
            L += self.block_for(i, "keyed", "v", "    ")
            L += ["    return v;", "}", ""]
        # constants
        L.append("/* ---- per-policy constants, in dependency order; returns the policy's horizon ---- */")
        L.append("PILOT_DEV i64 pol_init(const Book* B, i64 n, State* s) {")
        L.append("    const i64 t = 0; (void)t;")
        L.append("    s->err = 0; s->err_cell = 0;")
        for k in S.const_order:
            i = S.insts[k]
            L += self.block_for(i, "init", f"s->k_{i.name}", "    ", declare=False)
        hz = S.insts[S.horizon]
        L += [f"    return s->err ? 0 : s->k_{hz.name};", "}", ""]
        # one month
        L.append("/* ---- one month: every time Cell assigned once, in dependency order ---- */")
        L.append("PILOT_DEV void pol_month(const Book* B, i64 n, State* s, i64 t, double* out) {")
        for k in self.month_keys:
            i = S.insts[k]
            L += self.block_for(i, "month", f"c_{i.name}", "    ")
            if k in S.hist_depth:
                M = ring_size(S.hist_depth[k]) - 1
                L.append(f"    s->h_{i.name}[t & {M}] = c_{i.name};")
        for q, qn in enumerate(self.m.quantities):
            i = S.insts[S.roots[qn]]
            L.append(f"    out[{q}] = {cast('c_' + i.name, i.type, F)};   /* {qn} */")
        L.append("}")
        return "\n".join(L) + "\n"

    def _keyed_order(self):
        S = self.S
        ks = [k for k in S.keyed]
        deps = {k: {r.callee for r in S.refs[k] if S.insts[r.callee].kind == KEYED} for k in ks}
        # keyed calling keyed: callees first
        out, done = [], set()

        def visit(k):
            if k in done: return
            done.add(k)
            for d in deps.get(k, ()):
                visit(d)
            out.append(k)
        for k in ks: visit(k)
        return out

    def stats(self):
        return {"cells": len(self.m.cells), "instances": len(self.S.insts),
                "constants_per_policy": len(self.S.const_order),
                "assignments_per_month": len(self.month_keys),
                "pure_functions": len(self.S.func_needed), "keyed_functions": len(self.S.keyed)}

    def book_layout(self):
        return [{"name": nm, "ctype": ct, "role": role, "data": d} for nm, ct, role, d in self.data.fields()]

    # ------------------------------------------------------------------ the recursive baseline
    def recursive(self, kcap_lo=-256, kcap_n=1024):
        """One C function per Cell (the original, unspecialised formula), each with a dense cache and a cache
        check per call: the form the six prototypes executed."""
        m, S = self.m, self.S
        refs = m.refs if m.cfg.get("fold_references", True) else {}
        gen = {}
        for nm, c in m.cells.items():
            fd = fold_cell(c, refs, {})
            gi = Instance((nm, ()), c, nm, {}, fd)
            gen[(nm, ())] = gi
        for gi in gen.values():
            for n in ast.walk(gi.fdef):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in m.cells:
                    n._inst = (n.func.id, ())
        reach = set()
        stack = [m.calls[q][0] for q in m.quantities] + [m.horizon_cell]
        while stack:
            x = stack.pop()
            if x in reach: continue
            reach.add(x)
            for n in ast.walk(gen[(x, ())].fdef):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in m.cells:
                    stack.append(n.func.id)
        gen = {k: v for k, v in gen.items() if k[0] in reach}

        class TI(TypeInfer):
            pass
        ti = TI(m, gen)
        # extra parameters of time Cells are small integers (the enumerations they are called with)
        orig_block = ti.block

        def run():
            for it in range(52):
                ti.changed = False
                ti.warnings = {}
                for inst in gen.values():
                    env = {}
                    if inst.kind == KEYED:
                        pts = ti.key_param_types.get(inst.cell.name) or [I] * len(inst.cell.params)
                        env = {p: t for p, t in zip(inst.cell.params, pts)}
                        inst.param_types = pts
                    elif inst.kind == TIME:
                        env = {p: I for p in inst.cell.params}
                    rets = []
                    orig_block(inst.fdef.body, env, inst, rets)
                    inst.locals = {k: v for k, v in env.items() if k not in inst.cell.params}
                    r = None
                    for t in rets:
                        if t is not None: r = join(r, t)
                    if r != inst.type:
                        inst.type = r; ti.changed = True
                if not ti.changed: break
            for inst in gen.values():
                if inst.type is None: inst.type = F
                for k, v in list(inst.locals.items()):
                    if v is None: inst.locals[k] = F
        run()
        self.rec_types = {k[0]: v.type for k, v in gen.items()}
        # cache shapes: time Cells over months x each extra argument's constant range; keyed over a key window
        extra_n = {}
        for k, inst in S.insts.items():
            nm = inst.cell.name
            if inst.kind == TIME and len(inst.cell.params) > 1:
                vals = k[1]
                cur = extra_n.get(nm, [0] * len(vals))
                extra_n[nm] = [max(a, int(v) + 1) for a, v in zip(cur, vals)]
        L = ["/* ===== GENERATED by looptool from formulas.json: the memoised-recursion baseline. =====",
             " * One function per Cell, as written (not specialised); each value is cached in a dense array",
             " * and every call checks the cache first (stamp == policy generation). */", ""]
        L += [f"#define PILOT_NQ {len(m.quantities)}", ""]
        L += self.book_struct() + [""]
        L.append("typedef struct {")
        L += ["    const Book* B;", "    i64 n;", "    int gen;", "    i64 tcap;", "    int err;", "    int err_cell;"]
        order = [nm for nm in m.order if (nm, ()) in gen]
        for nm in order:
            L.append(f"    int* st_{nm}; {CT[self.rec_types[nm]]}* v_{nm};")
        L.append("} Ctx;")
        L.append("")
        sizes = {}
        for nm in order:
            c = m.cells[nm]
            if c.kind == CONST: sizes[nm] = "1"
            elif c.kind == KEYED: sizes[nm] = str(kcap_n ** len(c.params))
            else:
                prod = 1
                for x in extra_n.get(nm, []): prod *= x
                sizes[nm] = f"c->tcap * {prod}"
        L.append("/* bytes needed for the caches of one context */")
        L.append("static size_t ctx_bytes(i64 tcap) {")
        L.append("    size_t b = 0; Ctx tmp; Ctx* c = &tmp; c->tcap = tcap;")
        for nm in order:
            L.append(f"    b += (size_t)({sizes[nm]}) * (sizeof(int) + sizeof({CT[self.rec_types[nm]]}));")
        L += ["    return b;", "}"]
        L.append("static void ctx_bind(Ctx* c, char* mem, i64 tcap) {")
        L.append("    c->tcap = tcap;")
        for nm in order:
            L.append(f"    c->st_{nm} = (int*)mem; mem += sizeof(int) * (size_t)({sizes[nm]});")
        for nm in order:
            L.append(f"    c->v_{nm} = ({CT[self.rec_types[nm]]}*)mem; "
                     f"mem += sizeof({CT[self.rec_types[nm]]}) * (size_t)({sizes[nm]});")
        L += ["}", ""]
        # prototypes
        def sig(nm):
            c = m.cells[nm]
            if c.kind == KEYED:
                ps = ["Ctx* c"] + [f"i64 k_{p}" for p in c.params]
            else:
                ps = ["Ctx* c"] + [("i64 t" if j == 0 and c.kind == TIME else f"i64 a_{p}") for j, p in enumerate(c.params)]
            return ", ".join(ps)
        for nm in order:
            L.append(f"static {CT[self.rec_types[nm]]} r_{nm}({sig(nm)});")
        L.append("")
        for nm in order:
            gi = gen[(nm, ())]
            c = m.cells[nm]
            ty = CT[self.rec_types[nm]]
            tr = Trans(self, gi, "rec", "v")
            L += c_comment(c.code_without_doc(), "")
            L.append(f"static {ty} rb_{nm}({sig(nm)}) {{")
            L.append(f"    {ty} v;")
            L.append("    {")
            L += tr.body(gi.type, "        ")
            L += ["    }", "    return v;", "}"]
            # cached wrapper
            args = ", ".join(["c"] + ([f"k_{p}" for p in c.params] if c.kind == KEYED else
                                      [("t" if j == 0 and c.kind == TIME else f"a_{p}") for j, p in enumerate(c.params)]))
            L.append(f"static {ty} r_{nm}({sig(nm)}) {{")
            if c.kind == CONST:
                L.append("    i64 ix = 0;")
            elif c.kind == KEYED:
                L.append(f"    i64 ix = 0, w = 1;")
                for p in c.params:
                    L.append(f"    if (k_{p} < {kcap_lo} || k_{p} >= {kcap_lo + kcap_n}) return rb_{nm}({args});")
                    L.append(f"    ix += (k_{p} - ({kcap_lo})) * w; w *= {kcap_n};")
            else:
                L.append("    if (t < 0 || t >= c->tcap) return rb_" + nm + f"({args});")
                L.append("    i64 ix = t;")
                for j, p in enumerate(c.params[1:]):
                    nmax = extra_n[nm][j]
                    L.append(f"    if (a_{p} < 0 || a_{p} >= {nmax}) return rb_{nm}({args});")
                    L.append(f"    ix = ix * {nmax} + a_{p};")
            L.append(f"    if (c->st_{nm}[ix] == c->gen) return c->v_{nm}[ix];")
            L.append(f"    {ty} v = rb_{nm}({args});")
            L.append(f"    c->st_{nm}[ix] = c->gen; c->v_{nm}[ix] = v;")
            L.append("    return v;")
            L.append("}")
            L.append("")
        # results of one month
        L.append("static void rec_month(Ctx* c, i64 t, double* out) {")
        for q, qn in enumerate(m.quantities):
            call = m.calls[qn]
            extra = ", ".join(str(int(m.refs[e] if isinstance(e, str) else e)) for e in call[1:])
            ty = self.rec_types[call[0]]
            L.append(f"    out[{q}] = {cast(f'r_{call[0]}(c, t' + (', ' + extra if extra else '') + ')', ty, F)};")
        L.append("}")
        L.append(f"static i64 rec_horizon(Ctx* c) {{ return r_{m.horizon_cell}(c); }}")
        return "\n".join(L) + "\n"
