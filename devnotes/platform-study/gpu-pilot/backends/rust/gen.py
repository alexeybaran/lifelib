"""Generator: neutral schedule (backends/schedule/<model>.json) -> one Rust model module (model.rs).

    python3 gen.py SCHEDULE.json PREC OUT_DIR        PREC = f64 | f32 | mixed

The module is plain `no_std` Rust: the same text is compiled into the CPU loop form (host crate, x86-64) and into
the GPU kernel (kernel crate, nvptx64 PTX). It reads only the schedule; it does not parse Python formulas.

What it writes (BACKEND-SPEC sections 4 to 7):
  St          the per-policy state: constants, current month values, rings (fixed-size arrays), month caches, flags
  D           the data: raw addresses of the arrays and the bits of the scalars (#[repr(C)], same layout on host and
              device), and the row stride (P for the shipped rows, N for a materialised book)
  init()      the constants in order, then the horizon L (HORIZON rule)
  step()      one month t0: every month cell once, in order, ring write after the cell, delays; the quantities' values
  disc()      the discrete (i64/bool) month cells, for discrete_shipped.bin
  one function per constant, month cell, pure function and keyed function
The includer provides `powr64`/`powr32` (the platform's pow: glibc on the CPU, the libm crate on the GPU) and the
built-ins of rt.
"""
import json, os, sys

PREC = None
DOUBLE = set()
# f32 build switches (the new behaviour is the default): RB_RED_F64=1 keeps float64 quantity values and a float64
# block reduction; RB_ROUND_F64=1 computes round(x, n) and round(x) in binary64 as before
RED32 = os.environ.get("RB_RED_F64") != "1"
ROUND32 = os.environ.get("RB_ROUND_F64") != "1"


def ident(s):
    return s.replace(".", "_")


class G:
    def __init__(self, S, prec, level=None, top=None):
        self.S, self.prec = S, prec
        self.level, self.top = level, top
        # a nested level's item parameters and imports are inputs set per item: state fields, not data
        self.itemf = {f["name"]: f for f in S["inputs"]["fields"] if f["role"] in ("item_param", "import")}
        S = dict(S)
        S["inputs"] = dict(S["inputs"])
        S["inputs"]["fields"] = [f for f in S["inputs"]["fields"] if f["name"] not in self.itemf]
        self.S = S
        self.start = S["month"].get("start", {}).get("constant")
        self.fields = {f["name"]: f for f in S["inputs"]["fields"]}
        self.dbl = set(S.get("precision", {}).get("double", []))
        self.pure = {f["name"]: f for f in S["pure_functions"]}
        self.keyed = {f["name"]: f for f in S["keyed_functions"]}
        self.rings = {c["name"]: (c["ring_depth"], c["ring_size"]) for c in S["month"]["cells"] if "ring_size" in c}
        self.cells = {c["name"]: c for c in S["month"]["cells"]}
        self.consts = {c["name"]: c for c in S["constants"]}
        # data fields: index into d.a (arrays) or d.s (scalars)
        self.arr, self.sca = {}, {}
        for f in S["inputs"]["fields"]:
            if f["role"] == "scalar":
                self.sca[f["name"]] = len(self.sca)
            else:
                self.arr[f["name"]] = len(self.arr)
        self.out = []
        self.bt = None     # the current body's value type

    # ---- types -------------------------------------------------------------------------------------------
    def fty(self, p):
        if self.prec == "f64": return "f64"
        if self.prec == "f32": return "f32"
        return "f64" if p == "d" else "f32"

    def ty(self, n):
        """Rust type of a node or body."""
        t = n["type"]
        if t == "f64": return self.fty(n.get("p"))
        return {"i64": "i64", "bool": "bool"}[t]

    def field_ty(self, name):
        f = self.fields[name]
        if f["dtype"] == "i64": return "i64"
        if self.prec == "f64": return "f64"
        if self.prec == "f32": return "f32"
        return "f64" if name in self.dbl else "f32"

    def field_ty_any(self, name, f):
        if f.get("dtype", "f64") == "i64": return "i64"
        if self.prec == "f64": return "f64"
        if self.prec == "f32": return "f32"
        return "f64" if name in self.dbl else "f32"

    @staticmethod
    def zero(t):
        return {"f64": "0.0_f64", "f32": "0.0_f32", "i64": "0_i64", "bool": "false"}[t]

    def conv(self, code, have, want):
        if have == want or want is None or have not in ("f32", "f64"):
            return code
        return f"(({code}) as {want})"

    def C(self, n, want):
        """child n, converted to the floating type `want` if it differs"""
        return self.conv(self.E(n), self.ty(n), want)

    # ---- expressions ---------------------------------------------------------------------------------------
    def lit_f(self, v, t):
        if isinstance(v, str):
            x = {"nan": "NAN", "inf": "INFINITY", "-inf": "NEG_INFINITY"}[v]
            return f"core::{t}::{x}"
        r = repr(float(v))
        if "e" not in r and "." not in r and "inf" not in r and "nan" not in r:
            r += ".0"
        if t == "f64":
            return f"({r}_f64)"
        return f"(({r}_f64) as f32)"            # decimal -> binary64 -> binary32, as the reference rounds it

    def E(self, n):
        op, ty = n["op"], n["type"]
        T = self.ty(n)
        E, C = self.E, self.C
        if op == "const":
            v = n["value"]
            if ty == "f64": return self.lit_f(v, T)
            if ty == "i64": return f"({int(v)}_i64)"
            return "true" if v else "false"
        if op == "local": return f"l_{n['name']}"
        if op == "param": return f"p_{n['name']}"
        if op == "month": return "t"
        if op == "cast":
            x, frm = E(n["x"]), self.ty(n["x"])
            if ty == "f64":
                if frm == "bool": return f"(({x}) as i64 as {T})"
                return f"(({x}) as {T})"
            if ty == "i64":
                return f"(({x}) as i64)"            # f -> i64 truncates toward zero, NaN -> 0, saturates
            raise ValueError("cast to bool")
        if op in ("add", "sub") and ty == "f64":
            # a multiply feeding an add or subtract: cfma_T(x, y, c), which each includer defines: unfused x * y + c
            # in the CPU loop form (contraction off, rule R1); a fused multiply-add in the GPU kernel and its CPU run
            # (contraction on, as a device compiler's default, rule R2). Operands are evaluated left to right.
            a, b = n["a"], n["b"]
            fa = a["op"] == "mul" and self.ty(a) == T
            fb = b["op"] == "mul" and self.ty(b) == T
            if fa:
                c = C(b, T) if op == "add" else f"(-{C(b, T)})"
                return (f"{{ let x_ = {C(a['a'], T)}; let y_ = {C(a['b'], T)}; let c_ = {c}; "
                        f"cfma_{T}(x_, y_, c_) }}")
            if fb:
                x = f"{C(b['a'], T)}" if op == "add" else f"(-{C(b['a'], T)})"
                return (f"{{ let c_ = {C(a, T)}; let x_ = {x}; let y_ = {C(b['b'], T)}; "
                        f"cfma_{T}(x_, y_, c_) }}")
        if op in ("add", "sub", "mul"):
            if ty == "f64":
                s = {"add": "+", "sub": "-", "mul": "*"}[op]
                return f"({C(n['a'], T)} {s} {C(n['b'], T)})"
            return f"({E(n['a'])}).wrapping_{op}({E(n['b'])})"
        if op == "div":
            return f"({C(n['a'], T)} / {C(n['b'], T)})"
        if op == "div_checked":
            return f"{{ let a_ = {C(n['a'], T)}; let b_ = {C(n['b'], T)}; divc_{T}(&mut st.err, a_, b_) }}"
        if op in ("floordiv", "mod"):
            fn = {"floordiv": "fdiv", "mod": "fmodp"}[op] if ty == "f64" else {"floordiv": "idiv", "mod": "imod"}[op]
            fn = f"{fn}_{T}" if ty == "f64" else fn
            a = C(n["a"], T) if ty == "f64" else E(n["a"])
            b = C(n["b"], T) if ty == "f64" else E(n["b"])
            return f"{{ let a_ = {a}; let b_ = {b}; {fn}(&mut st.err, a_, b_) }}"
        if op == "pow":
            if ty == "f64":
                return f"{{ let a_ = {C(n['a'], T)}; let b_ = {C(n['b'], T)}; pypow_{T}(&mut st.err, a_, b_) }}"
            return f"{{ let a_ = {E(n['a'])}; let b_ = {E(n['b'])}; ipow(&mut st.err, a_, b_) }}"
        if op == "expm1":                       # exp(x) - 1, the platform's stable function
            return f"expm1_{T}({C(n['x'], T)})"
        if op == "log1p":                       # log(1 + x), native: no flag (NaN below -1, -inf at -1)
            return f"log1p_{T}({C(n['x'], T)})"
        if op == "neg":
            if ty == "f64": return f"(-{C(n['x'], T)})"
            return f"({E(n['x'])}).wrapping_neg()"
        if op == "not": return f"(!{E(n['x'])})"
        if op in ("and", "or"):
            j = " && " if op == "and" else " || "
            return "(" + j.join(E(a) for a in n["args"]) + ")"
        if op in ("eq", "ne", "lt", "le", "gt", "ge"):
            ta, tb = self.ty(n["a"]), self.ty(n["b"])
            w = None
            if ta in ("f32", "f64") and tb in ("f32", "f64"):
                w = "f64" if "f64" in (ta, tb) else "f32"
            s = {"eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}[op]
            return f"({C(n['a'], w)} {s} {C(n['b'], w)})"
        if op == "select":
            if ty == "f64":
                return f"(if {E(n['c'])} {{ {C(n['a'], T)} }} else {{ {C(n['b'], T)} }})"
            return f"(if {E(n['c'])} {{ {E(n['a'])} }} else {{ {E(n['b'])} }})"
        if op in ("max", "min"):
            a = C(n["a"], T) if ty == "f64" else E(n["a"])
            b = C(n["b"], T) if ty == "f64" else E(n["b"])
            s = ">" if op == "max" else "<"
            return f"{{ let a_ = {a}; let b_ = {b}; if b_ {s} a_ {{ b_ }} else {{ a_ }} }}"
        if op == "abs":
            if ty == "f64": return f"fabs_{T}({C(n['x'], T)})"
            return f"({E(n['x'])}).wrapping_abs()"
        if op == "round_n" and T == "f32" and ROUND32:
            return (f"{{ let x_ = {self.conv(E(n['x']), self.ty(n['x']), 'f32')}; let n_ = {E(n['n'])}; "
                    f"round_n_f32(&mut st.err, x_, n_) }}")
        if op == "round_n":
            return (f"{{ let x_ = {self.conv(E(n['x']), self.ty(n['x']), 'f64')}; let n_ = {E(n['n'])}; "
                    f"(round_n(&mut st.err, x_, n_) as {T}) }}")
        if op == "round_i":
            if self.ty(n["x"]) == "f32" and ROUND32:
                return f"{{ let x_ = {E(n['x'])}; round_i_f32(&mut st.err, x_) }}"
            return f"{{ let x_ = {self.conv(E(n['x']), self.ty(n['x']), 'f64')}; round_i(&mut st.err, x_) }}"
        if op == "data_scalar":
            if n["name"] in self.itemf: return f"st.ip_{n['name']}"
            return f"ds_{n['name']}(d)"
        if op == "data_policy":
            if n["name"] in self.itemf: return f"st.im_{n['name']}"
            return f"dp_{n['name']}(d, st.row)"
        if op == "data_table":
            idx = [E(i) for i in n["idx"]]
            lets = "".join(f"let i{k}_ = {x}; " for k, x in enumerate(idx))
            args = "".join(f", i{k}_" for k in range(len(idx)))
            return f"{{ {lets}dt_{n['name']}(&mut st.err, d, st.row{args}) }}"
        if op == "const_ref": return f"st.k_{n['name']}"
        if op == "cur": return f"st.c_{n['name']}"
        if op == "hist":
            if self.start is None:
                return f"{{ let m_ = {E(n['t'])}; h_{n['name']}(st, t + ({int(n['shift'])}_i64), m_) }}"
            return (f"{{ let m_ = {E(n['t'])} - st.t0s; "
                    f"h_{n['name']}(st, t + ({int(n['shift'])}_i64) - st.t0s, m_) }}")
        if op == "call_pure":
            nm = n["name"]
            args = [E(a) for a in n["args"]]
            lets = "".join(f"let a{k}_ = {x}; " for k, x in enumerate(args))
            al = "".join(f", a{k}_" for k in range(len(args)))
            f = f"pc_{nm}" if n["cached"] else f"p_{nm}"
            return f"{{ let m_ = {E(n['t'])}; {lets}{f}(st, d, m_{al}) }}"
        if op == "call_keyed":
            args = [E(a) for a in n["args"]]
            lets = "".join(f"let a{k}_ = {x}; " for k, x in enumerate(args))
            al = "".join(f", a{k}_" for k in range(len(args)))
            return f"{{ {lets}k_{n['name']}(st, d, t{al}) }}"
        raise ValueError(f"node {op}")

    # ---- statements --------------------------------------------------------------------------------------
    def stmts(self, L, ind):
        o = []
        for s in L:
            k = s["s"]
            if k == "let":
                o.append(f"{ind}l_{s['name']} = {self.C(s['x'], self.lty[s['name']])};")
            elif k == "set_param":
                o.append(f"{ind}p_{s['name']} = {self.E(s['x'])};")
            elif k == "if":
                o.append(f"{ind}if {self.E(s['c'])} {{")
                o += self.stmts(s["then"], ind + "    ")
                o.append(f"{ind}}} else {{")
                o += self.stmts(s["else"], ind + "    ")
                o.append(f"{ind}}}")
            elif k == "return":
                o.append(f"{ind}return {self.C(s['x'], self.bt)};")
            elif k == "raise":
                o.append(f"{ind}st.err |= RAISE; if st.err_cell == 0 {{ st.err_cell = {int(s['cell_id'])}; }} "
                         f"return {self.zero(self.bt)};")
            else:
                raise ValueError(k)
        return o

    INL = ("#[cfg_attr(target_arch = \"nvptx64\", inline)] "
           "#[cfg_attr(not(target_arch = \"nvptx64\"), inline(always))]")

    def inl(self):
        """the bodies' inline attribute: forced on the CPU (speed round; RB_INLINE=hint restores #[inline]),
        the plain hint for the kernel (nvptx), unchanged there"""
        return "#[inline]" if os.environ.get("RB_INLINE") == "hint" else self.INL

    def body(self, fn, name, params, month):
        """one Rust function for a body; `month` is the body's month expression (None: the parameter t)"""
        self.bt = self.ty(fn)
        self.lty = {}
        for l in fn["locals"]:
            self.lty[l["name"]] = self.fty(fn.get("p")) if l["type"] == "f64" else l["type"]
        o = ["#[allow(unreachable_code, unused_mut, unused_variables, unused_assignments, unused_parens, "
             "unused_braces, non_snake_case, clippy::all)]",
             self.inl(),
             f"pub fn {name}(st: &mut St, d: &D{params}) -> {self.bt} {{"]
        if month is not None:
            o.append(f"    let t: i64 = {month};")
        for l in fn["locals"]:
            o.append(f"    let mut l_{l['name']}: {self.lty[l['name']]} = {self.zero(self.lty[l['name']])};")
        o += self.stmts(fn["stmts"], "    ")
        o.append(f"    {self.zero(self.bt)}")
        o.append("}")
        return o

    # ---- the module ----------------------------------------------------------------------------------------
    def run(self):
        S = self.S
        o = self.out
        Q = S["quantities"]
        disc = [c for c in S["month"]["cells"] if c["type"] in ("i64", "bool")]
        o.append(f"// generated by backends/rust/gen.py from schedule/{S['model']}.json, precision {self.prec}")
        o.append(f"pub const MODEL: &str = {json.dumps(S['model'])};")
        o.append(f"pub const PREC: &str = {json.dumps(self.prec)};")
        o.append(f"pub const NQ: usize = {len(Q)};")
        # f32 build: quantity values leave step() in float32 and are reduced in float32 within a block (switch
        # RB_RED_F64=1 restores float64 values and a float64 block reduction)
        red32 = self.prec == "f32" and RED32
        self.qt = "f32" if red32 else "f64"
        o.append(f"pub type QT = {self.qt};")
        o.append(f"pub const RED32: bool = {'true' if red32 else 'false'};")
        o.append(f"pub const T: i64 = {S['inputs']['T']};")
        o.append(f"pub const P: usize = {S['inputs']['points']};")
        o.append(f"pub const TIMING: usize = {S['inputs'].get('timing_policies', 0)};")
        # the range proof of step_full and the totals-only loop rests on every delay being at most DMAX
        dm = S['month']['max_delay']
        assert all(0 <= c["delay"] <= dm for c in S["month"]["cells"]), "a cell delay above max_delay"
        assert all(0 <= q["delay"] <= dm for q in Q) and all(0 <= c["delay"] <= dm for c in disc), "an output delay above max_delay"
        o.append(f"pub const DMAX: i64 = {S['month']['max_delay']};")
        o.append(f"pub const QDELAY: [i64; NQ] = [{', '.join(str(q['delay']) + '_i64' for q in Q)}];")
        o.append(f"pub const NK: usize = {len(disc)};")
        o.append(f"pub const KDELAY: [i64; NK] = [{', '.join(str(c['delay']) + '_i64' for c in disc)}];")
        o.append(f"pub const NA: usize = {len(self.arr)};")
        o.append(f"pub const NS: usize = {len(self.sca)};")
        if "levels" in S:                       # the policy level of a nested model: what the host needs
            lv, rep_ = S["levels"][0], S["report"]
            qn = [q["name"] for q in Q]
            o.append(f"pub const CLOSES: [i64; {len(rep_['closes'])}] = [{', '.join(str(x) for x in rep_['closes'])}];")
            o.append(f"pub const CURVES: [i64; {len(rep_['curves'])}] = [{', '.join(str(x) for x in rep_['curves'])}];")
            o.append(f"pub const NITEMS: usize = {len(lv['items'])};")
            o.append("pub const ITEMS: [(i64, i64); NITEMS] = [" + ", ".join(f"({a}, {b})" for a, b in lv["items"]) + "];")
            o.append(f"pub const NI: usize = {len(lv['imports'])};")
            o.append("pub const IMPORT_Q: [usize; NI] = [" + ", ".join(str(qn.index(i["from_quantity"])) for i in lv["imports"]) + "];")
        if self.level is not None:              # an item level: set an item's parameters and imports
            lv = self.level
            vq = [q["name"] for q in Q]
            o.append(f"pub const Q_PV: usize = {vq.index('pv_acc')};")
            o.append(f"pub const Q_CF: usize = {vq.index('net_cf')};")
            o.append(f"pub const NI: usize = {len(lv['imports'])};")
            o.append("#[inline(always)]\npub fn set_item(st: &mut St, " + ", ".join(f"p{j}: i64" for j in range(len(lv["params"]))) + ", imp: &[f64; NI]) {")
            for j, pn in enumerate(lv["params"]):
                o.append(f"    st.ip_{pn} = p{j};")
            for j, im in enumerate(lv["imports"]):
                t = self.field_ty_any(im["field"], self.itemf[im["field"]])
                o.append(f"    st.im_{im['field']} = imp[{j}] as {t};")
            o.append("}")
        # field table for the host: (name, role, kind, shape); role 0 scalar 1 policy 2 table 3 per-policy table;
        # kind 0 f64, 1 f32, 2 i64
        o.append("pub const FIELDS: &[(&str, u8, u8, &[usize])] = &[")
        for f in S["inputs"]["fields"]:
            if f["role"] == "scalar": role = 0
            elif f["role"] == "policy": role = 1
            else: role = 3 if f.get("per_policy") else 2
            kind = {"f64": 0, "f32": 1, "i64": 2}[self.field_ty(f["name"])]
            o.append(f"    ({json.dumps(f['name'])}, {role}, {kind}, &[{', '.join(str(x) for x in f.get('shape', []))}]),")
        o.append("];")
        o.append("#[repr(C)]\n#[derive(Clone, Copy)]\npub struct D { pub a: [u64; NA], pub s: [u64; NS], pub stride: u64 }")
        # data accessors
        for f in S["inputs"]["fields"]:
            nm, t = f["name"], self.field_ty(f["name"])
            if f["role"] == "scalar":
                i = self.sca[nm]
                x = {"f64": f"f64::from_bits(d.s[{i}])", "f32": f"f32::from_bits(d.s[{i}] as u32)",
                     "i64": f"(d.s[{i}] as i64)"}[t]
                o.append(f"#[inline(always)] pub fn ds_{nm}(d: &D) -> {t} {{ {x} }}")
            elif f["role"] == "policy":
                i = self.arr[nm]
                o.append(f"#[inline(always)] pub fn dp_{nm}(d: &D, row: usize) -> {t} "
                         f"{{ unsafe {{ *((d.a[{i}] as *const {t}).add(row)) }} }}")
            else:
                i = self.arr[nm]
                shape = f["shape"]
                pp = bool(f.get("per_policy"))
                dims = shape[1:] if pp else shape
                ps = "".join(f", i{k}: i64" for k in range(len(dims)))
                lines = [f"#[allow(unused_variables)] #[inline(always)] pub fn dt_{nm}(err: &mut u32, d: &D, row: usize{ps}) -> {t} {{"]
                for k, s in enumerate(dims):
                    lines.append(f"    let i{k} = ix(err, i{k}, {s});")
                off, stride = [], 1
                for k, s in enumerate(dims):
                    off.append(f"{stride} * i{k}")
                    stride *= s
                offs = " + ".join(off) if off else "0"
                if pp:
                    lines.append(f"    let o = row + (d.stride as usize) * ({offs});")
                else:
                    lines.append(f"    let o = {offs};")
                lines.append(f"    unsafe {{ *((d.a[{i}] as *const {t}).add(o)) }}")
                lines.append("}")
                o += lines
        # state
        o.append("#[allow(non_snake_case)]\n#[repr(C)]\npub struct St {")
        o.append("    pub row: usize, pub err: u32, pub err_cell: i64, pub L: i64, pub t0s: i64,")
        init = ["row: 0", "err: 0", "err_cell: 0", "L: 0", "t0s: 0"]
        for nm, f in self.itemf.items():
            if f["role"] == "item_param":
                t = "i64" if f.get("dtype", "i64") == "i64" else self.field_ty_any(nm, f)
                o.append(f"    pub ip_{nm}: {t},")
            else:
                t = self.field_ty_any(nm, f)
                o.append(f"    pub im_{nm}: {t},")
            init.append(f"{'ip' if f['role'] == 'item_param' else 'im'}_{nm}: {self.zero(t)}")
        for c in S["constants"]:
            t = self.ty(c)
            o.append(f"    pub k_{c['name']}: {t},")
            init.append(f"k_{c['name']}: {self.zero(t)}")
        for c in S["month"]["cells"]:
            t = self.ty(c)
            o.append(f"    pub c_{c['name']}: {t},")
            init.append(f"c_{c['name']}: {self.zero(t)}")
            if c["name"] in self.rings:
                rs = self.rings[c["name"]][1]
                o.append(f"    pub r_{c['name']}: [{t}; {rs}],")
                init.append(f"r_{c['name']}: [{self.zero(t)}; {rs}]")
        for f in S["pure_functions"]:
            if f.get("month_cached"):
                t = self.ty(f)
                o.append(f"    pub zm_{f['name']}: i64, pub zv_{f['name']}: {t},")
                init += [f"zm_{f['name']}: i64::MIN", f"zv_{f['name']}: {self.zero(t)}"]
        o.append("}")
        o.append("impl St {\n    pub const fn new() -> St { St { " + ", ".join(init) + " } }\n}")
        # rings
        for nm, (D, size) in self.rings.items():
            t = self.ty(self.cells[nm])
            o.append(f"#[inline(always)] pub fn h_{nm}(st: &mut St, lat: i64, m: i64) -> {t} {{")
            o.append(f"    if m < 0 || m > lat || lat - m > {D} {{ st.err |= HIST; return st.r_{nm}[0]; }}")
            o.append(f"    st.r_{nm}[(m & {size - 1}) as usize]")
            o.append("}")
        # bodies
        for c in S["constants"]:
            o += self.body(c, f"c_{c['name']}", "", "0_i64")
        for c in S["month"]["cells"]:
            o += self.body(c, f"m_{c['name']}", ", t: i64", None)
        for f in S["pure_functions"]:
            ps = ", t: i64" + "".join(f", mut p_{p}: i64" for p in f["params"][1:])
            o += self.body(f, f"p_{f['name']}", ps, None)
            if f.get("month_cached"):
                t = self.ty(f)
                ps2 = "".join(f", p_{p}: i64" for p in f["params"][1:])
                al = "".join(f", p_{p}" for p in f["params"][1:])
                o.append(self.inl() + f" pub fn pc_{f['name']}(st: &mut St, d: &D, t: i64{ps2}) -> {t} {{")
                o.append(f"    if st.zm_{f['name']} == t {{ return st.zv_{f['name']}; }}")
                o.append(f"    let v = p_{f['name']}(st, d, t{al}); st.zm_{f['name']} = t; st.zv_{f['name']} = v; v")
                o.append("}")
        for f in S["keyed_functions"]:
            ps = ", t: i64" + "".join(f", mut p_{p}: i64" for p in f["params"])
            o += self.body(f, f"k_{f['name']}", ps, None)
        # init
        hz = S["horizon"]
        o.append("#[allow(non_snake_case)]")
        o.append("#[inline(always)]")
        o.append("pub fn init(st: &mut St, d: &D, row: usize) -> i64 {")
        o.append("    st.row = row; st.err = 0; st.err_cell = 0;")
        for f in S["pure_functions"]:
            if f.get("month_cached"):
                o.append(f"    st.zm_{f['name']} = i64::MIN;")
        for c in S["constants"]:
            o.append(f"    st.k_{c['name']} = c_{c['name']}(st, d);")
        o.append(f"    let mut L: i64 = if st.err != 0 {{ 0 }} else {{ (st.k_{hz['constant']}) as i64 }};")
        o.append("    if L > T { st.err |= HORIZON; L = T; }")
        o.append(f"    st.t0s = {('st.k_' + self.start) if self.start else '0'};")
        o.append("    st.L = L;\n    L\n}")
        # step
        o.append("#[allow(non_snake_case, unused_parens)]")
        o.append("#[inline(always)]")
        o.append("pub fn step(st: &mut St, d: &D, t0: i64, out: &mut [QT; NQ]) {")
        o.append("    let L = st.L;")
        for c in S["month"]["cells"]:
            nm, t = c["name"], self.ty(c)
            ring = ""
            if nm in self.rings:
                ring = f" st.r_{nm}[((t - st.t0s) & {self.rings[nm][1] - 1}) as usize] = v;"
            o.append(f"    {{ let t = t0 - {c['delay']}; let v = if t >= st.t0s && t < L {{ let v = m_{nm}(st, d, t);{ring} v }} "
                     f"else {{ {self.zero(t)} }}; st.c_{nm} = v; }}")
        o += self.outs(Q)
        o.append("}")
        # step_full: the same step for a month t0 with every cell in range (t0s + DMAX <= t0 < L), so the
        # per-cell range guard is left out (loop structure only: the same cells in the same order)
        o.append("#[allow(non_snake_case, unused_parens)]")
        o.append("#[inline(always)]")
        o.append("#[allow(dead_code)]")
        o.append("pub fn step_full(st: &mut St, d: &D, t0: i64, out: &mut [QT; NQ]) {")
        for c in S["month"]["cells"]:
            nm = c["name"]
            ring = ""
            if nm in self.rings:
                ring = f" st.r_{nm}[((t - st.t0s) & {self.rings[nm][1] - 1}) as usize] = v;"
            o.append(f"    {{ let t = t0 - {c['delay']}; let v = m_{nm}(st, d, t);{ring} st.c_{nm} = v; }}")
        o += self.outs(Q)
        o.append("}")
        # discrete
        o.append("#[inline(always)]\npub fn disc(st: &St, out: &mut [i64; NK]) {")
        for k, c in enumerate(disc):
            x = f"st.c_{c['name']}"
            o.append(f"    out[{k}] = ({x}) as i64;")
        o.append("}")
        return "\n".join(o) + "\n"

    def outs(self, Q):
        o = []
        for q in Q:
            t = self.ty(self.cells[q["cell"]])
            x = f"st.c_{q['cell']}"
            qt = self.qt
            x = {"bool": f"(if {x} {{ 1.0 }} else {{ 0.0 }})", "i64": f"({x} as {qt})", "f32": f"({x} as {qt})",
                 "f64": f"({x} as {qt})"}[t]
            o.append(f"    out[{q['index']}] = {x};")
        return o


def main():
    """gen.py SCHEDULE PREC OUT [--double a,b,...]: writes OUT/model.rs (the top level) and, for a schedule with
    levels, OUT/level.rs (levels[0]). --double: the mixed build's double set in place of the schedule's (the nodes'
    "p" re-annotated by backends/reference/precision.py, the reference's own rules)."""
    sched, prec, out = sys.argv[1], sys.argv[2], sys.argv[3]
    dbl = None
    if "--double" in sys.argv:
        dbl = [x for x in sys.argv[sys.argv.index("--double") + 1].split(",") if x]
    S = json.load(open(sched))
    parts = [("model.rs", S, None)]
    if "levels" in S:
        parts.append(("level.rs", S["levels"][0]["schedule"], S["levels"][0]))
    os.makedirs(out, exist_ok=True)
    lines = {}
    for fn, sc, lv in parts:
        if dbl is not None:
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reference"))
            from precision import annotate
            annotate(sc, dbl)
            sc.setdefault("precision", {})["double"] = list(dbl)
        src = G(sc, prec, level=lv).run()
        with open(os.path.join(out, fn), "w") as f:
            f.write(src)
        lines[fn] = src.count("\n")
    print(json.dumps({"lines": lines, "double": dbl}))


if __name__ == "__main__":
    main()
