"""Generator (build time only): backends/schedule/<model>.json -> the model's bodies (BACKEND-SPEC 4-7) and the
metadata the C++ host needs.

    python3 gen.py MODEL PREC OUTDIR        PREC: f64 | f32 | mixed;  writes OUTDIR/model.h and OUTDIR/meta.h

model.h is the same text for the CPU loop form (compiled as C++ by g++ into the host program), for the GPU kernel
(kernel.cu includes it, PILOT_GPU defined: bodies become __device__) and for the CPU check of the GPU form (the
host's shim). It is in the common subset of C and C++: plain functions, structs, arrays, a typedef per precision. It defines: the Book (one pointer per data field, in schedule order, then nrows), the
State (constants, current month cells, rings, caches, flags), one function per body, PolInit (constants and the
horizon) and Month (one iteration t0 of the month loop), and Disc (the discrete cells of one iteration).
Nothing here knows a model: it reads the schedule only.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCHED = os.path.join(HERE, '..', 'schedule')
ERR = {'INDEX': 1, 'DIV0': 2, 'POW': 4, 'RAISE': 8, 'HIST': 16, 'HORIZON': 32, 'ROUND': 64}


def load(model):
    path = os.path.join(SCHED, f'{model}.json')
    with open(path) as f:
        S = json.load(f)
    S['_dir'] = os.path.normpath(os.path.join(os.path.dirname(path), S['inputs']['dir']))
    return S


class Gen:
    def __init__(self, S, prec, px='', double=None):
        """px: a prefix for every generated name (a nested level is generated beside the top level, 'v_').
        double: the mixed build's double set in place of the schedule's (its nodes' "p" re-annotated)."""
        self.S, self.prec, self.px = S, prec, px
        if double is not None:
            sys.path.insert(0, os.path.join(HERE, '..', 'reference'))
            from precision import annotate
            annotate(S, list(double))
            self.double = set(double)
        else:
            self.double = set(S.get('precision', {}).get('double') or [])
        self.fields = {f['name']: f for f in S['inputs']['fields']}
        self.rings = {c['name']: (c['ring_depth'], c['ring_size']) for c in S['month']['cells']
                      if c.get('ring_size')}
        self.pure = {f['name']: f for f in S['pure_functions']}
        self.keyed = {f['name']: f for f in S['keyed_functions']}
        self.cells = {c['name']: c for c in S['month']['cells']}
        self.consts = {c['name']: c for c in S['constants']}
        self.cached = {f['name'] for f in S['pure_functions'] if f.get('month_cached')}

    # ---- precision (BACKEND-SPEC 2a): 'd' binary64, 'r' binary32 ---------------------------------------
    def fp(self, n):
        if n['type'] != 'f64':
            return None
        if self.prec == 'f64':
            return 'd'
        if self.prec == 'f32':
            return 'r'
        return 'd' if n.get('p') == 'd' else 'r'

    def var_fp(self, name):
        if self.prec == 'f64':
            return 'd'
        if self.prec == 'f32':
            return 'r'
        return 'd' if name in self.double else 'r'

    @staticmethod
    def ctype(ty, fp):
        return {'i64': 'i64', 'bool': 'int'}.get(ty) or ('double' if fp == 'd' else 'float')

    def body_ctype(self, fn):
        return self.ctype(fn['type'], self.fp(fn))

    def conv(self, code, have, want):
        if have is None or want is None or have == want:
            return code
        return f'((double)({code}))' if want == 'd' else f'((float)({code}))'

    def C(self, n, want):
        return self.conv(self.E(n), self.fp(n), want)

    # ---- expressions (BACKEND-SPEC 6) ---------------------------------------------------------------------
    def E(self, n):
        op, ty = n['op'], n['type']
        P = self.fp(n)
        F = lambda k: self.C(n[k], P)
        G = lambda k: self.E(n[k])
        suf = {'d': 'd', 'r': 'r', None: 'i'}[P]
        if op == 'const':
            v = n['value']
            if ty == 'f64':
                if isinstance(v, str):
                    lit = {'nan': 'NAN', 'inf': 'INFINITY', '-inf': '(-INFINITY)'}[v]
                else:
                    lit = repr(float(v))
                    if lit in ('inf', '-inf', 'nan'):
                        lit = {'inf': 'INFINITY', '-inf': '(-INFINITY)', 'nan': 'NAN'}[lit]
                    elif 'e' not in lit and '.' not in lit:
                        lit += '.0'
                return f'((double){lit})' if P == 'd' else f'((float)((double){lit}))'
            if ty == 'bool':
                return '1' if v else '0'
            v = int(v)
            return '((i64)(-9223372036854775807LL-1))' if v == -2 ** 63 else f'((i64){v}LL)'
        if op == 'local':
            return f'l_{n["name"]}'
        if op == 'param':
            return f'p_{n["name"]}'
        if op == 'month':
            return 't'
        if op == 'cast':
            frm = n['x']['type']
            x = self.E(n['x'])
            if ty == 'f64':
                return f'(({self.ctype("f64", P)})({x}))'
            if ty == 'i64':
                if frm == 'f64' and self.fp(n['x']) == 'r':
                    return f'f2i_r({x})'                 # 5b: a binary32 value to i64 without binary64
                return f'f2i((double)({x}))' if frm == 'f64' else f'((i64)({x}))'
            raise ValueError('cast to bool')
        if op in ('add', 'sub', 'mul'):
            sym = {'add': '+', 'sub': '-', 'mul': '*'}[op]
            if ty == 'f64':
                return f'({F("a")} {sym} {F("b")})'
            return f'((i64)((u64)({G("a")}) {sym} (u64)({G("b")})))'
        if op == 'div':
            return f'({F("a")} / {F("b")})'
        if op == 'div_checked':
            return f'divc_{suf}(s, {F("a")}, {F("b")})'
        if op in ('floordiv', 'mod'):
            a, b = (F('a'), F('b')) if P else (G('a'), G('b'))
            return f'{op}_{suf}(s, {a}, {b})'
        if op == 'pow':
            if ty == 'f64':
                return f'pow_{suf}(s, {F("a")}, {F("b")})'
            return f'ipow_i(s, {G("a")}, {G("b")})'
        if op == 'neg':
            if ty == 'f64':
                return f'(-({F("x")}))'
            return f'((i64)(0ULL - (u64)({G("x")})))'
        if op == 'not':
            return f'(!({G("x")}))'
        if op in ('and', 'or'):
            sym = ' && ' if op == 'and' else ' || '
            return '(' + sym.join(f'({self.E(a)})' for a in n['args']) + ')'
        if op in ('eq', 'ne', 'lt', 'le', 'gt', 'ge'):
            fa, fb = self.fp(n['a']), self.fp(n['b'])
            w = ('d' if 'd' in (fa, fb) else 'r') if fa and fb else None
            sym = {'eq': '==', 'ne': '!=', 'lt': '<', 'le': '<=', 'gt': '>', 'ge': '>='}[op]
            return f'({self.C(n["a"], w)} {sym} {self.C(n["b"], w)})'
        if op == 'select':
            a, b = (F('a'), F('b')) if P else (G('a'), G('b'))
            return f'(({G("c")}) ? ({a}) : ({b}))'
        if op in ('max', 'min'):
            a, b = (F('a'), F('b')) if P else (G('a'), G('b'))
            fn = f'{op}_{suf}' if P else ('max_i' if op == 'max' else 'min_i')
            return f'{fn}({a}, {b})'
        if op == 'expm1':                            # stable form of exp(x) - 1: native maths (BACKEND-SPEC 6, 6b)
            return f'expm1_{suf}({F("x")})'
        if op == 'log1p':                            # log(1 + x): native; x < -1 sets POW and gives 0
            return f'log1p_{suf}(s, {F("x")})'
        if op == 'abs':
            if ty == 'f64':
                return f'fabs_{suf}({F("x")})'
            return f'abs_i({G("x")})'
        if op == 'round_n':                          # in the build's precision (5b: rintf(x * 10^n) / 10^n in f32)
            if P == 'r':
                return f'round_n_r(s, {F("x")}, {self.E(n["n"])})'
            return self.conv(f'round_n(s, (double)({self.E(n["x"])}), {self.E(n["n"])})', 'd', P)
        if op == 'round_i':                          # in the operand's precision (5b: binary32 in f32)
            if self.fp(n['x']) == 'r':
                return f'round_i_r(s, {self.E(n["x"])})'
            return f'round_i(s, (double)({self.E(n["x"])}))'
        if op == 'data_scalar':
            if self.fields[n['name']]['role'] == 'item_param':      # a nested level's item parameter
                return self.conv(f's->ip_{n["name"]}', self.field_fp(n['name']), P)
            return self.conv(f'B->{self.fname(n["name"])}[0]', self.field_fp(n['name']), P)
        if op == 'data_policy':
            if self.fields[n['name']]['role'] == 'import':          # a nested level's captured import
                return self.conv(f's->imp_{n["name"]}', self.field_fp(n['name']), P)
            return self.conv(f'B->{self.fname(n["name"])}[nd]', self.field_fp(n['name']), P)
        if op == 'data_table':
            nm = n['name']
            shape = self.fields[nm]['shape']
            pp = n['per_policy']
            dims = shape[1:] if pp else shape
            parts, stride = [], 1
            for d, i in enumerate(n['idx']):
                parts.append(f'(i64){stride}LL * ix(s, {self.E(i)}, {dims[d]}LL)')
                stride *= dims[d]
            off = ' + '.join(parts) if parts else '0'
            acc = f'B->{self.fname(nm)}[nd + B->nrows * ({off})]' if pp else f'B->{self.fname(nm)}[{off}]'
            return self.conv(acc, self.field_fp(nm), P)
        if op == 'const_ref':
            return self.conv(f's->k_{n["name"]}', self.var_fp_ty(self.consts[n['name']]), P)
        if op == 'cur':
            return self.conv(f's->c_{n["name"]}', self.var_fp_ty(self.cells[n['name']]), P)
        if op == 'hist':
            nm = n['name']
            return self.conv(f'{self.px}hist_{nm}(s, {self.E(n["t"])}, t + ({n["shift"]}LL))',
                             self.var_fp_ty(self.cells[nm]), P)
        if op == 'call_pure':
            nm = n['name']
            args = ''.join(f', {self.E(a)}' for a in n['args'])
            fn = f'{self.px}pfc_{nm}' if n.get('cached') else f'{self.px}pf_{nm}'
            return self.conv(f'{fn}(B, nd, s, {self.E(n["t"])}{args})', self.var_fp_ty(self.pure[nm]), P)
        if op == 'call_keyed':
            nm = n['name']
            args = ''.join(f', {self.E(a)}' for a in n['args'])
            return self.conv(f'{self.px}kf_{nm}(B, nd, s, t{args})', self.var_fp_ty(self.keyed[nm]), P)
        raise ValueError(f'node {op}')

    def var_fp_ty(self, fn):
        return self.fp(fn)

    def field_fp(self, name):
        f = self.fields[name]
        return None if f['dtype'] == 'i64' else self.var_fp(name)

    @staticmethod
    def fname(name):
        return f'f_{name}'

    # ---- bodies and statements (BACKEND-SPEC 5) ------------------------------------------------------------
    def body(self, kind, fn, params):
        rt = self.body_ctype(fn)
        bfp = self.fp(fn)
        name = self.px + {'const': 'kb_', 'cell': 'cb_', 'pure': 'pf_', 'keyed': 'kf_'}[kind] + fn['name']
        sig = f'PILOT_DEV {rt} {name}(const {self.px}Book* __restrict__ B, i64 nd, {self.px}State* s, i64 t{params})'
        out = [sig + ' {']
        for l in fn['locals']:
            ct = self.ctype(l['type'], bfp) if l['type'] == 'f64' else self.ctype(l['type'], None)
            out.append(f'    {ct} l_{l["name"]} = 0;')
        out += self.stmts(fn['stmts'], bfp, rt, 1)
        out.append(f'    return ({rt})0;')
        out.append('}')
        return '\n'.join(out), sig

    def stmts(self, L, bfp, rt, ind):
        pad = '    ' * ind
        out = []
        for st in L:
            k = st['s']
            if k == 'let':
                out.append(f'{pad}l_{st["name"]} = {self.C(st["x"], bfp)};')
            elif k == 'set_param':
                out.append(f'{pad}p_{st["name"]} = {self.E(st["x"])};')
            elif k == 'if':
                out.append(f'{pad}if ({self.E(st["c"])}) {{')
                out += self.stmts(st['then'], bfp, rt, ind + 1)
                out.append(f'{pad}}} else {{')
                out += self.stmts(st['else'], bfp, rt, ind + 1)
                out.append(f'{pad}}}')
            elif k == 'return':
                out.append(f'{pad}return ({rt})({self.C(st["x"], bfp)});')
            elif k == 'raise':
                out.append(f'{pad}{{ s->err |= {ERR["RAISE"]}; if (s->err_cell == 0) s->err_cell = {st["cell_id"]}; '
                           f'return ({rt})0; }}')
            else:
                raise ValueError(k)
        return out

    # ---- the whole header ---------------------------------------------------------------------------------
    def book_fields(self):
        """The fields kept in the Book: every field but a nested level's item parameters and imports."""
        return [f for f in self.S['inputs']['fields'] if f['role'] not in ('item_param', 'import')]

    def header(self, preamble=True):
        S, px = self.S, self.px
        Q = S['quantities']
        disc = [c for c in S['month']['cells'] if c['type'] in ('i64', 'bool')]
        M = px.upper() + 'PILOT_'
        L = []
        if preamble:
            L += [f'// generated by backends/cpp/gen.py from the schedule of {S["model"]}, precision {self.prec}'
                  f'{" (double set: " + ", ".join(sorted(self.double)) + ")" if self.prec == "mixed" else ""}. Do not edit.',
                  '#pragma once']
            # every floating value binary32 (f32, or mixed with an empty double set): the drivers' switches key on it
            if self.prec == 'f32' or (self.prec == 'mixed' and not self.double):
                L.append('#define PILOT_PREC_F32 1')
            L.append('#include "pyrt.h"')
        L += [f'#define {M}NQ {len(Q)}', f'#define {M}DMAX {S["month"]["max_delay"]}',
              f'#define {M}NK {len(disc)}', f'#define {M}T {S["inputs"]["T"]}', '']
        # the Book: one pointer per kept field (schedule order), then the number of data rows
        L.append('typedef struct {')
        for f in self.book_fields():
            ct = 'i64' if f['dtype'] == 'i64' else ('double' if self.var_fp(f['name']) == 'd' else 'float')
            L.append(f'    const {ct}* {self.fname(f["name"])};')
        L.append('    i64 nrows;')
        L.append(f'}} {px}Book;')
        # the State
        L.append('typedef struct {')
        for c in S['constants']:
            L.append(f'    {self.body_ctype(c)} k_{c["name"]};')
        for c in S['month']['cells']:
            L.append(f'    {self.body_ctype(c)} c_{c["name"]};')
            if c['name'] in self.rings:
                L.append(f'    {self.body_ctype(c)} r_{c["name"]}[{self.rings[c["name"]][1]}];')
        for nm in sorted(self.cached):
            L.append(f'    i64 lzm_{nm};')
            L.append(f'    {self.body_ctype(self.pure[nm])} lzv_{nm};')
        for f in S['inputs']['fields']:
            if f['role'] == 'item_param':
                L.append(f'    {"i64" if f["dtype"] == "i64" else self.ctype("f64", self.var_fp(f["name"]))} ip_{f["name"]};')
            elif f['role'] == 'import':
                L.append(f'    {"i64" if f["dtype"] == "i64" else self.ctype("f64", self.var_fp(f["name"]))} imp_{f["name"]};')
        L += ['    i64 err;', '    i64 err_cell;', '    i64 L;', '    i64 T0;', f'}} {px}State;', '']
        L.append(f'PILOT_CONST i64 {px}QDELAY[{M}NQ] = {{' + ', '.join(str(q['delay']) for q in Q) + '};')
        L.append('')
        # history readers: months relative to the loop's start (BACKEND-SPEC 10)
        for nm, (D, size) in self.rings.items():
            ct = self.body_ctype(self.cells[nm])
            L.append(f'PILOT_DEV {ct} {px}hist_{nm}({px}State* s, i64 m, i64 lat) {{')
            L.append('    m -= s->T0; lat -= s->T0;')
            L.append('#ifndef PILOT_NO_BOUNDS')
            L.append(f'    if (m < 0 || m > lat || lat - m > {D}LL) {{ s->err |= {ERR["HIST"]}; return s->r_{nm}[0]; }}')
            L.append('#endif')
            L.append(f'    return s->r_{nm}[m & {size - 1}];')
            L.append('}')
        defs, sigs = [], []
        for c in S['constants']:
            d, sg = self.body('const', c, ''); defs.append(d); sigs.append(sg)
        for c in S['month']['cells']:
            d, sg = self.body('cell', c, ''); defs.append(d); sigs.append(sg)
        for f in S['pure_functions']:
            prm = ''.join(f', i64 p_{p}' for p in f['params'][1:])
            d, sg = self.body('pure', f, prm); defs.append(d); sigs.append(sg)
            if f['name'] in self.cached:
                rt = self.body_ctype(f)
                w = (f'PILOT_DEV {rt} {px}pfc_{f["name"]}(const {px}Book* __restrict__ B, i64 nd, {px}State* s, i64 t{prm})')
                sigs.append(w)
                call = ''.join(f', p_{p}' for p in f['params'][1:])
                defs.append(w + ' {\n'
                            f'    if (s->lzm_{f["name"]} == t) return s->lzv_{f["name"]};\n'
                            f'    {rt} v = {px}pf_{f["name"]}(B, nd, s, t{call});\n'
                            f'    s->lzm_{f["name"]} = t; s->lzv_{f["name"]} = v;\n    return v;\n}}')
        for f in S['keyed_functions']:
            prm = ''.join(f', i64 p_{p}' for p in f['params'])
            d, sg = self.body('keyed', f, prm); defs.append(d); sigs.append(sg)
        L += [sg + ';' for sg in sigs]
        L.append('')
        L += defs
        L.append('')
        # PolInit: constants in order, the horizon, the loop's start (BACKEND-SPEC 4, 10)
        L.append(f'PILOT_DEV i64 {px}PolInit(const {px}Book* __restrict__ B, i64 nd, {px}State* s, i64 T) {{')
        L.append('    const i64 t = 0;')
        L.append('    s->err = 0; s->err_cell = 0; s->T0 = 0;')
        for nm in sorted(self.cached):
            L.append(f'    s->lzm_{nm} = -1;')
        for c in S['constants']:
            L.append(f'    s->k_{c["name"]} = {px}kb_{c["name"]}(B, nd, s, t);')
        hz = S['horizon']
        hv = f'f2i((double)s->k_{hz["constant"]})' if hz['type'] == 'f64' else f'(i64)s->k_{hz["constant"]}'
        L.append(f'    i64 L = s->err ? 0 : {hv};')
        L.append(f'    if (L > T) {{ s->err |= {ERR["HORIZON"]}; L = T; }}')
        st = S['month'].get('start')
        if st:
            L.append(f'    s->T0 = (i64)s->k_{st["constant"]};')
        L.append('    s->L = L;')
        L.append('    return L;')
        L.append('}')
        # Month: one iteration t0; o[q] = the quantities' current values as float64
        L.append(f'PILOT_DEV void {px}Month(const {px}Book* __restrict__ B, i64 nd, {px}State* s, i64 t0, pilot_out_t* o) {{')
        L.append('    const i64 L = s->L, T0 = s->T0; i64 t;')
        for c in S['month']['cells']:
            nm, dl = c['name'], c['delay']
            L.append(f'    t = t0 - {dl}LL;')
            ring = (f' s->r_{nm}[(t - T0) & {self.rings[nm][1] - 1}] = s->c_{nm};' if nm in self.rings else '')
            L.append(f'    if (t >= T0 && t < L) {{ s->c_{nm} = {px}cb_{nm}(B, nd, s, t);{ring} }} '
                     f'else s->c_{nm} = 0;')
        for q in Q:
            L.append(f'    o[{q["index"]}] = (pilot_out_t)s->c_{q["cell"]};')
        L.append('}')
        # MonthG (speed round, CPU drivers): the same cells in the same order without the month-range test; the driver
        # calls it only for T0 + DMAX <= t0 < L, where every cell's t = t0 - delay (0 <= delay <= DMAX) is in [T0, L)
        # emitted only for month functions of at most 120 cells: VA's 175-cell month lost 3 to 12% with two inlined
        # copies (bulletin 3: the same limit on .NET)
        big = len(S['month']['cells']) > 120
        L.append('#if !defined(PILOT_GPU)' + (' && 0   // more than 120 cells: no MonthG' if big else ''))
        L.append(f'#define {px.upper()}PILOT_HAS_MONTHG 1')
        L.append(f'PILOT_DEV void {px}MonthG(const {px}Book* __restrict__ B, i64 nd, {px}State* s, i64 t0, pilot_out_t* o) {{')
        L.append('    const i64 T0 = s->T0; i64 t; (void)T0;')
        for c in S['month']['cells']:
            nm, dl = c['name'], c['delay']
            assert 0 <= dl <= S['month']['max_delay']
            ring = (f' s->r_{nm}[(t - T0) & {self.rings[nm][1] - 1}] = s->c_{nm};' if nm in self.rings else '')
            L.append(f'    t = t0 - {dl}LL; s->c_{nm} = {px}cb_{nm}(B, nd, s, t);{ring}')
        for q in Q:
            L.append(f'    o[{q["index"]}] = (pilot_out_t)s->c_{q["cell"]};')
        L.append('}')
        L.append('#endif')
        L.append(f'PILOT_DEV void {px}Disc(const {px}State* s, i64 t0, i64* d, i64 T) {{')
        L.append('    i64 t;')
        for k, c in enumerate(disc):
            L.append(f'    t = t0 - {c["delay"]}LL; if (t >= s->T0 && t < s->L) d[{k}LL * T + t] = (i64)s->c_{c["name"]};')
        L.append('}')
        return '\n'.join(L) + '\n'


def level_glue(S, lv, gv):
    """v_SetItem: an item's parameters and its imports (the policy level's quantities at the import month, as
    float64 in q[NQ]) into the level's State; the result quantities' indices."""
    LS = lv['schedule']
    qtop = {q['name']: q['index'] for q in S['quantities']}
    qv = {q['name']: q['index'] for q in LS['quantities']}
    ftype = {f['name']: f for f in LS['inputs']['fields']}
    a, b = lv['params']
    L = ['', f'PILOT_DEV void v_SetItem(v_State* s, i64 p0, i64 p1, const double* q) {{',
         f'    s->ip_{a} = p0; s->ip_{b} = p1;']
    for imp in lv['imports']:
        f = ftype[imp['field']]
        ct = 'i64' if f['dtype'] == 'i64' else gv.ctype('f64', gv.var_fp(f['name']))
        L.append(f'    s->imp_{imp["field"]} = ({ct})q[{qtop[imp["from_quantity"]]}];')
    L.append('}')
    L.append(f'#define V_Q_NET_CF {qv["net_cf"]}')
    L.append(f'#define V_Q_PV_ACC {qv["pv_acc"]}')
    return '\n'.join(L) + '\n'


def double_override():
    v = os.environ.get('PILOT_DOUBLE')
    return None if v is None else [x for x in v.split(',') if x]


def generate(model, prec, out):
    """The model's header; a schedule with a nested level gets the level's code beside it, prefixed 'v_'.
    PILOT_DOUBLE (comma-separated) replaces the schedule's double set in a mixed build."""
    S = load(model)
    dbl = double_override() if prec == 'mixed' else None
    text = Gen(S, prec, '', dbl).header()
    for lv in S.get('levels', []):
        LS = lv['schedule']
        LS['_dir'] = S['_dir']
        gv = Gen(LS, prec, 'v_', dbl)
        text += '\n// ---- nested level: ' + lv['name'] + '\n' + gv.header(preamble=False)
        text += level_glue(S, lv, gv)
    with open(out, 'w') as f:
        f.write(text)
    return S


def c_str(x):
    return json.dumps(str(x))


def meta_text(S, prec, levels_gens=()):
    """meta.h: what the host reads from the schedule: the Book's fields (in order, with their element type and
    whether a row is per policy), the sizes, the check's file names, the inputs folder."""
    g = Gen(S, prec, '', double_override() if prec == 'mixed' else None)
    L = [f'// generated by backends/cpp/gen.py from the schedule of {S["model"]}, precision {prec}. Do not edit.',
         '#pragma once',
         'struct PilotField { const char* name; int is_int; int is_single; int per_policy; };',
         f'#define META_MODEL {c_str(S["model"])}', f'#define META_PREC {c_str(prec)}',
         f'#define META_INPUTS {c_str(os.path.abspath(S["_dir"]))}',
         f'#define META_BACKENDS {c_str(os.path.abspath(os.path.join(HERE, "..")))}',
         f'#define META_P {S["inputs"]["points"]}LL', f'#define META_T {S["inputs"]["T"]}LL',
         f'#define META_TIMING {S["inputs"].get("timing_policies", 0)}LL',
         f'#define META_DOUBLE_SET {c_str(",".join(sorted(g.double)) if prec == "mixed" else "")}']
    chk = S['check']
    L += [f'#define META_CHECK_SCRIPT {c_str(chk["script"])}',
          f'#define META_SHIPPED_OUT {c_str(chk.get("shipped_out", ""))}',
          f'#define META_TIMING_OUT {c_str(chk.get("timing_out", ""))}',
          f'#define META_NESTED {1 if S.get("levels") else 0}',
          f'#define META_CHECK_ABS {c_str(os.path.abspath(os.path.join(SCHED, chk["script"])))}',
          f'#define META_CHECK_INPUTS {c_str(os.path.abspath(os.path.join(SCHED, chk.get("inputs_dir", S["inputs"]["dir"]))))}']

    def table(name, gg):
        rows = []
        for f in gg.book_fields():
            pp = f['role'] == 'policy' or bool(f.get('per_policy'))
            single = f['dtype'] != 'i64' and gg.var_fp(f['name']) == 'r'
            rows.append(f'    {{{c_str(f["name"])}, {int(f["dtype"] == "i64")}, {int(single)}, {int(pp)}}},')
        return [f'static const PilotField {name}[] = {{'] + rows + ['};',
                f'static const int {name}_N = {len(rows)};']
    L += table('META_FIELDS', g)
    for lv in S.get('levels', []):
        LS = lv['schedule']
        LS['_dir'] = S['_dir']
        gv = Gen(LS, prec, 'v_', double_override() if prec == 'mixed' else None)
        L += table('META_VFIELDS', gv)
        rep = S['report']
        L += [f'static const long long META_CLOSES[] = {{{", ".join(str(x) for x in rep["closes"])}}};',
              f'static const long long META_CURVES[] = {{{", ".join(str(x) for x in rep["curves"])}}};',
              f'#define META_NC {len(rep["closes"])}', f'#define META_NK {len(rep["curves"])}',
              f'#define META_VP {LS["inputs"]["points"]}LL']
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    model, prec, outdir = sys.argv[1:4]
    os.makedirs(outdir, exist_ok=True)
    S = generate(model, prec, os.path.join(outdir, 'model.h'))
    with open(os.path.join(outdir, 'meta.h'), 'w') as f:
        f.write(meta_text(load(model), prec))
