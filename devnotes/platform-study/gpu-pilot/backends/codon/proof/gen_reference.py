"""Codon back end: generate code from a neutral schedule (backends/schedule/<model>.json) only.

    python3 gen.py SCHEDULE.json PREC LANG OUT_FILE      PREC: f64|f32|mixed   LANG: codon|cuda

codon: the CPU loop form, Codon source (a module the hand-written driver loop.codon imports):
       State class (constants, current month cells, rings, caches, error flags), one function per constant,
       month cell, pure and keyed function, run_policy(), load_data().
cuda:  the GPU form's model text (model.cuh) for the hand-written CUDA driver kernel.cuh / CPU shim shim.cpp:
       struct State, struct Book, PolInit(), Month().
Both follow BACKEND-SPEC sections 2a, 4 to 8 and reference/interp.py, node by node. No Python formula is read
(only each node's op/type/p); no model knowledge. This generator runs at build time only.
"""
import json
import math
import os
import sys

ERR = {"INDEX": 1, "DIV0": 2, "POW": 4, "RAISE": 8, "HIST": 16, "HORIZON": 32, "ROUND": 64}


def annotate_mixed(S, here, double=None):
    """mixed builds need each floating node's "p" (the exporter sets it); if a schedule lacks it, or a double set
    replaces the schedule's (PILOT_DOUBLE, for the search), use the reference's own annotate()
    (backends/reference/precision.py), never our own rules."""
    sys.path.insert(0, os.path.join(here, "..", "reference"))
    from precision import annotate      # noqa
    annotate(S, double)


class Gen:
    def __init__(self, S, prec, lang):
        self.S, self.prec, self.lang = S, prec, lang
        self.double = set(S.get("precision", {}).get("double", []))
        self.fields = {f["name"]: f for f in S["inputs"]["fields"]}
        self.pure = {f["name"]: f for f in S["pure_functions"]}
        self.keyed = {f["name"]: f for f in S["keyed_functions"]}
        self.ring = {c["name"]: (c["ring_depth"], c["ring_size"]) for c in S["month"]["cells"] if "ring_depth" in c}
        self.consts = {c["name"]: c for c in S["constants"]}
        self.cells = {c["name"]: c for c in S["month"]["cells"]}
        self.P = S["inputs"]["points"]
        self.T = S["inputs"]["T"]
        # nested levels (BACKEND-SPEC section 10): the month loop's start constant; item parameters and imports are
        # state fields set by the driver per item, not data arrays
        self.start = (S["month"].get("start") or {}).get("constant")
        self.imports = [f for f in S["inputs"]["fields"] if f["role"] == "import"]
        self.params = [f for f in S["inputs"]["fields"] if f["role"] == "item_param"]
        self.ns = None          # CUDA: a namespace and macro prefix for one level of a nested model
        self.level = None       # a nested level's description (levels[i]) and its parent schedule
        self.parent = None

    # ---------------------------------------------------------------- precision (as interp.py)
    def fp(self, n):
        if n["type"] != "f64":
            return None
        if self.prec == "f64":
            return 64
        if self.prec == "f32":
            return 32
        return 64 if n.get("p") == "d" else 32

    def vfp(self, name):
        """a data field's precision (a declared double in mixed is binary64)"""
        if self.prec == "f64" or (self.prec == "mixed" and name in self.double):
            return 64
        return 32

    def tname(self, ty, fp):
        if self.lang == "codon":
            return {"i64": "int", "bool": "bool"}.get(ty) or ("float" if fp == 64 else "float32")
        return {"i64": "i64", "bool": "bool"}.get(ty) or ("double" if fp == 64 else "float")

    def ftype(self, fp):
        return self.tname("f64", fp)

    def conv(self, s, fp):
        return f"{self.ftype(fp)}({s})" if self.lang == "codon" else f"(({self.ftype(fp)})({s}))"

    def zero(self, ty, fp):
        if ty == "i64":
            return "0"
        if ty == "bool":
            return "False" if self.lang == "codon" else "false"
        return self.flit(0.0, fp)

    def flit(self, v, fp):
        if isinstance(v, str):
            v = {"nan": math.nan, "inf": math.inf, "-inf": -math.inf}[v]
        v = float(v)
        if self.lang == "codon":
            if v != v:
                s = "float('nan')"
            elif math.isinf(v):
                s = "float('inf')" if v > 0 else "(-float('inf'))"
            else:
                s = repr(v)
            return s if fp == 64 else f"float32({s})"
        if v != v:
            s = "__longlong_as_double(0x7ff8000000000000LL)"
        elif math.isinf(v):
            s = ("__longlong_as_double(0x7ff0000000000000LL)" if v > 0
                 else "__longlong_as_double((long long)0xfff0000000000000ULL)")
        else:
            s = repr(v)
            if "e" not in s and "." not in s and "n" not in s:
                s += ".0"
        return s if fp == 64 else f"((float)({s}))"

    def C(self, n, want):
        s = self.E(n)
        have = self.fp(n)
        if have is None or want is None or have == want:
            return s
        return self.conv(s, want)

    # ---------------------------------------------------------------- expressions
    def E(self, n):
        op, ty = n["op"], n["type"]
        P = self.fp(n)
        cg = self.lang == "codon"
        F = lambda k: self.C(n[k], P)
        st = "st" if cg else "s"
        acc = "." if cg else "->"
        if op == "const":
            if ty == "f64":
                return self.flit(n["value"], P)
            if ty == "bool":
                return ("True" if n["value"] else "False") if cg else ("true" if n["value"] else "false")
            return str(int(n["value"])) if cg else f"((i64){int(n['value'])}LL)"
        if op == "local":
            return "l_" + n["name"]
        if op == "param":
            return "a_" + n["name"]
        if op == "month":
            return "_t"
        if op == "cast":
            x = n["x"]
            frm = x["type"]
            xs = self.E(x)
            if ty == "f64":
                if frm == "bool":
                    xs = f"int({xs})" if cg else f"((i64)({xs}))"
                return self.conv(xs, P)
            if ty == "i64":
                return f"int({xs})" if cg else f"((i64)({xs}))"
            raise ValueError("cast to bool")
        if op in ("add", "sub", "mul", "div"):
            sym = {"add": "+", "sub": "-", "mul": "*", "div": "/"}[op]
            a, b = (F("a"), F("b")) if P else (self.E(n["a"]), self.E(n["b"]))
            return f"({a} {sym} {b})"
        if op == "div_checked":
            return f"div_checked({st}, {F('a')}, {F('b')})" if cg else f"Py::DivF({F('a')}, {F('b')}, {st}->err)"
        if op in ("floordiv", "mod"):
            if P:
                a, b = F("a"), F("b")
                if cg:
                    return f"{'floordiv_f' if op == 'floordiv' else 'mod_f'}({st}, {a}, {b})"
                return f"Py::{'FloorDivF' if op == 'floordiv' else 'ModF'}({a}, {b}, {st}->err)"
            a, b = self.E(n["a"]), self.E(n["b"])
            if cg:
                return f"{'floordiv_i' if op == 'floordiv' else 'mod_i'}({st}, {a}, {b})"
            return f"Py::{'FloorDivI' if op == 'floordiv' else 'ModI'}({a}, {b}, {st}->err)"
        if op == "pow":
            if P:
                return f"pow_f({st}, {F('a')}, {F('b')})" if cg else f"Py::Pow({F('a')}, {F('b')}, {st}->err)"
            a, b = self.E(n["a"]), self.E(n["b"])
            return f"pow_i({st}, {a}, {b})" if cg else f"Py::IPow({a}, {b}, {st}->err)"
        if op == "neg":
            x = F("x") if P else self.E(n["x"])
            return f"(-{x})"
        if op == "not":
            return f"(not {self.E(n['x'])})" if cg else f"(!{self.E(n['x'])})"
        if op in ("and", "or"):
            sep = f" {op} " if cg else (" && " if op == "and" else " || ")
            return "(" + sep.join(self.E(a) for a in n["args"]) + ")"
        if op in ("eq", "ne", "lt", "le", "gt", "ge"):
            fa, fb = self.fp(n["a"]), self.fp(n["b"])
            w = max(fa, fb) if fa and fb else None
            sym = {"eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}[op]
            return f"({self.C(n['a'], w)} {sym} {self.C(n['b'], w)})"
        if op == "select":
            a, b = (F("a"), F("b")) if P else (self.E(n["a"]), self.E(n["b"]))
            c = self.E(n["c"])
            return f"({a} if {c} else {b})" if cg else f"({c} ? {a} : {b})"
        if op in ("max", "min"):
            a, b = (F("a"), F("b")) if P else (self.E(n["a"]), self.E(n["b"]))
            if cg:
                return f"{op}_({a}, {b})"
            return f"Py::{'Max' if op == 'max' else 'Min'}{'F' if P else 'I'}({a}, {b})"
        if op == "abs":
            x = F("x") if P else self.E(n["x"])
            return f"abs({x})" if cg else f"Py::Abs({x})"
        if op == "round_n":
            # computed in binary64 whatever the precision (spec 2a), result to this node's precision
            x = self.E(n["x"])
            xd = x if self.fp(n["x"]) == 64 else self.conv(x, 64)
            r = f"round_n({st}, {xd}, {self.E(n['n'])})" if cg else f"RoundNdc({xd}, {self.E(n['n'])}, {st}->err)"
            return r if P == 64 else self.conv(r, P)
        if op == "data_scalar":
            f = self.fields[n["name"]]
            if f["role"] == "item_param":
                return f"st.p_{n['name']}" if cg else f"s->p_{n['name']}"
            if f["dtype"] == "f64":
                return self.flit(f["value"], self.vfp(n["name"]))
            return str(int(f["value"])) if cg else f"((i64){int(f['value'])}LL)"
        if op == "data_policy":
            if self.fields[n["name"]]["role"] == "import":
                return f"st.i_{n['name']}" if cg else f"s->i_{n['name']}"
            return f"D_{n['name']}[st.row]" if cg else f"B->{n['name']}[s->row]"
        if op == "data_table":
            nm = n["name"]
            f = self.fields[nm]
            shape = f["shape"]
            pp = n["per_policy"]
            dims = shape[1:] if pp else shape
            idx = n["idx"]
            parts = []
            stride = 1
            for d, ie in enumerate(idx):
                ixs = f"ix({st}, {self.E(ie)}, {dims[d]})" if cg else f"Py::Ix({self.E(ie)}, {dims[d]}, {st}->err)"
                parts.append(ixs if stride == 1 else f"{stride} * {ixs}")
                stride *= dims[d]
            off = " + ".join(parts) if parts else "0"
            if cg:
                return f"D_{nm}[st.row + NROWS * ({off})]" if pp else f"D_{nm}[{off}]"
            return f"B->{nm}[s->row + B->rows * ({off})]" if pp else f"B->{nm}[{off}]"
        if op == "const_ref":
            return f"st.k_{n['name']}" if cg else f"s->k_{n['name']}"
        if op == "cur":
            return f"st.c_{n['name']}" if cg else f"s->c_{n['name']}"
        if op == "hist":
            nm, sh = n["name"], n["shift"]
            D, size = self.ring[nm]
            tt = self.E(n["t"])
            if self.start:          # history counted from the loop start (spec section 10)
                if cg:
                    return f"st.r_{nm}[hist(st, _t + {sh} - st.T0, ({tt}) - st.T0, {D}, {size - 1})]"
                return f"s->r_{nm}[Py::Hist(_t + {sh} - s->T0, ({tt}) - s->T0, {D}, {size - 1}, s->err)]"
            if cg:
                return f"st.r_{nm}[hist(st, _t + {sh}, {tt}, {D}, {size - 1})]"
            return f"s->r_{nm}[Py::Hist(_t + {sh}, {tt}, {D}, {size - 1}, s->err)]"
        if op == "call_pure":
            nm = n["name"]
            args = [self.E(a) for a in n["args"]]
            tt = self.E(n["t"])
            fn = f"p_{nm}_c" if n["cached"] else f"p_{nm}"
            if cg:
                return f"{fn}(st, {', '.join([tt] + args)})"
            return f"{fn}(B, s, {', '.join([tt] + args)})"
        if op == "call_keyed":
            nm = n["name"]
            args = [self.E(a) for a in n["args"]]
            if cg:
                return f"k_{nm}(st, {', '.join(['_t'] + args)})"
            return f"k_{nm}(B, s, {', '.join(['_t'] + args)})"
        raise ValueError(f"node {op}")

    # ---------------------------------------------------------------- bodies
    def bfp(self, b):
        return self.fp(b)

    def local_fps(self, fn):
        """a floating local's precision: the body's; in a non-floating body, that of the local nodes reading it"""
        bfp = self.bfp(fn)
        res = {}
        def walk(x):
            if isinstance(x, dict):
                if x.get("op") == "local" and x.get("type") == "f64":
                    res.setdefault(x["name"], self.fp(x))
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(fn["stmts"])
        dflt = 64 if self.prec == "f64" else 32
        return {l["name"]: (bfp or res.get(l["name"]) or dflt) for l in fn["locals"] if l["type"] == "f64"}

    def body(self, fn, name, params, out, ind):
        """one function: locals zeroed, statements in order; raise sets the flag and returns zero"""
        bfp = self.bfp(fn)
        self.lfp = self.local_fps(fn)
        rt = self.tname(fn["type"], bfp)
        z = self.zero(fn["type"], bfp)
        cg = self.lang == "codon"
        I = ind
        if cg:
            ps = ", ".join(["st: State", "_t: int"] + [f"a_{p}: int" for p in params])
            out.append(f"{I}def {name}({ps}) -> {rt}:")
            for l in fn["locals"]:
                lf = self.lfp.get(l["name"])
                out.append(f"{I}    l_{l['name']}: {self.tname(l['type'], lf)} = {self.zero(l['type'], lf)}")
        else:
            ps = ", ".join(["const Book* __restrict__ B", "State* __restrict__ s", "i64 _t"] + [f"i64 a_{p}" for p in params])
            out.append(f"{I}PILOT_DEV {rt} {name}({ps}) {{")
            for l in fn["locals"]:
                lf = self.lfp.get(l["name"])
                out.append(f"{I}    {self.tname(l['type'], lf)} l_{l['name']} = {self.zero(l['type'], lf)};")
            out.append(f"{I}    (void)_t;")
        self.stmts(fn["stmts"], out, I + "    ", bfp, z)
        if cg:
            out.append(f"{I}    return {z}")
        else:
            out.append(f"{I}    return {z};")
            out.append(f"{I}}}")
        out.append("")

    def stmts(self, L, out, I, bfp, z):
        cg = self.lang == "codon"
        n0 = len(out)
        for s in L:
            k = s["s"]
            if k == "let":
                x = self.C(s["x"], self.lfp.get(s["name"]))
                out.append(f"{I}l_{s['name']} = {x}" + ("" if cg else ";"))
            elif k == "set_param":
                out.append(f"{I}a_{s['name']} = {self.E(s['x'])}" + ("" if cg else ";"))
            elif k == "return":
                out.append(f"{I}return {self.C(s['x'], bfp)}" + ("" if cg else ";"))
            elif k == "raise":
                cid = s["cell_id"]
                if cg:
                    out.append(f"{I}raise_(st, {cid})")
                    out.append(f"{I}return {z}")
                else:
                    out.append(f"{I}Py::Raise(s->err, s->err_cell, {cid});")
                    out.append(f"{I}return {z};")
            elif k == "if":
                c = self.E(s["c"])
                if cg:
                    out.append(f"{I}if {c}:")
                    self.stmts(s["then"], out, I + "    ", bfp, z)
                    if s["else"]:
                        out.append(f"{I}else:")
                        self.stmts(s["else"], out, I + "    ", bfp, z)
                else:
                    out.append(f"{I}if ({c}) {{")
                    self.stmts(s["then"], out, I + "    ", bfp, z)
                    out.append(f"{I}}} else {{")
                    self.stmts(s["else"], out, I + "    ", bfp, z)
                    out.append(f"{I}}}")
            else:
                raise ValueError(f"statement {k}")
        if cg and len(out) == n0:
            out.append(f"{I}pass")

    # ---------------------------------------------------------------- whole model
    def cell_fp(self, c):
        return self.fp(c)

    def generate(self):
        if self.lang == "gpuhost":
            return self.gen_gpuhost()
        return self.gen_codon() if self.lang == "codon" else self.gen_cuda()

    def gen_gpuhost(self, suffix=""):
        """the GPU host's model facts (Codon): sizes, output names and the Book layout, in struct order"""
        S = self.S
        x = suffix
        o = ["# GENERATED by backends/codon/gen.codon: the Book layout and sizes for gpu.codon; do not edit.",
             f"NQ{x} = {len(S['quantities'])}", f"T{x} = {self.T}", f"P{x} = {self.P}",
             f"TIMING{x} = {S['inputs']['timing_policies']}",
             f"NDISC{x} = {len([c for c in S['month']['cells'] if c['type'] in ('i64', 'bool')])}",
             f"SHIPPED_OUT{x} = {S.get('check', {}).get('shipped_out', '')!r}",
             f"TIMING_OUT{x} = {S.get('check', {}).get('timing_out', '')!r}",
             f"MODEL{x} = {S['model']!r}", f"PREC{x} = {self.prec!r}",
             "# (name, dtype f64|i64, precision 64|32, kind policy|ptable|table)",
             f"FIELDS{x} = ["]
        for f in self.arrays():
            kind = "policy" if f["role"] == "policy" else ("ptable" if f.get("per_policy") else "table")
            o.append(f"    ({f['name']!r}, {f['dtype']!r}, {self.vfp(f['name'])}, {kind!r}),")
        o.append("]")
        return "\n".join(o) + "\n"

    def arrays(self):
        return [f for f in self.S["inputs"]["fields"] if f["role"] not in ("scalar", "import", "item_param")]

    def state_fields(self):
        """(field name, type, kind, ring size or None)"""
        f = []
        for x in self.imports:
            f.append(("i_" + x["name"], self.ftype(self.vfp(x["name"])), "import", None))
        for x in self.params:
            f.append(("p_" + x["name"], "int" if self.lang == "codon" else "i64", "param", None))
        f.append(("T0", "int" if self.lang == "codon" else "i64", "start", None))
        for c in self.S["constants"]:
            f.append(("k_" + c["name"], self.tname(c["type"], self.fp(c)), "const", None))
        for c in self.S["month"]["cells"]:
            ty = self.tname(c["type"], self.fp(c))
            f.append(("c_" + c["name"], ty, "cur", None))
            if c["name"] in self.ring:
                f.append(("r_" + c["name"], ty, "ring", self.ring[c["name"]][1]))
        for p in self.S["pure_functions"]:
            if p.get("month_cached"):
                f.append(("cm_" + p["name"], "int" if self.lang == "codon" else "i64", "cache_m", None))
                f.append(("cv_" + p["name"], self.tname(p["type"], self.fp(p)), "cache_v", None))
        return f

    def gen_codon(self):
        S = self.S
        o = ["# GENERATED by backends/codon/gen.codon from schedule " + S["model"] + f", precision {self.prec}; do not edit.",
             "from rt import *", "",
             f"NQ = {len(S['quantities'])}", f"T = {self.T}", f"P = {self.P}",
             f"TIMING = {S['inputs']['timing_policies']}", f"DMAX = {S['month']['max_delay']}",
             f"SHIPPED_OUT = {S.get('check', {}).get('shipped_out', '')!r}",
             f"TIMING_OUT = {S.get('check', {}).get('timing_out', '')!r}",
             f"MODEL = {S['model']!r}", f"PREC = {self.prec!r}",
             "NROWS = P      # per-policy tables: data row stride (the shipped rows, policy n -> row n mod P)", ""]
        disc = [c for c in S["month"]["cells"] if c["type"] in ("i64", "bool")]
        o.append(f"NDISC = {len(disc)}")
        o.append("")
        # data
        o.append("# ---- data (read once; floating data rounded to its precision once, on loading)")
        arrays = self.arrays()
        for f in arrays:
            el = self.ftype(self.vfp(f["name"])) if f["dtype"] == "f64" else "int"
            o.append(f"D_{f['name']} = Ptr[{el}]()")
        o.append("")
        o.append("def load_data(d: str):")
        if arrays:
            o.append("    global " + ", ".join("D_" + f["name"] for f in arrays))
        for f in arrays:
            if f["dtype"] == "f64":
                el = self.ftype(self.vfp(f["name"]))
                o.append(f"    D_{f['name']} = to_{el}(read_f64(d + '/data/{f['name']}.bin'))")
            else:
                o.append(f"    D_{f['name']} = to_int(read_i64(d + '/data/{f['name']}.bin'))")
        o.append("    pass")
        o.append("")
        # state
        o.append("class State:")
        o.append("    row: int")
        o.append("    err: int")
        o.append("    err_cell: int")
        o.append("    L: int")
        for nm, ty, kind, rs in self.state_fields():
            o.append(f"    {nm}: {'Ptr[' + ty + ']' if kind == 'ring' else ty}")
        o.append("")
        o.append("    def __init__(self):")
        o.append("        self.row = 0")
        o.append("        self.err = 0")
        o.append("        self.err_cell = 0")
        o.append("        self.L = 0")
        for nm, ty, kind, rs in self.state_fields():
            if kind == "ring":
                # padded to 256 bytes or more: the rings of different workers' states never share a cache line
                o.append(f"        self.{nm} = Ptr[{ty}]({rs} + 32)")
                o.append(f"        for _i in range({rs}):")
                o.append(f"            self.{nm}[_i] = {ty}()")
            elif kind == "cache_m":
                o.append(f"        self.{nm} = -1")
            else:
                o.append(f"        self.{nm} = {ty}()")
        o.append("")
        # functions
        for c in S["constants"]:
            self.body(c, "f_" + c["name"], [], o, "")
        for c in S["month"]["cells"]:
            self.body(c, "m_" + c["name"], [], o, "")
        for p in S["pure_functions"]:
            self.body(p, "p_" + p["name"], p["params"][1:], o, "")
            if p.get("month_cached"):
                ps = ", ".join([f"a_{x}: int" for x in p["params"][1:]])
                rt = self.tname(p["type"], self.fp(p))
                o.append(f"def p_{p['name']}_c(st: State, _t: int{', ' + ps if ps else ''}) -> {rt}:")
                o.append(f"    if st.cm_{p['name']} == _t:")
                o.append(f"        return st.cv_{p['name']}")
                args = ", ".join(["st", "_t"] + [f"a_{x}" for x in p["params"][1:]])
                o.append(f"    v = p_{p['name']}({args})")
                o.append(f"    st.cm_{p['name']} = _t")
                o.append(f"    st.cv_{p['name']} = v")
                o.append(f"    return v")
                o.append("")
        for k in S["keyed_functions"]:
            self.body(k, "k_" + k["name"], k["params"], o, "")
        # one policy
        o.append("def run_policy(st: State, row: int, acc: Ptr[float], disc: Ptr[int]) -> int:")
        o.append("    # BACKEND-SPEC section 4: acc[q * T + t] += result (zeroed by the caller for per-policy results);")
        o.append("    # disc (if not null): the discrete month cells [K][T]")
        o.append("    st.row = row")
        o.append("    st.err = 0")
        o.append("    st.err_cell = 0")
        for p in S["pure_functions"]:
            if p.get("month_cached"):
                o.append(f"    st.cm_{p['name']} = -1")
        for c in S["constants"]:
            o.append(f"    st.k_{c['name']} = f_{c['name']}(st, 0)")
        hz = S["horizon"]
        if hz["type"] == "f64":
            o.append(f"    L = 0 if st.err != 0 else f2i(float(st.k_{hz['constant']}))")
        else:
            o.append(f"    L = 0 if st.err != 0 else int(st.k_{hz['constant']})")
        o.append(f"    if L > {self.T}:")
        o.append(f"        st.err |= {ERR['HORIZON']}")
        o.append(f"        L = {self.T}")
        o.append("    st.L = L")
        T0 = "T0" if self.start else "0"
        if self.start:
            o.append(f"    T0 = int(st.k_{self.start})")
        else:
            o.append("    T0 = 0")
        o.append("    st.T0 = T0")
        o.append("    hd = bool(disc)")
        dmax = S["month"]["max_delay"]
        dpos = {c["name"]: j for j, c in enumerate(disc)}
        o.append(f"    for t0 in range({T0}, L + {dmax}):")
        for c in S["month"]["cells"]:
            nm = c["name"]
            dl = c["delay"]
            fpc = self.fp(c)
            z = self.zero(c["type"], fpc)
            I = "        "
            if dl == 0 and dmax == 0:
                o.append(f"{I}st.c_{nm} = m_{nm}(st, t0)")
                if nm in self.ring:
                    o.append(f"{I}st.r_{nm}[(t0 - T0) & {self.ring[nm][1] - 1}] = st.c_{nm}")
                if nm in dpos:
                    o.append(f"{I}if hd:")
                    o.append(f"{I}    disc[{dpos[nm]} * {self.T} + t0] = int(st.c_{nm})")
            else:
                o.append(f"{I}_tc = t0 - {dl}")
                o.append(f"{I}if T0 <= _tc < L:")
                o.append(f"{I}    st.c_{nm} = m_{nm}(st, _tc)")
                if nm in self.ring:
                    o.append(f"{I}    st.r_{nm}[(_tc - T0) & {self.ring[nm][1] - 1}] = st.c_{nm}")
                if nm in dpos:
                    o.append(f"{I}    if hd:")
                    o.append(f"{I}        disc[{dpos[nm]} * {self.T} + _tc] = int(st.c_{nm})")
                o.append(f"{I}else:")
                o.append(f"{I}    st.c_{nm} = {z}")
        for q in S["quantities"]:
            c = self.cells[q["cell"]]
            v = f"st.c_{q['cell']}"
            if c["type"] == "bool":
                v = f"float(int({v}))"
            else:
                v = f"float({v})"
            if q["delay"] == 0 and dmax == 0:
                o.append(f"        acc[{q['index']} * {self.T} + t0] += {v}")
            else:
                o.append(f"        _tq = t0 - {q['delay']}")
                o.append(f"        if T0 <= _tq < L:")
                o.append(f"            acc[{q['index']} * {self.T} + _tq] += {v}")
        o.append("    return L")
        o.append("")
        if self.level is not None:
            o += self.codon_level_glue()
        return "\n".join(o) + "\n"

    def codon_level_glue(self):
        """a nested level's item interface for the driver (spec section 10): set_item() copies the item's imports
        (float64, from the parent's quantities) and parameters into the state; report_price() is the level's keyed
        mkt_price for the report's cs01; the report's facts."""
        lv, top = self.level, self.parent
        tq = {q["name"]: q["index"] for q in top["quantities"]}
        vq = {q["name"]: q["index"] for q in self.S["quantities"]}
        rep = top["report"]
        o = ["# ---- nested level interface (BACKEND-SPEC section 10)",
             f"NIMP = {len(lv['imports'])}",
             "IMP_FROM = [" + ", ".join(str(tq[i["from_quantity"]]) for i in lv["imports"]) + "]   # parent quantity index",
             "ITEMS = [" + ", ".join(f"({a}, {b})" for a, b in lv["items"]) + "]",
             "CLOSES = " + repr(rep["closes"]), "CURVES = " + repr(rep["curves"]),
             f"Q_PV = {vq['pv_acc']}", f"Q_CF = {vq['net_cf']}", "",
             "def set_item(st: State, imp: Ptr[float], p0: int, p1: int):"]
        for j, i in enumerate(lv["imports"]):
            ty = self.ftype(self.vfp(i["field"]))
            o.append(f"    st.i_{i['field']} = {ty}(imp[{j}])")
        pn = lv["params"]
        assert len(pn) == 2
        o.append(f"    st.p_{pn[0]} = p0")
        o.append(f"    st.p_{pn[1]} = p1")
        o.append("")
        k = self.keyed["mkt_price"]
        names = {"as_of": "as_of", "sh": "sh", "maturity_month": "mat"}
        args = ", ".join(names[x] for x in k["params"])
        o.append("def report_price(st: State, as_of: int, sh: int, mat: int) -> float:")
        o.append(f"    return float(k_mkt_price(st, 0, {args}))")
        o.append("")
        return o

    def gen_cuda(self):
        S = self.S
        M = self.ns.upper() if self.ns else "PILOT"       # macro prefix (one per level of a nested model)
        o = [f"// GENERATED by backends/codon/gen.codon from schedule {S['model']}, precision {self.prec}; do not edit.",
             f"#define {M}_NQ {len(S['quantities'])}", f"#define {M}_DMAX {S['month']['max_delay']}",
             f"#define {M}_T {self.T}"]
        if self.ns:
            o.append(f"namespace {self.ns} {{")
        o += [f"__device__ __constant__ const i64 QDELAY[{M}_NQ] = {{" + ", ".join(str(q['delay']) for q in S['quantities']) + "};",
              ""]
        arrays = self.arrays()
        o.append("struct Book {")
        o.append("    i64 rows;   // data rows of per-policy arrays and tables (one per policy of the materialised book)")
        for f in arrays:
            el = self.ftype(self.vfp(f["name"])) if f["dtype"] == "f64" else "i64"
            o.append(f"    const {el}* {f['name']};")
        o.append("};")
        o.append("")
        o.append("struct State {")
        o.append("    i64 row; int err; int err_cell; i64 L;")
        for nm, ty, kind, rs in self.state_fields():
            if kind == "ring":
                o.append(f"    {ty} {nm}[{rs}];")
            else:
                o.append(f"    {ty} {nm};")
        o.append("};")
        o.append("")
        # prototypes (keyed / pure call order is acyclic but declare anyway)
        for p in S["pure_functions"]:
            ps = ", ".join(["const Book* __restrict__ B", "State* __restrict__ s", "i64 _t"] + [f"i64 a_{x}" for x in p["params"][1:]])
            o.append(f"PILOT_DEV {self.tname(p['type'], self.fp(p))} p_{p['name']}({ps});")
            if p.get("month_cached"):
                o.append(f"PILOT_DEV {self.tname(p['type'], self.fp(p))} p_{p['name']}_c({ps});")
        for k in S["keyed_functions"]:
            ps = ", ".join(["const Book* __restrict__ B", "State* __restrict__ s", "i64 _t"] + [f"i64 a_{x}" for x in k["params"]])
            o.append(f"PILOT_DEV {self.tname(k['type'], self.fp(k))} k_{k['name']}({ps});")
        o.append("")
        for c in S["constants"]:
            self.body(c, "f_" + c["name"], [], o, "")
        for c in S["month"]["cells"]:
            self.body(c, "m_" + c["name"], [], o, "")
        for p in S["pure_functions"]:
            self.body(p, "p_" + p["name"], p["params"][1:], o, "")
            if p.get("month_cached"):
                rt = self.tname(p["type"], self.fp(p))
                ps = ", ".join(["const Book* __restrict__ B", "State* __restrict__ s", "i64 _t"] + [f"i64 a_{x}" for x in p["params"][1:]])
                args = ", ".join(["B", "s", "_t"] + [f"a_{x}" for x in p["params"][1:]])
                o.append(f"PILOT_DEV {rt} p_{p['name']}_c({ps}) {{")
                o.append(f"    if (s->cm_{p['name']} == _t) return s->cv_{p['name']};")
                o.append(f"    {rt} v = p_{p['name']}({args});")
                o.append(f"    s->cm_{p['name']} = _t; s->cv_{p['name']} = v; return v;")
                o.append("}")
                o.append("")
        for k in S["keyed_functions"]:
            self.body(k, "k_" + k["name"], k["params"], o, "")
        # PolInit: constants and the horizon
        o.append("PILOT_DEV i64 PolInit(const Book* __restrict__ B, i64 nd, State* __restrict__ s) {")
        o.append("    s->row = nd; s->err = 0; s->err_cell = 0;")
        for p in S["pure_functions"]:
            if p.get("month_cached"):
                o.append(f"    s->cm_{p['name']} = -1;")
        for c in S["constants"]:
            o.append(f"    s->k_{c['name']} = f_{c['name']}(B, s, 0);")
        hz = S["horizon"]
        o.append(f"    s->T0 = {'(i64)(s->k_' + self.start + ')' if self.start else '0'};")
        o.append(f"    if (s->err != 0) return 0;")
        o.append(f"    return (i64)(s->k_{hz['constant']});")
        o.append("}")
        o.append("")
        # Month: every month cell of iteration t0; o[q] = f64(the quantity's cell); discrete cells to disc
        disc = [c for c in S["month"]["cells"] if c["type"] in ("i64", "bool")]
        o.append(f"#define {M}_NDISC {len(disc)}")
        o.append("PILOT_DEV void Month(const Book* __restrict__ B, i64 nd, State* __restrict__ s, i64 t0, double* o, i64* dsc) {")
        o.append("    (void)nd; const i64 L = s->L; const i64 T0 = s->T0; (void)T0;")
        dpos = {c["name"]: j for j, c in enumerate(disc)}
        for c in S["month"]["cells"]:
            nm, dl = c["name"], c["delay"]
            z = self.zero(c["type"], self.fp(c))
            o.append(f"    {{ i64 _tc = t0 - {dl};")
            o.append(f"      if (_tc >= T0 && _tc < L) {{ s->c_{nm} = m_{nm}(B, s, _tc);"
                     + (f" s->r_{nm}[(_tc - T0) & {self.ring[nm][1] - 1}] = s->c_{nm};" if nm in self.ring else "")
                     + (f" if (dsc) dsc[{dpos[nm]} * {M}_T + _tc] = (i64)s->c_{nm};" if nm in dpos else "")
                     + f" }} else s->c_{nm} = {z}; }}")
        for q in S["quantities"]:
            o.append(f"    o[{q['index']}] = (double)(s->c_{q['cell']});")
        o.append("}")
        if self.level is not None:
            o += self.cuda_level_glue(M)
        if self.ns:
            o.append(f"}}  // namespace {self.ns}")
        return "\n".join(o) + "\n"

    def cuda_level_glue(self, M):
        """a nested level's item interface for the DV01 kernels (spec section 10)"""
        lv, top = self.level, self.parent
        tq = {q["name"]: q["index"] for q in top["quantities"]}
        vq = {q["name"]: q["index"] for q in self.S["quantities"]}
        rep = top["report"]
        o = ["", "// ---- nested level interface (BACKEND-SPEC section 10)",
             f"#define {M}_NIMP {len(lv['imports'])}", f"#define {M}_NITEMS {len(lv['items'])}",
             f"#define {M}_NC {len(rep['closes'])}", f"#define {M}_NK {len(rep['curves'])}",
             f"#define {M}_Q_PV {vq['pv_acc']}", f"#define {M}_Q_CF {vq['net_cf']}",
             "__device__ __constant__ const int IMP_FROM[" + f"{M}_NIMP] = {{" + ", ".join(str(tq[i["from_quantity"]]) for i in lv["imports"]) + "};",
             f"__device__ __constant__ const i64 ITEM_P0[{M}_NITEMS] = {{" + ", ".join(str(a) for a, b in lv["items"]) + "};",
             f"__device__ __constant__ const i64 ITEM_P1[{M}_NITEMS] = {{" + ", ".join(str(b) for a, b in lv["items"]) + "};",
             f"__device__ __constant__ const i64 CLOSES[{M}_NC] = {{" + ", ".join(str(x) for x in rep["closes"]) + "};",
             f"__device__ __constant__ const i64 CURVES[{M}_NK] = {{" + ", ".join(str(x) for x in rep["curves"]) + "};",
             "PILOT_DEV void SetItem(State* __restrict__ s, const double* imp, i64 p0, i64 p1) {"]
        for j, i in enumerate(lv["imports"]):
            o.append(f"    s->i_{i['field']} = ({self.ftype(self.vfp(i['field']))})imp[{j}];")
        pn = lv["params"]
        o.append(f"    s->p_{pn[0]} = p0; s->p_{pn[1]} = p1;")
        o.append("}")
        k = self.keyed["mkt_price"]
        names = {"as_of": "as_of", "sh": "sh", "maturity_month": "mat"}
        o.append("PILOT_DEV double ReportPrice(const Book* __restrict__ B, State* __restrict__ s, i64 as_of, i64 sh, i64 mat) {")
        o.append(f"    return (double)k_mkt_price(B, s, 0, {', '.join(names[x] for x in k['params'])});")
        o.append("}")
        return o


def nested(S, prec, lang, outdir):
    """a model with item levels (DV01): one generator per level; OUT is a folder"""
    os.makedirs(outdir, exist_ok=True)
    lv = S["levels"][0]
    LS = lv["schedule"]
    LS["precision"] = S.get("precision", {})          # one double set for the whole model
    gt, gv = Gen(S, prec, lang), Gen(LS, prec, lang)
    gv.level, gv.parent = lv, S
    lines = 0
    if lang == "codon":
        for g, name in ((gt, "gentop.codon"), (gv, "genval.codon")):
            text = g.generate()
            open(os.path.join(outdir, name), "w").write(text)
            lines += text.count("\n")
    elif lang == "cuda":
        gt.ns, gv.ns = "top", "val"
        text = gt.generate() + "\n" + gv.generate()
        open(os.path.join(outdir, "model.cuh"), "w").write(text)
        lines = text.count("\n")
    elif lang == "gpuhost":
        a, b = gt.gen_gpuhost(), gv.gen_gpuhost(suffix="_V")
        rep = S["report"]
        text = a + b + "".join(f"{k} = {v!r}\n" for k, v in (
            ("CLOSES", rep["closes"]), ("CURVES", rep["curves"]), ("NIMP", len(lv["imports"])),
            ("NITEMS", len(lv["items"]))))
        open(os.path.join(outdir, "gen_host.codon"), "w").write(text)
        lines = text.count("\n")
    else:
        raise ValueError(f"nested model: lang {lang}")
    print(json.dumps({"lines": lines, "out": outdir}))


def main():
    sched, prec, lang, outp = sys.argv[1:5]
    S = json.load(open(sched))
    here = os.path.dirname(os.path.abspath(__file__))
    dbl = os.environ.get("PILOT_DOUBLE")       # mixed: a double set in place of the schedule's (search)
    if dbl is not None:
        S.setdefault("precision", {})["double"] = [x for x in dbl.split(",") if x]
    if prec == "mixed":
        for X in [S] + [l["schedule"] for l in S.get("levels", [])]:
            has_p = any(c.get("p") for c in X["constants"])
            if not has_p or dbl is not None:
                annotate_mixed(X, here, S.get("precision", {}).get("double", []))
    if "levels" in S:
        return nested(S, prec, lang, outp)
    g = Gen(S, prec, lang)
    text = g.generate()
    os.makedirs(os.path.dirname(os.path.abspath(outp)), exist_ok=True)
    open(outp, "w").write(text)
    print(json.dumps({"lines": text.count("\n"), "out": outp}))


if __name__ == "__main__":
    main()
