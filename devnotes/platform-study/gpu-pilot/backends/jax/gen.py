"""Generator: schedule/<model>.json -> a Python module of JAX code (one function per body), for one precision.

    python3 gen.py MODEL PREC OUT.py

Reads only the schedule (BACKEND-SPEC). Every body (constant, month cell, pure function, keyed function) becomes
one Python function `def NAME(X, t, *params) -> (value, events)` over arrays of policies:
- statements become straight-line code; an `if` computes both branches under path masks, a `let` or `return`
  under a path mask merges with `where`;
- expression nodes become one temporary each (SSA), in the precision of the build (f64, f32 or the node's "p" in
  mixed); conversions are explicit, literals are typed constants of the module;
- a node that can set a flag records an event (condition, bit, cell id) under its path mask; the caller applies
  the events under its own mask (so an untaken branch sets no flag);
- calls are memoised at trace time (rt.Ctx.call), so a cached pure function is traced once per month.
The driver (jaxrun.py) runs the constants, then lax.scan over the months, calling the cell functions in order.
"""
import json, keyword, os, sys

FLAG = {"INDEX": 1, "DIV0": 2, "POW": 4, "RAISE": 8, "HIST": 16, "HORIZON": 32, "ROUND": 64}


class Gen:
    def __init__(self, S, prec):
        assert prec in ("f64", "f32", "mixed")
        if S.get("levels"):
            raise NotImplementedError("nested levels (stage 2) are not generated yet")
        self.S, self.prec = S, prec
        self.double = set(S.get("precision", {}).get("double", []))
        self.out = []
        self.lits = {}
        self.ring = {c["name"]: (c["ring_depth"], c["ring_size"]) for c in S["month"]["cells"] if "ring_depth" in c}
        self.fields = {f["name"]: f for f in S["inputs"]["fields"]}
        self.pure = {f["name"]: f for f in S["pure_functions"]}
        self.keyed = {f["name"]: f for f in S["keyed_functions"]}
        self.ntmp = 0

    # ---- precision ---------------------------------------------------------------------------------------
    def fp(self, n):
        if n["type"] != "f64": return None
        if self.prec == "f64": return 64
        if self.prec == "f32": return 32
        return 64 if n.get("p") == "d" else 32

    def var_fp(self, name, ty):
        if ty != "f64": return None
        if self.prec == "f64" or (self.prec == "mixed" and name in self.double): return 64
        return 32

    @staticmethod
    def fdt(fp):
        return "F64" if fp == 64 else "F32"

    def dtype_of(self, ty, fp):
        return {"i64": "I64", "bool": "BOOL"}.get(ty) or self.fdt(fp)

    # ---- literals ----------------------------------------------------------------------------------------
    def lit(self, ty, v, fp=None):
        if ty == "f64":
            if isinstance(v, str):
                v = {"nan": "float('nan')", "inf": "float('inf')", "-inf": "float('-inf')"}[v]
            else:
                v = repr(float(v))
            src = f"np.float{fp}({v})"
        elif ty == "i64":
            src = f"np.int64({int(v)})"
        else:
            src = f"np.bool_({bool(v)})"
        nm = self.lits.get(src)
        if nm is None:
            nm = self.lits[src] = f"_L{len(self.lits)}"
        return nm

    def zero(self, ty, fp):
        return self.lit(ty, 0 if ty != "bool" else False, fp)

    # ---- emission ----------------------------------------------------------------------------------------
    def emit(self, line):
        self.out.append("    " * self.ind + line)

    def tmp(self, code):
        self.ntmp += 1
        nm = f"_{self.ntmp}"
        self.emit(f"{nm} = {code}")
        return nm

    def event(self, pc, cond, flag, cell=0):
        c = cond if pc is None else (pc if cond is None else self.tmp(f"{pc} & {cond}"))
        self.emit(f"EV.append(({c}, {FLAG[flag]}, {cell}))")

    def conv(self, code, have, want):
        if have is None or want is None or have == want:
            return code
        return self.tmp(f"cvt({code}, {self.fdt(want)})")

    def C(self, n, want, pc):
        code, have = self.ex(n, pc)
        return self.conv(code, have, want)

    @staticmethod
    def var(prefix, name):
        return prefix + name

    # ---- bodies ------------------------------------------------------------------------------------------
    def body(self, fn, fname, kind):
        """kind: const | cell | pure | keyed. Signature (X, t, *params)."""
        self.ntmp = 0
        self.kind = kind
        self.bfp = self.fp(fn)
        # a body's floating locals have the body's precision, also in a body of type i64 or bool
        self.lfp = 64 if self.prec == "f64" else 32 if self.prec == "f32" else (64 if fn.get("p") == "d" else 32)
        params = fn.get("params", [])
        if kind == "pure":
            params = params[1:]
        self.ind = 0
        args = "".join(f", a_{p}" for p in params)
        self.emit(f"def {fname}(X, t{args}):")
        self.ind = 1
        self.emit(f"# {fn['name']}: {fn['type']}" + (f", delay {fn['delay']}" if 'delay' in fn else ""))
        self.emit("EV = []")
        self.ltype = {}
        for l in fn["locals"]:
            self.ltype[l["name"]] = l["type"]
            self.emit(f"l_{l['name']} = {self.zero(l['type'], self.lfp)}")
        self.lets, self.reads = {}, {}
        self.count(fn["stmts"], self.lets, self.reads)
        self.ret_ty = fn["type"]
        self.emit(f"ret = {self.zero(fn['type'], self.bfp)}")
        self.stmts(fn["stmts"], None)
        self.emit("return ret, EV")
        self.ind = 0
        self.emit("")

    @staticmethod
    def count(L, lets, reads):
        """Number of lets and of reads of each local in a statement list (recursively)."""
        def walk(n):
            if isinstance(n, dict):
                if n.get("op") == "local":
                    reads[n["name"]] = reads.get(n["name"], 0) + 1
                if n.get("s") == "let":
                    lets[n["name"]] = lets.get(n["name"], 0) + 1
                for v in n.values():
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)
        walk(L)

    def plain_let(self, L, i):
        """A let that needs no merge with the local's earlier value: the local's only let, and every read of it
        follows in the same statement list (so every read is on a path where the let ran)."""
        nm = L[i]["name"]
        if self.lets.get(nm, 0) != 1:
            return False
        after = {}
        self.count(L[i + 1:], {}, after)
        return after.get(nm, 0) == self.reads.get(nm, 0)

    def stmts(self, L, pc):
        """Emit a statement list under path mask pc (None = always). Returns True if every path terminates."""
        for si, s in enumerate(L):
            k = s["s"]
            if k == "let":
                x = self.C(s["x"], self.lfp, pc)
                nm = f"l_{s['name']}"
                plain = pc is None or self.plain_let(L, si)
                self.emit(f"{nm} = {x}" if plain else f"{nm} = where({pc}, {x}, {nm})")
            elif k == "set_param":
                x, _ = self.ex(s["x"], pc)
                nm = f"a_{s['name']}"
                self.emit(f"{nm} = {x}" if pc is None else f"{nm} = where({pc}, {x}, {nm})")
            elif k == "if":
                c, _ = self.ex(s["c"], pc)
                pt = c if pc is None else self.tmp(f"{pc} & {c}")
                pe = self.tmp(f"~{c}") if pc is None else self.tmp(f"{pc} & ~{c}")
                tt = self.stmts(s["then"], pt)
                te = self.stmts(s["else"], pe)
                if tt and te:
                    return True
                if tt:
                    pc = pe
                elif te:
                    pc = pt
            elif k == "return":
                x = self.C(s["x"], self.bfp, pc)
                self.emit(f"ret = {x}" if pc is None else f"ret = where({pc}, {x}, ret)")
                return True
            elif k == "raise":
                self.event(pc, None, "RAISE", s["cell_id"])
                # the body's value on this path is zero: ret already holds zero for every path not yet returned
                if pc is not None:
                    self.emit(f"ret = where({pc}, {self.zero(self.ret_ty, self.bfp)}, ret)")
                else:
                    self.emit(f"ret = {self.zero(self.ret_ty, self.bfp)}")
                return True
            else:
                raise ValueError(f"statement {k}")
        return False

    # ---- expressions -------------------------------------------------------------------------------------
    def ex(self, n, pc):
        """(code, fp) of node n, emitting temporaries; flag events under pc."""
        op, ty = n["op"], n["type"]
        P = self.fp(n)

        def F(key, p=pc):
            return self.C(n[key], P, p)

        if op == "const":
            return self.lit(ty, n["value"], P), P
        if op == "local":
            return f"l_{n['name']}", P
        if op == "param":
            return f"a_{n['name']}", None
        if op == "month":
            return "t", None
        if op == "cast":
            x, xf = self.ex(n["x"], pc)
            frm = n["x"]["type"]
            if ty == "f64": return self.tmp(f"cvt({x}, {self.fdt(P)})"), P
            if ty == "i64":
                if frm == "f64": return self.tmp(f"f2i({x})"), None
                return self.tmp(f"cvt({x}, I64)"), None
            raise ValueError("cast to bool")
        if op in ("add", "sub", "mul", "div"):
            a, b = (F("a"), F("b")) if P else (self.ex(n["a"], pc)[0], self.ex(n["b"], pc)[0])
            o = {"add": "+", "sub": "-", "mul": "*", "div": "/"}[op]
            return self.tmp(f"{a} {o} {b}"), P
        if op == "div_checked":
            a, b = F("a"), F("b")
            r = self.tmp(f"div_checked({a}, {b}, {self.zero('f64', P)})")
            self.event(pc, f"{r}[1]", "DIV0")
            return self.tmp(f"{r}[0]"), P
        if op in ("floordiv", "mod"):
            a, b = (F("a"), F("b")) if P else (self.ex(n["a"], pc)[0], self.ex(n["b"], pc)[0])
            r = self.tmp(f"{op}({a}, {b}, {self.zero(ty, P)})")
            self.event(pc, f"{r}[1]", "DIV0")
            return self.tmp(f"{r}[0]"), P
        if op == "pow":
            if ty == "f64":
                a, b = F("a"), F("b")
                r = self.tmp(f"powf({a}, {b})")
            else:
                a, b = self.ex(n["a"], pc)[0], self.ex(n["b"], pc)[0]
                if n["b"]["op"] == "const" and int(n["b"]["value"]) >= 0:
                    return self.tmp(f"lax.integer_pow({a}, {int(n['b']['value'])})"), None
                r = self.tmp(f"ipow({a}, {b})")
            self.event(pc, f"{r}[1]", "POW")
            return self.tmp(f"{r}[0]"), P
        if op == "neg":
            x = F("x") if P else self.ex(n["x"], pc)[0]
            return self.tmp(f"-{x}"), P
        if op == "not":
            x, _ = self.ex(n["x"], pc)
            return self.tmp(f"~{x}"), None
        if op in ("and", "or"):
            acc = None
            p = pc
            for a in n["args"]:
                x, _ = self.ex(a, p)
                acc = x if acc is None else self.tmp(f"{acc} {'&' if op == 'and' else '|'} {x}")
                # the next argument is evaluated only where this prefix did not decide the result
                guard = acc if op == "and" else self.tmp(f"~{acc}")
                p = guard if pc is None else self.tmp(f"{pc} & {guard}")
            return acc, None
        if op in ("eq", "ne", "lt", "le", "gt", "ge"):
            fa, fb = self.fp(n["a"]), self.fp(n["b"])
            w = max(fa, fb) if fa and fb else None
            a, b = self.C(n["a"], w, pc), self.C(n["b"], w, pc)
            o = {"eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}[op]
            return self.tmp(f"{a} {o} {b}"), None
        if op == "select":
            c, _ = self.ex(n["c"], pc)
            pa = c if pc is None else self.tmp(f"{pc} & {c}")
            pb = self.tmp(f"~{c}") if pc is None else self.tmp(f"{pc} & ~{c}")
            if P:
                a, b = F("a", pa), F("b", pb)
            else:
                a, b = self.ex(n["a"], pa)[0], self.ex(n["b"], pb)[0]
            return self.tmp(f"where({c}, {a}, {b})"), P
        if op in ("max", "min"):
            a, b = (F("a"), F("b")) if P else (self.ex(n["a"], pc)[0], self.ex(n["b"], pc)[0])
            o = ">" if op == "max" else "<"
            return self.tmp(f"where({b} {o} {a}, {b}, {a})"), P
        if op == "abs":
            x = F("x") if P else self.ex(n["x"], pc)[0]
            return self.tmp(f"jnp.abs({x})"), P
        if op == "round_n":
            x = self.C(n["x"], 64, pc)
            k, _ = self.ex(n["n"], pc)
            r = self.tmp(f"round_n({x}, {k})")
            self.event(pc, f"{r}[1]", "ROUND")
            return self.conv(self.tmp(f"{r}[0]"), 64, P), P
        if op == "round_i":
            x = self.C(n["x"], 64, pc)
            r = self.tmp(f"round_i({x})")
            self.event(pc, f"{r}[1]", "ROUND")
            return self.tmp(f"{r}[0]"), None
        if op == "data_scalar":
            f = self.fields[n["name"]]
            return self.lit(f["dtype"], f["value"], self.var_fp(n["name"], f["dtype"])), \
                self.var_fp(n["name"], f["dtype"])
        if op == "data_policy":
            f = self.fields[n["name"]]
            return f"X.D['{n['name']}']", self.var_fp(n["name"], f["dtype"])
        if op == "data_table":
            nm = n["name"]
            f = self.fields[nm]
            shape, pp = f["shape"], n["per_policy"]
            dims = shape[1:] if pp else shape
            off, stride = None, 1
            for d, ie in enumerate(n["idx"]):
                i, _ = self.ex(ie, pc)
                r = self.tmp(f"ix({i}, {dims[d]})")
                self.event(pc, f"{r}[1]", "INDEX")
                term = f"{r}[0]" if stride == 1 else f"{r}[0] * {stride}"
                off = self.tmp(term) if off is None else self.tmp(f"{off} + {term}")
                stride *= dims[d]
            if off is None:
                off = self.lit("i64", 0)
            g = "gather_pp" if pp else "gather"
            return self.tmp(f"{g}(X.D['{nm}'], {off})"), self.var_fp(nm, f["dtype"])
        if op == "const_ref":
            return f"X.K['{n['name']}']", P
        if op == "cur":
            return f"X.CUR['{n['name']}']", P
        if op == "hist":
            nm, sh = n["name"], n["shift"]
            D, size = self.ring[nm]
            m, _ = self.ex(n["t"], pc)
            lat = "t" if sh == 0 else self.tmp(f"t + {self.lit('i64', sh)}")
            bad = self.tmp(f"({m} < 0) | ({m} > {lat}) | ({lat} - {m} > {D})")
            self.event(pc, bad, "HIST")
            slot = self.tmp(f"where({bad}, 0, {m} & {size - 1})")
            return self.tmp(f"ring_read(X.R['{nm}'], {slot})"), P
        if op in ("call_pure", "call_keyed"):
            nm = n["name"]
            if op == "call_pure":
                tt, _ = self.ex(n["t"], pc)
                fn = f"P_{nm}"
            else:
                tt, fn = "t", f"K_{nm}"
            args = [self.ex(a, pc)[0] for a in n["args"]]
            r = self.tmp(f"X.call({fn}, {tt}, ({''.join(a + ', ' for a in args)}))")
            self.emit(f"EV.extend(under({pc}, {r}[1]))")
            return self.tmp(f"{r}[0]"), P
        raise ValueError(f"node {op}")

    # ---- module ------------------------------------------------------------------------------------------
    def module(self):
        S = self.S
        for c in S["constants"]:
            self.body(c, f"KC_{c['name']}", "const")
        for f in S["keyed_functions"]:
            self.body(f, f"K_{f['name']}", "keyed")
        for f in S["pure_functions"]:
            self.body(f, f"P_{f['name']}", "pure")
        for c in S["month"]["cells"]:
            self.body(c, f"C_{c['name']}", "cell")
        body = self.out
        hdr = [f'"""Generated by backends/jax/gen.py from schedule/{S["model"]}.json, precision {self.prec}.',
               'Do not edit: regenerate."""',
               "import numpy as np", "import jax.numpy as jnp", "from jax import lax",
               "from rt import *", "", f"MODEL = {S['model']!r}", f"PREC = {self.prec!r}"]
        for src, nm in self.lits.items():
            hdr.append(f"{nm} = {src}")
        tables = ["", "CONSTANTS = ["]
        for c in S["constants"]:
            tables.append(f"    ({c['name']!r}, KC_{c['name']}),")
        tables.append("]")
        tables.append("CELLS = [   # name, delay, function, ring size (0: none), type, dtype")
        for c in S["month"]["cells"]:
            fp = self.fp(c)
            tables.append(f"    ({c['name']!r}, {c['delay']}, C_{c['name']}, {c.get('ring_size', 0)}, "
                          f"{c['type']!r}, {self.dtype_of(c['type'], fp)}),")
        tables.append("]")
        dt = {}
        for f in S["inputs"]["fields"]:
            dt[f["name"]] = "i64" if f["dtype"] == "i64" else ("f64" if self.var_fp(f["name"], "f64") == 64 else "f32")
        tables.append(f"FIELD_DTYPES = {dt!r}")
        tables.append(f"HORIZON = ({S['horizon']['constant']!r}, {S['horizon']['type']!r})")
        tables.append(f"DMAX = {S['month']['max_delay']}")
        tables.append(f"T = {S['inputs']['T']}")
        tables.append(f"QUANTITIES = {[(q['name'], q['cell'], q['delay']) for q in S['quantities']]!r}")
        return "\n".join(hdr + [""] + body + tables) + "\n"


def generate(sched_path, prec, out_path):
    S = json.load(open(sched_path))
    g = Gen(S, prec)
    src = g.module()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w") as f:
        f.write(src)
    return src.count("\n")


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    m, p, o = sys.argv[1:4]
    print(generate(os.path.join(here, "..", "schedule", f"{m}.json"), p, o))
