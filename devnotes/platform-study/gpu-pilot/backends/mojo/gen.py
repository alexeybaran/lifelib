"""Generator of the Mojo back end: schedule/<model>.json -> one Mojo module per (model, precision).

    python3 gen.py SCHEDULE.json PREC OUT_DIR        PREC = f64 | f32 | mixed

Writes OUT_DIR/model.mojo and OUT_DIR/layout.json. It reads the schedule only (BACKEND-SPEC); no formula text, no
model knowledge. The module is used unchanged by the CPU loop driver (drv/loop_main.mojo), the GPU kernel and its CPU
execution (drv/gpu_main.mojo):

  struct St            the per-policy state record (constants, current values, rings, pure-function caches, flags);
                       one per worker (CPU) or per thread (GPU), allocated once, nothing allocated per policy or month
  init_policy(st, dat, row) -> L      the constants in order, then the horizon (section 4)
  month_step(st, dat, t0, res, disc, want_disc)   one iteration t0 of the month loop: every month cell once, in
                       order, ring writes after their cell; res[q] = f64(value) of each quantity (zero outside [0, L))
  bodies               one Mojo function per constant, month cell, pure and keyed function (all inlined)

Precision (section 2a): every floating node gets Float64 or Float32 from the build: f64 all Float64, f32 all
Float32, mixed by the node's "p" (set by the exporter). Partials and totals are Float64 in every build.

Nested levels (section 10): `levels` is accepted by the layout of this generator (a level is the same kind of body
set with its own St and month loop, plus the `import` and `item_ref` nodes); stage 2 adds their emission.
"""
import json
import math
import os
import struct
import sys

BUF = {"d": "Float64", "s": "Float32", "i": "Int64"}


def f32round(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


def flit(v, fp):
    """A floating literal of precision fp (64 or 32): the binary64 value, rounded once to binary32 if fp == 32."""
    if isinstance(v, str):
        return {"nan": f"nan_{fp}()", "inf": f"inf_{fp}()", "-inf": f"(-inf_{fp}())"}[v]
    v = float(v)
    if fp == 32:
        try:
            v = f32round(v)
        except OverflowError:
            return f"(-inf_{fp}())" if v < 0 else f"inf_{fp}()"
    if math.isinf(v):
        return f"(-inf_{fp}())" if v < 0 else f"inf_{fp}()"
    if math.isnan(v):
        return f"nan_{fp}()"
    r = repr(v)
    return f"Float{fp}({r})"


class Gen:
    def __init__(self, S, prec, all_fields=None):
        """all_fields: the data fields of every level of the model (one shared layout); default S's own."""
        if prec not in ("f64", "f32", "mixed"):
            raise ValueError(prec)
        self.S, self.prec = S, prec
        self.double = set(S.get("precision", {}).get("double", []))
        self.all_fields = all_fields or S["inputs"]["fields"]
        self.fields = {f["name"]: f for f in self.all_fields}
        self.fields.update({f["name"]: f for f in S["inputs"]["fields"]})
        self.start = S["month"].get("start")              # a nested level's loop start (BACKEND-SPEC section 10)
        self.item_fields = [f for f in S["inputs"]["fields"] if f["role"] in ("item_param", "import")]
        self.P = S["inputs"]["points"]
        self.T = S["inputs"]["T"]
        self.pure = {f["name"]: f for f in S["pure_functions"]}
        self.keyed = {f["name"]: f for f in S["keyed_functions"]}
        self.cells = S["month"]["cells"]
        self.ring = {c["name"]: (c["ring_depth"], c["ring_size"]) for c in self.cells if "ring_size" in c}
        self.ctype = {}
        for c in S["constants"]:
            self.ctype[("k", c["name"])] = self.vt(c)
        for c in self.cells:
            self.ctype[("c", c["name"])] = self.vt(c)
        for f in S["pure_functions"]:
            self.ctype[("p", f["name"])] = self.vt(f)
        for f in S["keyed_functions"]:
            self.ctype[("g", f["name"])] = self.vt(f)
        self.layout()
        self.lines = []

    # ---- precision ---------------------------------------------------------------------------------------
    def fp(self, n):
        if n["type"] != "f64":
            return None
        if self.prec == "f64":
            return 64
        if self.prec == "f32":
            return 32
        return 64 if n.get("p") == "d" else 32

    def dfp(self, name):
        if self.prec == "f64" or (self.prec == "mixed" and name in self.double):
            return 64
        return 32

    def vt(self, body):
        """The Mojo type of a body's value (constants, cells, functions)."""
        t = body["type"]
        if t == "f64":
            return f"Float{self.fp(body)}"
        return {"i64": "Int64", "bool": "Bool"}[t]

    @staticmethod
    def zero(ty):
        return {"Float64": "Float64(0)", "Float32": "Float32(0)", "Int64": "Int64(0)", "Bool": "False"}[ty]

    # ---- data layout ---------------------------------------------------------------------------------------
    def layout(self):
        """Buffers d (float64), s (float32), i (int64). Shared tables first, then per-policy fields: the element
        (row, j) of a per-policy field is at S_b + R * (C_f + j) + row, R = rows of the book (P shipped)."""
        lay = {b: {"shared": [], "pp": [], "S": 0, "C": 0} for b in BUF}
        self.floc = {}
        for f in self.all_fields:
            if f["role"] in ("item_param", "import"):
                continue
            b = "i" if f["dtype"] == "i64" else ("d" if self.dfp(f["name"]) == 64 else "s")
            if f["role"] == "scalar":                       # read at run time from the prepared data (data.kv)
                self.floc[f["name"]] = (b, False, lay[b]["S"])
                lay[b]["shared"].append({"name": f["name"], "off": lay[b]["S"], "size": 1, "shape": [], "scalar": True})
                lay[b]["S"] += 1
                continue
            shape = f.get("shape") or [self.P]
            pp = f["role"] == "policy" or bool(f.get("per_policy"))
            if pp:
                inner = 1
                for x in shape[1:]:
                    inner *= x
                self.floc[f["name"]] = (b, True, lay[b]["C"])
                lay[b]["pp"].append({"name": f["name"], "C": lay[b]["C"], "inner": inner, "shape": shape})
                lay[b]["C"] += inner
            else:
                size = 1
                for x in shape:
                    size *= x
                self.floc[f["name"]] = (b, False, lay[b]["S"])
                lay[b]["shared"].append({"name": f["name"], "off": lay[b]["S"], "size": size, "shape": shape})
                lay[b]["S"] += size
        self.lay = lay

    # ---- expressions -----------------------------------------------------------------------------------------
    def C(self, n, want):
        """Expression n converted to floating precision `want` (None: no conversion)."""
        code, have = self.E(n)
        if have in (64, 32) and want in (64, 32) and have != want:
            return f"Float{want}({code})"
        return code

    def E(self, n):
        """(code, kind): kind 64 / 32 for floating, 'i' for i64, 'b' for bool."""
        op, ty = n["op"], n["type"]
        P = self.fp(n)
        kind = P if ty == "f64" else ("i" if ty == "i64" else "b")
        F = lambda k: self.C(n[k], P)
        X = lambda k: self.E(n[k])[0]
        if op == "const":
            v = n["value"]
            if ty == "f64":
                return flit(v, P), kind
            if ty == "i64":
                return f"Int64({int(v)})", kind
            return ("True" if v else "False"), kind
        if op == "local":
            return f"l_{n['name']}", kind
        if op == "param":
            return self.cur_params.get(n["name"], f"p_{n['name']}"), kind
        if op == "month":
            return "t", kind
        if op == "cast":
            x, frm = self.E(n["x"])
            if ty == "f64":
                if frm == "b":
                    return f"b2f[DType.float{P}]({x})", kind
                return f"Float{P}({x})", kind
            if ty == "i64":
                if frm in (64, 32):
                    return f"f2i({x})", kind
                if frm == "b":
                    return f"b2i({x})", kind
                return x, kind
            raise ValueError("cast to bool")
        if op in ("add", "sub", "mul"):
            o = {"add": "+", "sub": "-", "mul": "*"}[op]
            if ty == "f64":
                return f"({F('a')} {o} {F('b')})", kind
            return f"({X('a')} {o} {X('b')})", kind
        if op == "div":
            return f"({F('a')} / {F('b')})", kind
        if op == "div_checked":
            return f"div_c(st.err, {F('a')}, {F('b')})", kind
        if op == "floordiv":
            if ty == "f64":
                return f"fdiv_f(st.err, {F('a')}, {F('b')})", kind
            return f"fdiv_i(st.err, {X('a')}, {X('b')})", kind
        if op == "mod":
            if ty == "f64":
                return f"mod_f(st.err, {F('a')}, {F('b')})", kind
            return f"mod_i(st.err, {X('a')}, {X('b')})", kind
        if op == "pow":
            if ty == "f64":
                return f"py_pow(st.err, {F('a')}, {F('b')})", kind
            return f"ipow(st.err, {X('a')}, {X('b')})", kind
        if op == "neg":
            return f"(-{F('x') if P else X('x')})", kind
        if op == "not":
            return f"(not {X('x')})", kind
        if op in ("and", "or"):
            return "(" + f" {op} ".join(self.E(a)[0] for a in n["args"]) + ")", kind
        if op in ("eq", "ne", "lt", "le", "gt", "ge"):
            o = {"eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}[op]
            fa, fb = self.fp(n["a"]), self.fp(n["b"])
            w = max(fa, fb) if fa and fb else None
            return f"({self.C(n['a'], w)} {o} {self.C(n['b'], w)})", kind
        if op == "select":
            c = X("c")
            if P:
                return f"({F('a')} if {c} else {F('b')})", kind
            return f"({X('a')} if {c} else {X('b')})", kind
        if op in ("max", "min"):
            fn = "mx" if op == "max" else "mn"
            if P:
                return f"{fn}({F('a')}, {F('b')})", kind
            if ty == "bool":
                a, b = X("a"), X("b")
                return (f"({b} if ({b} and not {a}) else {a})" if op == "max" else
                        f"({b} if ({a} and not {b}) else {a})"), kind
            return f"{fn}({X('a')}, {X('b')})", kind
        if op == "abs":
            if P:
                return f"abs({F('x')})", kind
            return f"abs({X('x')})", kind
        if op == "round_n":                          # 5b: in the node's precision (-D ROUND64: binary64)
            return f"round_nb(st.err, {F('x')}, {X('n')})", kind
        if op == "round_i":
            px = self.fp(n["x"]) or 64
            return f"round_ib(st.err, {self.C(n['x'], px)})", kind
        if op == "data_scalar" and self.fields[n["name"]]["role"] == "item_param":
            return f"st.ip_{n['name']}", ("i" if self.fields[n["name"]]["dtype"] == "i64" else self.dfp(n["name"]))
        if op == "data_policy" and self.fields[n["name"]]["role"] == "import":
            return f"st.im_{n['name']}", self.dkind(n)
        if op == "data_scalar":
            b, _pp, off = self.floc[n["name"]]
            return f"dat.{b}[{off}]", self.dkind(n)
        if op == "data_policy":
            b, pp, C = self.floc[n["name"]]
            return f"dat.{b}[{self.lay[b]['S']} + dat.R * {C} + st.row]", self.dkind(n)
        if op == "data_table":
            nm = n["name"]
            f = self.fields[nm]
            b, pp, base = self.floc[nm]
            shape = f["shape"]
            dims = shape[1:] if n["per_policy"] else shape
            idx = [self.E(i)[0] for i in n["idx"]]
            off = None
            for d in reversed(range(len(idx))):
                term = f"ixc(st.err, {idx[d]}, {dims[d]})"
                off = term if off is None else f"({term} + {dims[d]} * {off})"
            off = off or "0"
            if n["per_policy"]:
                return f"dat.{b}[{self.lay[b]['S']} + dat.R * ({base} + {off}) + st.row]", self.dkind(n)
            return f"dat.{b}[{base} + {off}]", self.dkind(n)
        if op == "const_ref":
            return f"st.k_{n['name']}", self.kkind(("k", n["name"]))
        if op == "cur":
            return f"st.c_{n['name']}", self.kkind(("c", n["name"]))
        if op == "hist":
            m = self.E(n["t"])[0]
            sh = n["shift"]
            return f"h_{n['name']}(st, {m}, t + {sh})", self.kkind(("c", n["name"]))
        if op == "call_pure":
            fn = self.pure[n["name"]]
            m = self.E(n["t"])[0]
            args = "".join(", " + self.E(a)[0] for a in n["args"])
            nm = ("pc_" if n.get("cached") else "pf_") + n["name"]
            return f"{nm}(st, dat, {m}{args})", self.kkind(("p", n["name"]))
        if op == "call_keyed":
            args = "".join(", " + self.E(a)[0] for a in n["args"])
            return f"gk_{n['name']}(st, dat, t{args})", self.kkind(("g", n["name"]))
        if op in ("expm1", "log1p"):                       # stable forms written by the converter
            arg = n.get("x", n.get("a"))
            if op == "expm1":
                return f"expm1_x({self.C(arg, P)})", kind
            return f"log1p_x({self.C(arg, P)})", kind
        if op in ("import", "item_ref"):
            raise NotImplementedError(f"node {op}: nested levels are stage 2")
        raise ValueError(f"node {op}")

    def dkind(self, n):
        f = self.fields[n["name"]]
        if f["dtype"] == "i64":
            return "i"
        return self.dfp(n["name"])

    def kkind(self, key):
        t = self.ctype[key]
        return {"Float64": 64, "Float32": 32, "Int64": "i", "Bool": "b"}[t]

    # ---- bodies ---------------------------------------------------------------------------------------------
    def w(self, s=""):
        self.lines.append(s)

    def body(self, fn, fname, rtype, params):
        """def fname(mut st: St, dat: Dat, t: Int64, params...) -> rtype"""
        # a body's precision (its floating locals, lets and returns) is its "p", also for an i64/bool body
        self.bfp = 64 if self.prec == "f64" else 32 if self.prec == "f32" else (64 if fn.get("p") == "d" else 32)
        self.cur_params = params.get("map", {})
        ps = "".join(f", var p_{p}: Int64" for p in params.get("names", []))
        self.w("@always_inline")
        self.w(f"def {fname}(mut st: St, dat: Dat, t: Int64{ps}) -> {rtype}:")
        self.ltype = {}
        for l in fn["locals"]:
            lt = {"f64": f"Float{self.bfp or 64}", "i64": "Int64", "bool": "Bool"}[l["type"]]
            self.ltype[l["name"]] = lt
            self.w(f"    var l_{l['name']}: {lt} = {self.zero(lt)}")
        self.rtype = rtype
        self.stmts(fn["stmts"], 1)
        self.w(f"    return {self.zero(rtype)}")
        self.w("")
        self.w("")

    def stmts(self, L, ind):
        pad = "    " * ind
        if not L:
            self.w(pad + "pass")
            return
        for s in L:
            k = s["s"]
            if k == "let":
                self.w(f"{pad}l_{s['name']} = {self.C(s['x'], self.bfp)}")
            elif k == "set_param":
                self.w(f"{pad}{self.cur_params.get(s['name'], 'p_' + s['name'])} = {self.E(s['x'])[0]}")
            elif k == "if":
                self.w(f"{pad}if {self.E(s['c'])[0]}:")
                self.stmts(s["then"], ind + 1)
                if s["else"]:
                    self.w(f"{pad}else:")
                    self.stmts(s["else"], ind + 1)
            elif k == "return":
                self.w(f"{pad}return {self.C(s['x'], self.bfp)}")
            elif k == "raise":
                self.w(f"{pad}st.err |= RAISE")
                self.w(f"{pad}if st.err_cell == 0:")
                self.w(f"{pad}    st.err_cell = {int(s['cell_id'])}")
                self.w(f"{pad}return {self.zero(self.rtype)}")
            else:
                raise ValueError(k)

    # ---- module ---------------------------------------------------------------------------------------------
    def module(self):
        S = self.S
        Q = S["quantities"]
        disc = [c["name"] for c in self.cells if c["type"] in ("i64", "bool")]
        w = self.w
        w(f"# Generated by backends/mojo/gen.py from schedule/{S['model']}.json, precision {self.prec}. Do not edit.")
        w("from std.sys import is_defined")
        w("from rt import *")
        w("from io import *")
        w("from pio import KV")
        w("")
        w(f"comptime MODEL = \"{S['model']}\"")
        w(f"comptime PREC = \"{self.prec}\"")
        w(f"comptime NQ = {len(Q)}")
        # 5a: the per-thread values, the warp tree and the warp-order adds in the build's precision (float32 in the
        # f32 build; -D RED64 restores float64); partials and totals float64 in every build
        w("comptime RES_T = " + ("DType.float64" if self.prec == "f64" else
          "DType.float64 if is_defined[\"RED64\"]() else DType.float32"))
        w("comptime RT = Scalar[RES_T]")
        w(f"comptime T = {self.T}")
        w(f"comptime P = {self.P}")
        w(f"comptime K = {len(disc)}")
        w(f"comptime DMAX = {S['month']['max_delay']}")
        w(f"comptime TIMING = {S['inputs']['timing_policies']}")
        w("")
        w("")
        w("@always_inline")
        w("def q_delay(q: Int) -> Int:")
        for q in Q:
            w(f"    if q == {q['index']}:")
            w(f"        return {q['delay']}")
        w("    return 0")
        w("")
        w("")
        for b, ty in BUF.items():
            L = self.lay[b]
            w(f"def size_{b}(R: Int) -> Int:")
            w(f"    return {L['S']} + R * {L['C']}")
            w("")
            w("")
            w(f"def materialise_{b}(src: UnsafePointer[{ty}, MutUntrackedOrigin], dst: UnsafePointer[{ty}, MutUntrackedOrigin], R: Int, rows: Int,")
            w(f"                  ordp: UnsafePointer[Int64, MutUntrackedOrigin]):")
            w(f"    \"\"\"Book rows in the device order: row n = shipped row ordp[n] mod rows (src in the shipped layout, R = P).\"\"\"")
            w(f"    for k in range({L['S']}):")
            w(f"        dst[k] = src[k]")
            w(f"    for j in range({L['C']}):")
            w(f"        for n in range(R):")
            w(f"            dst[{L['S']} + R * j + n] = src[{L['S']} + P * j + Int(ordp[n]) % rows]")
            w("")
            w("")
        # the prepared data (data-prep's folder: data/NAME.bin column-major, data.kv for scalars) -> the buffers
        w("def load_fields(dir: String) raises -> Dat:")
        w("    \"\"\"Every input field from the prepared data folder into the three buffers (R = P rows), each value")
        w("    rounded once to its buffer's precision.\"\"\"")
        w("    var d = shared_f64(size_d(P) + 1)")
        w("    var s = shared_f32(size_s(P) + 1)")
        w("    var i = shared_i64(size_i(P) + 1)")
        w("    var kv = KV(dir + \"/data.kv\")")
        for b in BUF:
            L = self.lay[b]
            for e in L["shared"]:
                f = self.fields[e["name"]]
                if e.get("scalar"):
                    get = f"kv.i(\"data_{e['name']}\")" if f["dtype"] == "i64" else f"kv.f(\"data_{e['name']}\")"
                    cv = {"d": "Float64", "s": "Float32", "i": "Int64"}[b]
                    w(f"    {b}[{e['off']}] = {cv}({get})")
                else:
                    w(f"    load_bin_{b}(dir + \"/data/{e['name']}.bin\", {b} + {e['off']}, {e['size']}, {'True' if f['dtype'] == 'i64' else 'False'})")
            for e in L["pp"]:
                f = self.fields[e["name"]]
                w(f"    load_bin_{b}(dir + \"/data/{e['name']}.bin\", {b} + {L['S']} + P * {e['C']}, P * {e['inner']}, {'True' if f['dtype'] == 'i64' else 'False'})")
        w("    return Dat(d, s, i, P)")
        w("")
        w("")
        # state
        w("struct St(Copyable, Movable):")
        w("    var row: Int")
        w("    var L: Int64")
        w("    var err: Int64")
        w("    var err_cell: Int64")
        w("    var T0: Int64")
        fields = []
        for f in self.item_fields:                          # set by the driver before each item
            ty = "Int64" if f["dtype"] == "i64" else f"Float{self.dfp(f['name'])}"
            fields.append((("ip_" if f["role"] == "item_param" else "im_") + f["name"], ty, None))
        for c in S["constants"]:
            fields.append((f"k_{c['name']}", self.ctype[('k', c['name'])], None))
        for c in self.cells:
            fields.append((f"c_{c['name']}", self.ctype[('c', c['name'])], None))
            if c["name"] in self.ring:
                fields.append((f"r_{c['name']}", self.ctype[('c', c['name'])], self.ring[c["name"]][1]))
        for f in S["pure_functions"]:
            if f.get("month_cached"):
                fields.append((f"zm_{f['name']}", "Int64", "m"))
                fields.append((f"zv_{f['name']}", self.ctype[('p', f['name'])], None))
        for nm, ty, rs in fields:
            if isinstance(rs, int):
                w(f"    var {nm}: Array[{ty}, {rs}]")
            else:
                w(f"    var {nm}: {ty}")
        w("")
        w("    def __init__(out self):")
        w("        self.row = 0")
        w("        self.L = 0")
        w("        self.err = 0")
        w("        self.err_cell = 0")
        w("        self.T0 = 0")
        for nm, ty, rs in fields:
            if isinstance(rs, int):
                w(f"        self.{nm} = Array[{ty}, {rs}](fill={self.zero(ty)})")
            elif rs == "m":
                w(f"        self.{nm} = -1")
            else:
                w(f"        self.{nm} = {self.zero(ty)}")
        w("")
        w("")
        # ring readers
        for c in self.cells:
            if c["name"] in self.ring:
                D, size = self.ring[c["name"]]
                ty = self.ctype[("c", c["name"])]
                w("@always_inline")
                if self.start:
                    w(f"def h_{c['name']}(mut st: St, m0: Int64, lat0: Int64) -> {ty}:")
                    w(f"    var m = m0 - st.T0")
                    w(f"    var lat = lat0 - st.T0")
                else:
                    w(f"def h_{c['name']}(mut st: St, m: Int64, lat: Int64) -> {ty}:")
                w(f"    if m < 0 or m > lat or lat - m > {D}:")
                w(f"        st.err |= HIST")
                w(f"        return st.r_{c['name']}[0]")
                w(f"    return st.r_{c['name']}[Int(m & {size - 1})]")
                w("")
                w("")
        # bodies
        for c in S["constants"]:
            self.body(c, f"bk_{c['name']}", self.ctype[("k", c["name"])], {})
        for c in self.cells:
            self.body(c, f"bc_{c['name']}", self.ctype[("c", c["name"])], {})
        for f in S["pure_functions"]:
            names = f["params"][1:]
            self.body(f, f"pf_{f['name']}", self.ctype[("p", f["name"])],
                      {"names": names, "map": {f["params"][0]: "t"}})
            if f.get("month_cached"):
                ty = self.ctype[("p", f["name"])]
                ps = "".join(f", p_{p}: Int64" for p in names)
                pa = "".join(f", p_{p}" for p in names)
                w("@always_inline")
                w(f"def pc_{f['name']}(mut st: St, dat: Dat, m: Int64{ps}) -> {ty}:")
                w(f"    if st.zm_{f['name']} == m:")
                w(f"        return st.zv_{f['name']}")
                w(f"    var v = pf_{f['name']}(st, dat, m{pa})")
                w(f"    st.zm_{f['name']} = m")
                w(f"    st.zv_{f['name']} = v")
                w(f"    return v")
                w("")
                w("")
        for f in S["keyed_functions"]:
            self.body(f, f"gk_{f['name']}", self.ctype[("g", f["name"])], {"names": f["params"]})
        # init
        hz = S["horizon"]
        w("@always_inline")
        w("def init_policy(mut st: St, dat: Dat, row: Int) -> Int64:")
        w("    \"\"\"The policy's constants in order, then its horizon L (BACKEND-SPEC section 4).\"\"\"")
        w("    st.row = row")
        w("    st.err = 0")
        w("    st.err_cell = 0")
        for f in S["pure_functions"]:
            if f.get("month_cached"):
                w(f"    st.zm_{f['name']} = -1")
        for c in S["constants"]:
            w(f"    st.k_{c['name']} = bk_{c['name']}(st, dat, 0)")
        hk = ("k", hz["constant"])
        conv = f"f2i(st.k_{hz['constant']})" if self.ctype[hk].startswith("Float") else f"Int64(st.k_{hz['constant']})"
        if self.start:
            w(f"    st.T0 = Int64(st.k_{self.start['constant']})")
        w(f"    var L: Int64 = 0 if st.err != 0 else {conv}")
        w(f"    if L > {self.T}:")
        w(f"        st.err |= HORIZON")
        w(f"        L = {self.T}")
        w("    st.L = L")
        w("    return L")
        w("")
        w("")
        # month
        dpos = {nm: j for j, nm in enumerate(disc)}
        lo = "st.T0" if self.start else "0"
        for guarded in (True, False):
            # month_full (speed round, bulletin 3 item 1): the same cells in the same order without the per-cell
            # month test, for a month in which every cell is in range: start + DMAX <= t0 < L (each cell's
            # t = t0 - delay with 0 <= delay <= DMAX lies in [start, L)). History and index checks stay.
            w("@always_inline")
            w(f"def {'month_step' if guarded else 'month_full'}(mut st: St, dat: Dat, t0: Int64, mut res: Array[RT, NQ],")
            w("               disc: UnsafePointer[Int64, MutUntrackedOrigin], want_disc: Bool):")
            if guarded:
                w("    \"\"\"Iteration t0: every month cell once, in order; res[q] = the quantities' values (BACKEND-SPEC 4).\"\"\"")
            else:
                w(f"    \"\"\"month_step for {lo} + DMAX <= t0 < st.L (every cell in range): no month tests.\"\"\"")
            w("    var t: Int64")
            ind = "        " if guarded else "    "
            for c in self.cells:
                nm = c["name"]
                ty = self.ctype[("c", nm)]
                w(f"    t = t0 - {c['delay']}")
                if guarded:
                    w(f"    if {'t >= st.T0' if self.start else 't >= 0'} and t < st.L:")
                w(f"{ind}st.c_{nm} = bc_{nm}(st, dat, t)")
                if nm in self.ring:
                    tt = "(t - st.T0)" if self.start else "t"
                    w(f"{ind}st.r_{nm}[Int({tt} & {self.ring[nm][1] - 1})] = st.c_{nm}")
                if nm in dpos:
                    v = f"b2i(st.c_{nm})" if ty == "Bool" else f"st.c_{nm}"
                    w(f"{ind}if want_disc:")
                    w(f"{ind}    disc[{dpos[nm]} * T + Int(t)] = {v}")
                if guarded:
                    w(f"    else:")
                    w(f"        st.c_{nm} = {self.zero(ty)}")
            for q in Q:
                ty = self.ctype[("c", q["cell"])]
                v = f"st.c_{q['cell']}"
                v = f"b2f[RES_T]({v})" if ty == "Bool" else f"RT({v})"
                if guarded:
                    w(f"    t = t0 - {q['delay']}")
                    w(f"    res[{q['index']}] = {v} if ({'t >= st.T0' if self.start else 't >= 0'} and t < st.L) else RT(0)")
                else:
                    w(f"    res[{q['index']}] = {v}")
            w("")
            w("")
        # debugging aid: every constant and current month value as float64 (drv/dump_main.mojo)
        w(f"comptime NK = {len(S['constants'])}")
        w(f"comptime NC = {len(self.cells)}")
        conv = lambda v, ty: {"Float64": v, "Float32": f"Float64({v})", "Int64": f"Float64({v})",
                              "Bool": f"b2f[DType.float64]({v})"}[ty]
        w("def dump_consts(st: St, o: UnsafePointer[Float64, MutUntrackedOrigin]):")
        for j, c in enumerate(S["constants"]):
            w(f"    o[{j}] = {conv('st.k_' + c['name'], self.ctype[('k', c['name'])])}")
        w("")
        w("")
        w("def dump_cells(st: St, o: UnsafePointer[Float64, MutUntrackedOrigin]):")
        for j, c in enumerate(self.cells):
            w(f"    o[{j}] = {conv('st.c_' + c['name'], self.ctype[('c', c['name'])])}")
        w("")
        return "\n".join(self.lines) + "\n"


def level_extras(gv, lv, top_q, report):
    """The level's item table and its interface to the driver (BACKEND-SPEC section 10): item -> close and curve,
    item parameters and imports into the item's state, the report's mkt_price."""
    closes, curves = report["closes"], report["curves"]
    params = lv["params"]
    w = []
    w.append(f"comptime NITEMS = {len(lv['items'])}")
    w.append(f"comptime NCL = {len(closes)}")
    w.append(f"comptime NCV = {len(curves)}")
    w.append(f"comptime TOPNQ = {len(top_q)}")
    vq = [q["name"] for q in lv["schedule"]["quantities"]]
    w.append(f"comptime Q_NETCF = {vq.index('net_cf')}")
    w.append(f"comptime Q_PV = {vq.index('pv_acc')}")
    for nm, vals in (("close_m", closes), ("curve_k", curves)):
        w += ["", "", "@always_inline", f"def {nm}(i: Int) -> Int64:"]
        for i, v in enumerate(vals):
            w += [f"    if i == {i}:", f"        return {v}"]
        w.append("    return 0")
    ci = [closes.index(it[params.index("valuation_month")]) for it in lv["items"]]
    kk = [curves.index(it[params.index("shock")]) for it in lv["items"]]
    for nm, vals in (("item_ci", ci), ("item_kk", kk)):
        w += ["", "", "@always_inline", f"def {nm}(it: Int) -> Int:"]
        for i, v in enumerate(vals):
            w += [f"    if it == {i}:", f"        return {v}"]
        w.append("    return 0")
    w += ["", "", "@always_inline",
          "def set_item(mut st: St, it: Int, imp: UnsafePointer[RT, MutUntrackedOrigin]):",
          "    \"\"\"Item it's parameters, and its imports: the policy's quantities at month valuation_month + 1,",
          "    captured per close in imp[close][TOPNQ] (RT), rounded once to the field's precision.\"\"\"",
          "    var ci = item_ci(it)"]
    for j, pn in enumerate(params):
        w.append(f"    st.ip_{pn} = {'close_m(ci)' if pn == 'valuation_month' else 'curve_k(item_kk(it))'}")
    for imp in lv["imports"]:
        f = gv.fields[imp["field"]]
        ty = f"Float{gv.dfp(imp['field'])}"
        w.append(f"    st.im_{imp['field']} = {ty}(imp[ci * TOPNQ + {top_q.index(imp['from_quantity'])}])")
    mp = [f for f in lv["schedule"]["keyed_functions"] if f["name"] == "mkt_price"][0]
    args = {"as_of": "as_of", "sh": "sh", "maturity_month": "mat"}
    w += ["", "", "def mkt_price(mut st: St, dat: Dat, as_of: Int64, sh: Int64, mat: Int64) -> Float64:",
          f"    return Float64(gk_mkt_price(st, dat, 0{''.join(', ' + args[a] for a in mp['params'])}))", ""]
    return "\n".join(w) + "\n"


def main():
    """gen.py SCHEDULE PREC OUT [--double a,b,c]: --double re-annotates the mixed build with that double set
    (reference/precision.py's annotate, the exporter's own rules), for the double-set search."""
    sched, prec, out = sys.argv[1], sys.argv[2], sys.argv[3]
    S = json.load(open(sched))
    dbl = None
    if "--double" in sys.argv:
        dbl = [x for x in sys.argv[sys.argv.index("--double") + 1].split(",") if x]
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reference"))
        from precision import annotate
        for sc in [S] + [lv["schedule"] for lv in S.get("levels", [])]:
            annotate(sc, dbl)
            sc.setdefault("precision", {})["double"] = dbl
    os.makedirs(out, exist_ok=True)
    allf = list(S["inputs"]["fields"])
    for lv in S.get("levels", []):
        names = {f["name"] for f in allf}
        allf += [f for f in lv["schedule"]["inputs"]["fields"] if f["name"] not in names]
    g = Gen(S, prec, allf)
    open(os.path.join(out, "model.mojo"), "w").write(g.module())
    meta = {"model": S["model"], "prec": prec, "P": g.P, "T": g.T, "layout": g.lay, "double": dbl,
            "quantities": [q["name"] for q in S["quantities"]],
            "discrete": [c["name"] for c in g.cells if c["type"] in ("i64", "bool")]}
    if S.get("levels"):
        if len(S["levels"]) != 1:
            raise NotImplementedError("more than one nested level")
        lv = S["levels"][0]
        gv = Gen(lv["schedule"], prec, allf)
        assert gv.lay == g.lay
        open(os.path.join(out, "vmodel.mojo"), "w").write(gv.module() + level_extras(gv, lv, meta["quantities"], S["report"]))
        meta["level"] = {"name": lv["name"], "items": lv["items"], "imports": lv["imports"],
                         "quantities": [q["name"] for q in lv["schedule"]["quantities"]], "T": gv.T,
                         "keyed": {f["name"]: f["params"] for f in lv["schedule"]["keyed_functions"]}}
        meta["report"] = S["report"]
    json.dump(meta, open(os.path.join(out, "layout.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
