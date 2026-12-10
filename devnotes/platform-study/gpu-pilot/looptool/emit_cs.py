"""Generate C# from the schedule: both forms of one model, from the same parsed formulas.

  loop      : per policy, the constants once (PolInit), then one method per month (Month) in which every Cell is one
              block assigning a local, in the schedule's order; state carried between months in small fixed arrays
              of a per-thread State object (allocated once per thread, reused for every policy); no recursion, no
              allocation in the run.
  recursive : one method per Cell, as written (not specialised), each value cached in a dense array with a cache
              check per call (stamp == policy generation): the form the platform prototypes executed.

Every Cell's original Python formula is the comment above its code. The generated text uses only the helpers of
dotnet/Runtime/Py.cs. Both forms expose the same small API (class Gen.Book, class Gen.Worker) to the hand-written
driver (dotnet/Driver/Program.cs)."""
import ast
from .model import TIME, CONST, KEYED, F, I, B, join, Instance, fold_cell, TypeInfer, terminates
from .schedule import ring_size

CT = {F: "double", I: "long", B: "bool"}
ZERO = {F: "0.0", I: "0L", B: "false"}


def cs_comment(text, ind):
    return [ind + "// " + ln if ln.strip() else ind + "//" for ln in text.splitlines()]


def lit(v):
    if isinstance(v, bool): return ("true" if v else "false"), B
    if isinstance(v, int): return f"{v}L", I
    if isinstance(v, float):
        if v != v: return "double.NaN", F
        if v in (float("inf"), float("-inf")): return ("double.PositiveInfinity" if v > 0 else "double.NegativeInfinity"), F
        r = repr(v)
        if "e" not in r and "." not in r: r += ".0"
        return r, F
    raise Unsupported(f"constant {v!r}")


def truth(code, t):
    if t == B: return code
    if t == I: return f"({code} != 0L)"
    return f"({code} != 0.0)"


def cast(code, frm, to):
    if frm == to or to is None: return code
    if to == B: return truth(code, frm)
    if frm == B: return f"({code} ? 1.0 : 0.0)" if to == F else f"({code} ? 1L : 0L)"
    if to == F: return f"(double)({code})"
    if to == I: return f"(long)({code})"
    return code


def num(code, t):
    """A bool used as a number (Python: True + 1 == 2)."""
    return (cast(code, B, I), I) if t == B else (code, t)


class Unsupported(Exception):
    pass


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
                elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data" \
                        and n.attr in model.data:
                    self.kind.setdefault(n.attr, None)
        for nm in sorted(self.kind):
            mm = meta[nm]
            if mm["kind"] == "scalar":
                self.kind[nm] = "scalar"
            elif nm in by_item and nm not in other and len(mm["shape"]) == 1:
                self.kind[nm] = "policy"
            else:
                self.kind[nm] = "table"

    def dtype(self, nm):
        mm = self.m.data[nm]
        if mm["kind"] == "scalar":
            return F if isinstance(mm["value"], float) else I
        return F if mm["dtype"].startswith("float") else I



class CsData(DataInfo):
    def __init__(self, model, all_fdefs):
        super().__init__(model, all_fdefs)
        # tables read as data.NAME()[idx, ...]: one row per policy of the book (materialised by the Book)
        self.ptables = set()
        for fd in all_fdefs:
            for n in ast.walk(fd):
                if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple) and n.slice.elts and \
                        isinstance(n.slice.elts[0], ast.Name) and n.slice.elts[0].id == model.item_param:
                    b = n.value
                    nm = b.func.attr if isinstance(b, ast.Call) and isinstance(b.func, ast.Attribute) else \
                        b.attr if isinstance(b, ast.Attribute) else None
                    if nm:
                        self.ptables.add(nm)

    def fields(self):
        """Book fields: (name, C# type, role, data name)."""
        out = []
        for nm in sorted(self.kind):
            k, mm = self.kind[nm], self.m.data[nm]
            if k == "scalar":
                v = mm["value"]
                out.append((nm, "double" if isinstance(v, float) else "long", "scalar", nm))
            else:
                ct = "double[]" if mm["dtype"].startswith("float") else "long[]"
                out.append((nm, ct, k, nm))
                if k == "table":
                    for d in range(len(mm["shape"])):
                        out.append((f"{nm}_d{d}", "long", f"dim{d}", nm))
        return out


class Trans:
    """One instance body as C# statements that assign the Cell's value to `target` on every path."""

    def __init__(self, gen, inst, ctx, target):
        self.g, self.inst, self.ctx, self.target = gen, inst, ctx, target
        self.m = gen.m
        self.err = "ref c.err" if ctx == "rec" else "ref s.err"
        self.cellp = "ref c.err_cell" if ctx == "rec" else "ref s.err_cell"
        self.bk = "c.B" if ctx == "rec" else "B"
        self.nn = "c.n" if ctx == "rec" else "n"

    # ------------------------------------------------------------------ expressions
    def ex(self, n):
        m = self.m
        if isinstance(n, ast.Constant):
            return lit(n.value)
        if isinstance(n, ast.Name):
            nm = n.id
            if nm in self.inst.locals: return f"l_{nm}", self.inst.locals[nm]
            if nm == m.time_param and self.inst.kind == TIME: return "t", I
            if self.inst.kind == KEYED and nm in self.inst.cell.params:
                return f"k_{nm}", self.inst.param_types[self.inst.cell.params.index(nm)] or I
            if nm in getattr(self.inst, "generic", ()):
                return f"a_{nm}", I
            if self.ctx == "rec" and nm in self.inst.cell.params:
                return f"a_{nm}", I
            if nm == m.item_param: return self.nn, I
            raise Unsupported(f"name {nm}")
        if isinstance(n, ast.Attribute):
            if isinstance(n.value, ast.Name) and n.value.id == "data":       # data.NAME read without a call
                return f"{self.bk}.{n.attr}", self.g.data.dtype(n.attr)
            raise Unsupported("attribute")
        if isinstance(n, ast.BinOp):
            a, ta = num(*self.ex(n.left))
            b, tb = num(*self.ex(n.right))
            op = type(n.op)
            if op in (ast.Add, ast.Sub, ast.Mult):
                s = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[op]
                if F in (ta, tb): return f"({cast(a, ta, F)} {s} {cast(b, tb, F)})", F
                return f"({a} {s} {b})", I
            if op is ast.Div:
                if isinstance(n.right, ast.Constant) and n.right.value != 0:
                    return f"({cast(a, ta, F)} / {cast(b, tb, F)})", F
                return f"Py.DivF({cast(a, ta, F)}, {cast(b, tb, F)}, {self.err})", F
            if op is ast.FloorDiv:
                if F in (ta, tb): return f"Py.FloorDivF({cast(a, ta, F)}, {cast(b, tb, F)}, {self.err})", F
                return f"Py.FloorDivI({a}, {b}, {self.err})", I
            if op is ast.Mod:
                if F in (ta, tb): return f"Py.ModF({cast(a, ta, F)}, {cast(b, tb, F)}, {self.err})", F
                return f"Py.ModI({a}, {b}, {self.err})", I
            if op is ast.Pow:
                if F in (ta, tb): return f"Py.Pow({cast(a, ta, F)}, {cast(b, tb, F)}, {self.err})", F
                return f"Py.IPow({a}, {b}, {self.err})", I
            raise Unsupported(ast.dump(n.op))
        if isinstance(n, ast.UnaryOp):
            a, ta = self.ex(n.operand)
            if isinstance(n.op, ast.Not): return f"(!{truth(a, ta)})", B
            a, ta = num(a, ta)
            if isinstance(n.op, ast.USub): return f"(-{a})", ta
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
            for op, (a, x), (b, y) in zip(n.ops, vals, vals[1:]):
                if type(op) not in ops: raise Unsupported("comparison " + type(op).__name__)
                if (x == B) != (y == B):                       # bool against a number: compare as numbers
                    a, x = num(a, x); b, y = num(b, y)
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
        if isinstance(base, ast.Call) and isinstance(base.func, ast.Attribute) and \
                isinstance(base.func.value, ast.Name) and base.func.value.id == "data":
            nm = base.func.attr
        elif isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name) and base.value.id == "data":
            nm = base.attr
        else:
            raise Unsupported("subscript of something other than data.NAME() or data.NAME")
        kind = self.g.data.kind[nm]
        t = self.g.data.dtype(nm)
        bk = self.bk
        if kind == "policy":
            return f"{bk}.{nm}[{self.nn}]", t
        idx = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
        parts = []
        for d, ix in enumerate(idx):
            c, tc = self.ex(ix)
            parts.append(f"Py.Ix({cast(c, tc, I)}, {bk}.{nm}_d{d}, {self.err})")
        off = parts[0]
        stride = f"{bk}.{nm}_d0"
        for d in range(1, len(parts)):
            off = f"{off} + {stride} * {parts[d]}"
            stride = f"{stride} * {bk}.{nm}_d{d}"
        return f"{bk}.{nm}[{off}]", t

    def call(self, n):
        f = n.func
        g = self.g
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "data":
            nm = f.attr
            if g.data.kind[nm] != "scalar": raise Unsupported(f"data.{nm}() used whole")
            return f"{self.bk}.{nm}", g.data.dtype(nm)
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
            fn = f"Py.{nm.capitalize()}{'F' if t == F else 'I'}"
            acc = cast(args[0][0], args[0][1], t)
            for c, ta in args[1:]:
                acc = f"{fn}({acc}, {cast(c, ta, t)})"
            return acc, t
        if nm == "abs":
            c, t = num(*args[0]); return f"Math.Abs({c})", t
        if nm == "expm1":                               # introduced by looptool/stable_forms.py
            c, t = args[0]; return f"Py.Expm1({cast(c, t, F)})", F
        if nm == "log1p":
            c, t = args[0]; return f"Py.Log1p({cast(c, t, F)}, {self.err})", F
        if nm == "round":
            c, t = args[0]
            if len(args) == 2:
                return f"Py.RoundN({cast(c, t, F)}, {cast(args[1][0], args[1][1], I)}, {self.err})", F
            return f"Py.RoundI({cast(c, t, F)}, {self.err})", I
        if nm in self.m.cells:
            return self.cell_ref(n, nm, args)
        raise Unsupported(f"call {nm}")

    def cell_ref(self, n, nm, args):
        g, ctx = self.g, self.ctx
        if ctx == "rec":
            ty = g.rec_types[nm]
            a = ", ".join(["c"] + [cast(c, t, I) for c, t in args])
            return f"r_{nm}({a})", ty
        key = getattr(n, "_inst")
        callee = g.S.insts[key]
        ty = callee.type
        if callee.kind == CONST:
            return f"s.k_{callee.name}", ty
        if callee.kind == KEYED:
            a = ", ".join(["B", "n", "s", "t"] + [cast(c, t, I) for c, t in args])
            return f"kf_{callee.name}({a})", ty
        tt, ttt = args[0]
        tt = cast(tt, ttt, I)
        mode = g.node_mode(self.inst, n, ctx)
        if mode == "cur":
            if g.chunk_of.get(callee.key, 0) != g.chunk_of.get(self.inst.key, 0):
                return f"s.c_{callee.name}", ty                       # computed in an earlier part of the month
            return f"c_{callee.name}", ty
        if mode == "hist":
            d = g.S.hist_depth[key]
            M = ring_size(d) - 1
            sh = g.shift(self.inst, n, key)
            lat = "t" if sh == 0 else f"t + {sh}"
            if g.start_cell:                       # rings indexed from the loop's first month
                return f"s.h_{callee.name}[Py.Hist({lat} - s.T0, {tt} - s.T0, {d}, {M}, ref s.err)]", ty
            return f"s.h_{callee.name}[Py.Hist({lat}, {tt}, {d}, {M}, ref s.err)]", ty
        if mode == "func":
            extra = "".join(f", {cast(c, t, I)}" for (c, t), p in zip(args[1:], callee.cell.params[1:])
                            if p in callee.generic)
            if key in g.S.lazy and not callee.generic and tt == "t":
                return f"lz_{callee.name}(B, n, s, t)", ty          # this month's value, computed on first read
            return f"fn_{callee.name}(B, n, s, {tt}{extra})", ty
        raise Unsupported(f"reference to {callee.name} in mode {mode}")

    # ------------------------------------------------------------------ statements
    def block(self, stmts, ind):
        out = []
        for i, s in enumerate(stmts):
            if isinstance(s, ast.Return):
                c, t = self.ex(s.value) if s.value is not None else ("0L", I)
                out.append(f"{ind}{self.target} = {cast(c, t, self.ttype)};")
                return out
            if isinstance(s, ast.Raise):
                out.append(f"{ind}Py.Raise(ref {self.errobj}.err, ref {self.errobj}.err_cell, "
                           f"{self.g.cell_id(self.inst)}); {self.target} = {ZERO[self.ttype]};")
                return out
            if isinstance(s, ast.Assign):
                if len(s.targets) != 1 or not isinstance(s.targets[0], ast.Name):
                    raise Unsupported("assignment target")
                nm = s.targets[0].id
                c, t = self.ex(s.value)
                if nm in self.inst.locals:
                    out.append(f"{ind}l_{nm} = {cast(c, t, self.inst.locals[nm])};")
                else:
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
        out.append(f"{ind}{self.target} = {ZERO[self.ttype]}; // no return: Python's None")
        return out

    def if_lines(self, s, then, els, ind):
        c, tc = self.ex(s.test)
        out = [f"{ind}if ({strip_parens(truth(c, tc))}) {{"] + self.block(then, ind + "    ")
        if els:
            if len(els) == 1 and isinstance(els[0], ast.If) and \
                    any(isinstance(x, (ast.Return, ast.Raise)) for x in ast.walk(els[0])):
                e = els[0]
                sub = self.if_lines(e, e.body, e.orelse, ind)
                out.append(f"{ind}}} else " + sub[0].lstrip())
                out += sub[1:]
                return out
            out.append(f"{ind}}} else {{")
            out += self.block(els, ind + "    ")
        out.append(f"{ind}}}")
        return out

    def body(self, ttype, ind):
        self.ttype = ttype
        self.errobj = "c" if self.ctx == "rec" else "s"
        lines = [f"{ind}{CT[t]} l_{nm} = {ZERO[t]};" for nm, t in sorted(self.inst.locals.items())]
        return lines + self.block(self.inst.fdef.body, ind)


class Gen:
    """C# for one model, both forms."""

    def __init__(self, S):
        self.S, self.m = S, S.model
        fdefs = [i.fdef for i in S.insts.values()] + [c.fdef for c in self.m.cells.values()]
        self.data = CsData(self.m, fdefs)
        self._node_modes()
        self._month_needed()
        self.ids = {}
        self.chunk_of, self.exported = {}, set()
        self.start_cell = self.m.cfg.get("start_cell")            # the month loop starts at this constant
        self.namespace = self.m.cfg.get("namespace", "Pilot.Generated")
        self.mutable_book = bool(self.m.cfg.get("mutable_book"))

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


    def shift(self, inst, node, ykey):
        """Months by which the latest computed month of Y is ahead of the reader's month: d(reader) - d(Y).
        A keyed function shares one body among its call sites: every site must have the same shift."""
        dl = self.S.delay
        if inst.kind == TIME:
            return dl.get(inst.key, 0) - dl.get(ykey, 0)
        sh = {dl.get(k, 0) - dl.get(ykey, 0) for k, rs in self.S.refs.items() for r in rs
              if r.node is node and self.S.insts[k].kind == TIME}
        if len(sh) > 1:
            raise Unsupported(f"keyed Cell {inst.name} is called from Cells of different delays")
        return sh.pop() if sh else 0

    def cell_id(self, inst):
        return self.ids.setdefault(inst.name, len(self.ids) + 1)

    def node_mode(self, inst, n, ctx):
        if ctx == "func":
            return "func"
        if inst.kind == KEYED:
            return self.keyed_node.get(id(n), "func")
        return self.direct.get((inst.key, id(n)))

    def formula_comment(self, inst, ind):
        c = inst.cell
        head = c.code_without_doc()
        if inst.bind:
            head += "\n[specialised: " + ", ".join(f"{p} = {v[1]}" for p, v in inst.bind.items()) + \
                    "; constant tests folded]"
        return cs_comment(head, ind)

    def block_for(self, inst, ctx, target, ind, declare=True):
        tr = Trans(self, inst, ctx, target)
        L = self.formula_comment(inst, ind)
        if declare:
            L.append(f"{ind}{CT[inst.type]} {target};")
        L.append(ind + "{")
        L += tr.body(inst.type, ind + "    ")
        L.append(ind + "}")
        return L

    # ------------------------------------------------------------------ shared pieces
    def book_class(self, ind="    "):
        L = [ind + "/// The inputs of a run: per-policy arrays (one row per policy of the book), tables, their",
             ind + "/// dimensions and data scalars. Generated from the data the formulas read.",
             ind + "public sealed class Book", ind + "{", ind + "    public readonly long N;"]
        for nm, ct, role, _ in self.data.fields():
            L.append(f"{ind}    public {'' if self.mutable_book else 'readonly '}{ct} {nm};" + ("   // per policy" if role == "policy" else ""))
        L.append(f"{ind}    public Book(Data d, long[] rows)")
        L.append(ind + "    {")
        L.append(ind + "        N = rows.Length;")
        for nm, ct, role, dn in self.data.fields():
            f = "F" if ct.startswith("double") else "I"
            if role == "scalar":
                L.append(f'{ind}        {nm} = d.Scalar{f}("{dn}");')
            elif role == "policy":
                L.append(f'{ind}        {nm} = d.Policy{f}("{dn}", rows);')
            elif role == "table":
                pp = ", true" if dn in self.data.ptables else ""
                L.append(f'{ind}        {nm} = d.Table{f}("{dn}", rows{pp});')
            else:
                pp = ", true" if dn in self.data.ptables else ""
                L.append(f'{ind}        {nm} = d.Dim("{dn}", {role[3:]}, rows{pp});')
        L += [ind + "    }", ind + "}"]
        return L

    def header(self, form):
        m = self.m
        return ["// ===== GENERATED by looptool from formulas.json: do not edit; edit the formulas and regenerate. =====",
                f"// model {m.cfg.get('name')}: {len(m.cells)} Cells; form: {form}.",
                "// Each Cell is one block below, its Python formula as the comment above it.",
                "using Pilot.Runtime;", "", f"namespace {self.namespace};", "",
                "public static class Gen", "{",
                f'    public const string Model = "{m.cfg.get("name")}";',
                f'    public const string Form = "{form}";',
                f"    public const int NQ = {len(m.quantities)};", ""]

    # ------------------------------------------------------------------ the loop form
    def loop(self):
        S = self.S
        L = self.header("loop")
        L += self.book_class() + [""]
        L += ["    /// State of one policy: its constants, the history rings of the Cells read at earlier months, its",
              "    /// error flags. One per thread, reused for every policy: no allocation in the run.",
              "    public sealed class State", "    {"]
        for k in S.const_order:
            i = S.insts[k]
            L.append(f"        public {CT[i.type]} k_{i.name};")
        for k in self.month_keys:
            if k in S.hist_depth:
                i = S.insts[k]
                L.append(f"        public readonly {CT[i.type]}[] h_{i.name} = new {CT[i.type]}"
                         f"[{ring_size(S.hist_depth[k])}];   // look-back {S.hist_depth[k]}")
        for k in S.func_needed:
            i = S.insts[k]
            if k in S.lazy and not i.generic:
                L.append(f"        public long lzt_{i.name} = -1; public {CT[i.type]} lzv_{i.name};   // month cache")
        L += ["        public int err, err_cell;", "        public long L;   // the policy's horizon"] + \
            (["        public long T0;   // the month loop's first month"] if self.start_cell else []) + ["@EXPORTED@", "    }", ""]
        fkeys = [k for k in S.month_order if k in S.func_needed] + \
            [k for k in S.func_needed if k not in S.month_order]
        for k in fkeys:
            i = S.insts[k]
            gp = "".join(f", long a_{p}" for p in i.generic)
            L.append(f"    // pure: {i.name} evaluated at any month t on demand"
                     + (f", for any {', '.join(i.generic)}" if i.generic else ""))
            L.append(f"    static {CT[i.type]} fn_{i.name}(Book B, long n, State s, long t{gp})")
            L.append("    {")
            L += self.block_for(i, "func", "v", "        ")
            L += ["        return v;", "    }", ""]
            if k in S.lazy and not i.generic:
                L += [f"    // {i.name} of month t, computed on its first read in that month (it can raise: evaluated only",
                      "    // where the model evaluates it)",
                      "    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]",
                      f"    static {CT[i.type]} lz_{i.name}(Book B, long n, State s, long t)", "    {",
                      f"        if (s.lzt_{i.name} != t) {{ s.lzv_{i.name} = fn_{i.name}(B, n, s, t); s.lzt_{i.name} = t; }}",
                      f"        return s.lzv_{i.name};", "    }", ""]
        for k in self._keyed_order():
            i = S.insts[k]
            ps = ", ".join(f"long k_{p}" for p in i.cell.params)
            L.append(f"    // keyed by {', '.join(i.cell.params)}: evaluated at its call site in month t")
            vis = "internal static" if self.m.cfg.get("export_functions") else "static"   # a driver calls some (DV01)
            L.append(f"    {vis} {CT[i.type]} kf_{i.name}(Book B, long n, State s, long t, {ps})")
            L.append("    {")
            L += self.block_for(i, "keyed", "v", "        ")
            L += ["        return v;", "    }", ""]
        L += ["    // ---- per-policy constants, in dependency order; returns the policy's horizon ----",
              "    static long PolInit(Book B, long n, State s)", "    {", "        const long t = 0;",
              "        s.err = 0; s.err_cell = 0;"] + \
            [f"        s.lzt_{S.insts[k].name} = -1;" for k in S.func_needed if k in S.lazy and not S.insts[k].generic]
        for k in S.const_order:
            i = S.insts[k]
            L += self.block_for(i, "init", f"s.k_{i.name}", "        ", declare=False)
        hz = S.insts[S.horizon]
        if self.start_cell:
            st = S.insts[(self.start_cell, ())]
            L.append(f"        s.T0 = {cast('s.k_' + st.name, st.type, I)};")
        L += [f"        return s.err != 0 ? 0 : {cast('s.k_' + hz.name, hz.type, I)};", "    }", ""]
        dl = {k: S.delay.get(k, 0) for k in self.month_keys}
        dmax = max(dl.values()) if dl else 0
        # the month in parts of at most PART Cells, each its own method: one method with several hundred locals
        # exceeds what the .NET JIT keeps in registers (it tracks 1,024 locals, its own temporaries included)
        PART = int(self.m.cfg.get("month_part_cells", 100))
        keys = list(self.month_keys)
        nparts = max(1, -(-len(keys) // PART))
        size = -(-len(keys) // nparts)
        parts = [keys[i:i + size] for i in range(0, len(keys), size)]
        self.chunk_of = {k: pi for pi, ks in enumerate(parts) for k in ks}
        roots_at = {}
        for q, qn in enumerate(self.m.quantities):
            roots_at.setdefault(S.roots[qn], []).append(q)
        self.exported = set()
        if nparts > 1:
            for k, rs in S.refs.items():
                for r in rs:
                    if r.mode == "cur" and k in self.chunk_of and r.callee in self.chunk_of and \
                            self.chunk_of[k] != self.chunk_of[r.callee]:
                        self.exported.add(r.callee)
        tv = "t0" if dmax else "t"
        L += ["    // ---- one " + ("iteration t0 of the month loop" if dmax else "month") + ": every Cell of the month "
              "assigned once, in dependency order" + (f", in {nparts} parts" if nparts > 1 else "") + " ----"]
        if dmax:
            L += ["    // each Cell for its own month t = t0 - (its delay): a Cell that reads a later month of another is",
                  "    // computed that many months behind it (delays: " +
                  ", ".join(f"{S.insts[k].name} {d}" for k, d in dl.items() if d) + ")"]
        if nparts > 1:
            L += [f"    static void Month(Book B, long n, State s, long {tv}, double[] o)", "    {"]
            L += [f"        Month{pi}(B, n, s, {tv}, o);" for pi in range(nparts)]
            L += ["    }", ""]
        for pi, ks in enumerate(parts):
            self.cur_part = pi
            nm = f"Month{pi}" if nparts > 1 else "Month"
            L += [f"    static void {nm}(Book B, long n, State s, long {tv}, double[] o)", "    {"]
            for k in ks:
                i = S.insts[k]
                tgt = f"c_{i.name}"
                if not dmax:
                    L += self.block_for(i, "month", tgt, "        ")
                    if k in S.hist_depth:
                        L.append(f"        s.h_{i.name}[{'(t - s.T0)' if self.start_cell else 't'} & {ring_size(S.hist_depth[k]) - 1}] = {tgt};")
                else:
                    tr = Trans(self, i, "month", tgt)
                    L += self.formula_comment(i, "        ")
                    L.append(f"        {CT[i.type]} {tgt} = {ZERO[i.type]};")
                    L.append("        {")
                    L.append(f"            long t = t0{f' - {dl[k]}' if dl[k] else ''};" +
                             (f"   // delayed {dl[k]} months" if dl[k] else ""))
                    L += ["            if (t >= 0 && t < s.L)", "            {"]
                    L += tr.body(i.type, "                ")
                    if k in S.hist_depth:
                        L.append(f"                s.h_{i.name}[t & {ring_size(S.hist_depth[k]) - 1}] = {tgt};")
                    L += ["            }", "        }"]
                if k in self.exported:
                    L.append(f"        s.c_{i.name} = {tgt};   // read by a later part")
                for q in roots_at.get(k, []):
                    L.append(f"        o[{q}] = {cast(tgt, i.type, F)};   // {self.m.quantities[q]}"
                             + (f", month t0 - {dl[k]}" if dl[k] else ""))
            L += ["    }", ""]
        for k in self._keyed_order():
            i = S.insts[k]
            if i.name in self.m.cfg.get("export_functions", []):
                ps = ", ".join(f"long k_{p}" for p in i.cell.params)
                L += [f"    /// {i.name} for a driver (single-threaded use)",
                      f"    public static {CT[i.type]} Fn_{i.name}(Book B, {ps})",
                      "    {", "        var s = new State();",
                      f"        return kf_{i.name}(B, 0, s, 0, {', '.join('k_' + p for p in i.cell.params)});", "    }", ""]
        qd = [dl.get(S.roots[qn], 0) for qn in self.m.quantities]
        L += ["    /// The driver's interface (the same in both forms): one Worker per thread.",
              f"    public static readonly int[] QDelay = {{ {', '.join(map(str, qd))} }};",
              "    public sealed class Worker", "    {",
              "        readonly Book B; readonly State s = new State(); readonly double[] o = new double[NQ];",
              "        public Worker(Book b, int T) { B = b; }",
              "        public long Horizon(long n) { long L = PolInit(B, n, s); return s.err != 0 ? -1 : L; }",
              "        /// totals[q * T + t] += result; perpol (or null) [n - n0][q][t]; errinfo: count, OR of flags,"
              " first policy, its Cell",
              "        public void Run(long n0, long n1, int T, double[] totals, double[] perpol, long[] errinfo)",
              "        {",
              "            for (long n = n0; n < n1; ++n)", "            {",
              "                long L = PolInit(B, n, s);",
              "                if (L > T) { s.err |= Py.ERR_HORIZON; L = T; }",
              "                s.L = L;" if dmax else None,
              "                long pp = (n - n0) * NQ * T;",
              f"                for (long t = {'s.T0' if self.start_cell else '0'}; t < L{f' + {dmax}' if dmax else ''}; ++t)", "                {",
              "                    Month(B, n, s, t, o);"]
        if dmax == 0:
            L += ["                    for (int q = 0; q < NQ; ++q) totals[q * T + t] += o[q];",
                  "                    if (perpol != null) for (int q = 0; q < NQ; ++q) perpol[pp + q * T + t] = o[q];"]
        else:
            L += ["                    for (int q = 0; q < NQ; ++q)", "                    {",
                  "                        long tq = t - QDelay[q];",
                  "                        if (tq < 0 || tq >= L) continue;",
                  "                        totals[q * T + tq] += o[q];",
                  "                        if (perpol != null) perpol[pp + q * T + tq] = o[q];", "                    }"]
        L += ["                }",
              "                if (s.err != 0) { errinfo[0]++; errinfo[1] |= s.err; if (errinfo[2] < 0) "
              "{ errinfo[2] = n; errinfo[3] = s.err_cell; } }",
              "            }", "        }", "    }", "}"]
        exp = [f"        public {CT[S.insts[k].type]} c_{S.insts[k].name};   // read by a later part of the month"
               for k in self.month_keys if k in self.exported]
        L = [x for l in L for x in ((exp if l == "@EXPORTED@" else [l]) if l is not None else [])]
        return "\n".join(L) + "\n"

    def _keyed_order(self):
        S = self.S
        ks = list(S.keyed)
        deps = {k: {r.callee for r in S.refs[k] if S.insts[r.callee].kind == KEYED} for k in ks}
        out, done = [], set()

        def visit(k):
            if k in done: return
            done.add(k)
            for d in deps.get(k, ()):
                visit(d)
            out.append(k)
        for k in ks: visit(k)
        return out

    # ------------------------------------------------------------------ the recursive form
    def recursive(self, kcap_lo=-256, kcap_n=1024):
        """One method per Cell (the original formula), each value cached in a dense array with a stamp check."""
        m, S = self.m, self.S
        refs = m.refs if m.cfg.get("fold_references", True) else {}
        gen = {}
        for nm, c in m.cells.items():
            gen[(nm, ())] = Instance((nm, ()), c, nm, {}, fold_cell(c, refs, {}))
        reach, stack = set(), [m.calls[q][0] for q in m.quantities] + [m.horizon_cell] + \
            ([m.cfg["start_cell"]] if m.cfg.get("start_cell") else [])
        while stack:
            x = stack.pop()
            if x in reach: continue
            reach.add(x)
            for n in ast.walk(gen[(x, ())].fdef):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in m.cells:
                    n._inst = (n.func.id, ())
                    stack.append(n.func.id)
        gen = {k: v for k, v in gen.items() if k[0] in reach}
        ti = TypeInfer(m, gen)
        for it in range(52):
            changed = False
            ti.changed = False
            for inst in gen.values():
                env = {}
                if inst.kind == KEYED:
                    pts = ti.key_param_types.get(inst.cell.name) or [I] * len(inst.cell.params)
                    env = {p: t for p, t in zip(inst.cell.params, pts)}
                    inst.param_types = pts
                elif inst.kind == TIME:
                    env = {p: I for p in inst.cell.params}
                rets = []
                ti.block(inst.fdef.body, env, inst, rets)
                inst.locals = {k: v for k, v in env.items() if k not in inst.cell.params}
                r = None
                for t in rets:
                    if t is not None: r = join(r, t)
                if r != inst.type:
                    inst.type = r; changed = True
            if not changed and not ti.changed: break
        for inst in gen.values():
            if inst.type is None: inst.type = F
            for k, v in list(inst.locals.items()):
                if v is None: inst.locals[k] = F
        self.rec_types = {k[0]: v.type for k, v in gen.items()}
        extra_n = {}
        for k, inst in S.insts.items():
            nm = inst.cell.name
            if inst.kind == TIME and len(inst.cell.params) > 1:
                cur = extra_n.get(nm, [0] * len(k[1]))
                extra_n[nm] = [a if not isinstance(v, int) else max(a, int(v) + 1) for a, v in zip(cur, k[1])]
        for nm, lims in m.cfg.get("extra_arg_ranges", {}).items():   # declared, where the calls are not constant
            extra_n[nm] = lims
        order = [nm for nm in m.order if (nm, ()) in gen]
        L = self.header("recursive")
        L += self.book_class() + [""]
        L += ["    /// The caches of one thread: a value and a stamp per (Cell, arguments); a stamp equal to the",
              "    /// policy's generation means cached. Allocated once per thread.",
              "    public sealed class Ctx", "    {",
              "        public Book B; public long n; public int gen, err, err_cell; public readonly long tcap;"]
        sizes = {}
        for nm in order:
            c = m.cells[nm]
            if c.kind == CONST: sizes[nm] = "1"
            elif c.kind == KEYED: sizes[nm] = str(kcap_n ** len(c.params)) if len(c.params) <= 2 else "1"
            else:
                prod = 1
                for x in extra_n.get(nm, []): prod *= x
                sizes[nm] = f"tcap * {prod}"
            ty = CT[self.rec_types[nm]]
            L.append(f"        public readonly int[] st_{nm}; public readonly {ty}[] v_{nm};")
        L.append("        public Ctx(long tcap)")
        L.append("        {")
        L.append("            this.tcap = tcap;")
        for nm in order:
            ty = CT[self.rec_types[nm]]
            L.append(f"            st_{nm} = new int[{sizes[nm]}]; v_{nm} = new {ty}[{sizes[nm]}];")
        L += ["        }", "    }", ""]

        def params(nm):
            c = m.cells[nm]
            if c.kind == KEYED:
                return [f"k_{p}" for p in c.params]
            return [("t" if j == 0 and c.kind == TIME else f"a_{p}") for j, p in enumerate(c.params)]
        for nm in order:
            gi = gen[(nm, ())]
            c = m.cells[nm]
            ty = CT[self.rec_types[nm]]
            ps = params(nm)
            sig = ", ".join(["Ctx c"] + [f"long {p}" for p in ps])
            args = ", ".join(["c"] + ps)
            tr = Trans(self, gi, "rec", "v")
            L += cs_comment(c.code_without_doc(), "    ")
            L += [f"    static {ty} rb_{nm}({sig})", "    {", f"        {ty} v;", "        {"]
            L += tr.body(gi.type, "            ")
            L += ["        }", "        return v;", "    }"]
            L += [f"    static {ty} r_{nm}({sig})", "    {"]
            if c.kind == CONST:
                L.append("        long ix = 0;")
            elif c.kind == KEYED and len(ps) > 2:     # three or more keys: no dense cache, computed at each call
                L.append(f"        return rb_{nm}({args});")
                L += ["    }", ""]
                continue
            elif c.kind == KEYED:
                L.append("        long ix = 0, w = 1;")
                for p in ps:
                    L.append(f"        if ({p} < {kcap_lo} || {p} >= {kcap_lo + kcap_n}) return rb_{nm}({args});")
                    L.append(f"        ix += ({p} - ({kcap_lo})) * w; w *= {kcap_n};")
            else:
                L.append(f"        if (t < 0 || t >= c.tcap) return rb_{nm}({args});")
                L.append("        long ix = t;")
                for j, p in enumerate(ps[1:]):
                    nmax = extra_n[nm][j]
                    L.append(f"        if ({p} < 0 || {p} >= {nmax}) return rb_{nm}({args});")
                    L.append(f"        ix = ix * {nmax} + {p};")
            L += [f"        if (c.st_{nm}[ix] == c.gen) return c.v_{nm}[ix];",
                  f"        {ty} v = rb_{nm}({args});",
                  f"        c.st_{nm}[ix] = c.gen; c.v_{nm}[ix] = v;", "        return v;", "    }", ""]
        for nm in self.m.cfg.get("export_functions", []):
            if (nm, ()) not in gen: continue
            c = m.cells[nm]
            ps = ", ".join(f"long k_{p}" for p in c.params)
            L += [f"    static Ctx fc_{nm};", f"    /// {nm} for a driver (single-threaded use)",
                  f"    public static {CT[self.rec_types[nm]]} Fn_{nm}(Book B, {ps})", "    {",
                  f"        fc_{nm} ??= new Ctx(1); fc_{nm}.B = B; fc_{nm}.gen++; fc_{nm}.err = 0;",
                  f"        return r_{nm}(fc_{nm}, {', '.join('k_' + p for p in c.params)});", "    }", ""]
        L += ["    static void RecMonth(Ctx c, long t, double[] o)", "    {"]
        for q, qn in enumerate(m.quantities):
            call = m.calls[qn]
            extra = "".join(f", {int(m.refs[e] if isinstance(e, str) else e)}L" for e in call[1:])
            L.append(f"        o[{q}] = {cast(f'r_{call[0]}(c, t{extra})', self.rec_types[call[0]], F)};   // {qn}")
        L += ["    }", ""]
        hz = m.horizon_cell
        L += ["    /// The driver's interface (the same in both forms): one Worker per thread.",
              "    public sealed class Worker", "    {",
              "        readonly Ctx c; readonly double[] o = new double[NQ];",
              "        public Worker(Book b, int T) { c = new Ctx(T); c.B = b; }",
              f"        public long Horizon(long n) {{ c.gen++; c.n = n; c.err = 0; long L = {cast(f'r_{hz}(c)', self.rec_types[hz], I)};"
              " return c.err != 0 ? -1 : L; }",
              "        public void Run(long n0, long n1, int T, double[] totals, double[] perpol, long[] errinfo)",
              "        {",
              "            for (long n = n0; n < n1; ++n)", "            {",
              "                c.gen++; c.n = n; c.err = 0; c.err_cell = 0;",
              f"                long L = {cast(f'r_{hz}(c)', self.rec_types[hz], I)};",
              "                if (c.err != 0) L = 0;",
              "                if (L > T) { c.err |= Py.ERR_HORIZON; L = T; }",
              "                long pp = (n - n0) * NQ * T;",
              (f"                long T0 = {cast(f'r_{m.cfg['start_cell']}(c)', self.rec_types[m.cfg['start_cell']], I)};"
               if m.cfg.get("start_cell") else "                const long T0 = 0;"),
              "                for (long t = T0; t < L; ++t)", "                {",
              "                    RecMonth(c, t, o);",
              "                    for (int q = 0; q < NQ; ++q) totals[q * T + t] += o[q];",
              "                    if (perpol != null) for (int q = 0; q < NQ; ++q) perpol[pp + q * T + t] = o[q];",
              "                }",
              "                if (c.err != 0) { errinfo[0]++; errinfo[1] |= c.err; if (errinfo[2] < 0) "
              "{ errinfo[2] = n; errinfo[3] = c.err_cell; } }",
              "            }", "        }", "    }", "}"]
        return "\n".join(L) + "\n"

    def stats(self):
        return {"cells": len(self.m.cells), "instances": len(self.S.insts),
                "constants_per_policy": len(self.S.const_order), "assignments_per_month": len(self.month_keys),
                "pure_functions": len(self.S.func_needed), "keyed_functions": len(self.S.keyed)}
