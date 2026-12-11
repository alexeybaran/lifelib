"""Item 1: the two changes kept in dotnet-speed, in a copy of the cpp back end's generator (backends/cpp-item1/gen.py),
each behind PILOT_SPEED (comma list); CPU loop only (the GPU form is not built from this copy).
  cache  pow / expm1 / log1p sites classified at generation time, as in dotnet-speed:
         (b) arguments of policy data and constants only: computed once per policy in PolInit, its flags kept and
             merged at each use;
         (c) arguments changing only with one floordiv(.., 12) step of the month (or a constant key: a same-month cell
             of class (b)): recomputed when the key changes, flags kept and merged at each use;
         the rest: a per-site run-time memo on unchanged arguments (bit-equal), its flags kept and merged on a hit.
  hist   rings of depth 1 or 2 also kept as scalar fields, rotated where the ring is written; a read of month t - k
         from a cell of the same delay takes the scalar when its month is in range (m >= T0), else the ring read with
         its HIST check, as before. Usage: python3 cpp_patch.py SRC_GEN DST_GEN"""
import sys
src, dst = sys.argv[1:3]
g = open(src).read()
def rep(old, new, cnt=1):
    global g
    assert g.count(old) == cnt, (old[:80], g.count(old))
    g = g.replace(old, new)

rep("import json\nimport math\n", "import copy\nimport json\nimport math\n")
rep("ERR = {'INDEX': 1,", "SPEED = [x for x in os.environ.get('PILOT_SPEED', '').split(',') if x]\nSPEED_LOG = []\nERR = {'INDEX': 1,")

# ---- state of the speed changes and the classification (a port of dotnet-speed's Gen.Klass)
rep("        self.cached = {f['name'] for f in S['pure_functions'] if f.get('month_cached')}\n",
"""        self.cached = {f['name'] for f in S['pure_functions'] if f.get('month_cached')}
        self.sp_cache, self.sp_hist = 'cache' in SPEED, 'hist' in SPEED
        self.order = {c['name']: i for i, c in enumerate(S['month']['cells'])}
        self.cls = {'b': 0, 'c': 0, 'memo': 0, 'const': 0}
        self.pol, self.year, self.memos = [], [], []      # (ctype, code); (ctype, key, code); (ctype, n args, suf)
        self.cell_cls, self.cur_locals, self.cur_delay, self.cur_name = {}, {}, None, None
        self.in_const = self.in_site = False
        self.hist_reads = self.hist_all = 0

    # ---- generation-time classes of a site's arguments: 0 policy constant, 1 one key (the code of a floordiv(.., 12)
    # of the month), 2 anything else
    @staticmethod
    def join(xs):
        k, key = 0, None
        for a, b in xs:
            if a == 2: return (2, None)
            if a == 1:
                if key is not None and key != b: return (2, None)
                k, key = 1, b
        return (k, key)

    def klass(self, n, depth=0):
        if depth > 60: return (2, None)
        if isinstance(n, list): return self.join(self.klass(x, depth + 1) for x in n)
        if not isinstance(n, dict): return (0, None)
        op = n.get('op')
        if op in ('const', 'data_scalar', 'data_policy', 'const_ref'): return (0, None)
        if op in ('month', 'param', 'hist', 'call_pure', 'call_keyed'): return (2, None)
        if op == 'local':
            return self.klass(self.cur_locals[n['name']], depth + 1) if n['name'] in self.cur_locals else (2, None)
        if op == 'cur':
            c = self.cells[n['name']]
            if self.cur_delay is None or c['delay'] != self.cur_delay: return (2, None)
            return self.cell_klass(n['name'])
        if op == 'floordiv':
            b = n['b']
            if b.get('op') == 'const' and not isinstance(b.get('value'), (bool, str)) and b.get('value') == 12 \\
                    and self.time_affine(n['a']):
                return (1, self.E(n))
        return self.join(self.klass(v, depth + 1) for k, v in n.items() if k != 'op')

    def time_affine(self, a):
        op = a.get('op')
        if op == 'month': return True
        if op == 'add':
            return (a['a'].get('op') == 'month' and self.klass(a['b'])[0] == 0) or \\
                   (a['b'].get('op') == 'month' and self.klass(a['a'])[0] == 0)
        if op == 'cur' and self.cur_delay is not None:
            c = self.cells[a['name']]
            if c['delay'] != self.cur_delay: return False
            st = c['stmts']
            return len(st) == 1 and st[0]['s'] == 'return' and not c['locals'] and self.time_affine(st[0]['x'])
        return False

    def all_exprs(self, L):
        for st in L:
            k = st['s']
            if k in ('let', 'return', 'set_param'): yield st['x']
            elif k == 'if':
                yield st['c']; yield from self.all_exprs(st['then']); yield from self.all_exprs(st['else'])
            elif k == 'raise': yield {'op': 'month', 'type': 'i64'}          # anything else

    @staticmethod
    def top_lets(fn):
        count, top = {}, {}
        def walk(L, at_top):
            for st in L:
                if st['s'] == 'let':
                    count[st['name']] = count.get(st['name'], 0) + 1
                    if at_top: top[st['name']] = st['x']
                elif st['s'] == 'if':
                    walk(st['then'], False); walk(st['else'], False)
        walk(fn['stmts'], True)
        return {k: v for k, v in top.items() if count[k] == 1}

    def cell_klass(self, nm):
        if nm in self.cell_cls: return self.cell_cls[nm]
        self.cell_cls[nm] = (2, None)                       # a cycle: anything else
        saved = self.cur_locals
        self.cur_locals = self.top_lets(self.cells[nm])
        r = self.join(self.klass(x) for x in self.all_exprs(self.cells[nm]['stmts']))
        self.cur_locals = saved
        self.cell_cls[nm] = r
        return r

    def subst(self, n):
        if isinstance(n, dict):
            if n.get('op') == 'local' and n['name'] in self.cur_locals:
                return self.subst(copy.deepcopy(self.cur_locals[n['name']]))
            return {k: self.subst(v) for k, v in n.items()}
        if isinstance(n, list): return [self.subst(x) for x in n]
        return n

    def cached_site(self, n):
        \"\"\"A site of class (b) or (c): its cached form; None for the run-time memo.\"\"\"
        if not self.sp_cache or self.in_const or self.in_site: return None
        k, key = self.join(self.klass(n[a]) for a in ('a', 'b', 'x') if a in n)
        if k == 2: return None
        self.in_site = True
        code = self.E(self.subst(n))
        self.in_site = False
        ct = self.body_ctype(n)
        if k == 0 and 's->c_' in code: k, key = 1, '((i64)0LL)'     # a current cell: cached at the site, per policy
        if k == 0:
            i = len(self.pol); self.pol.append((ct, code)); self.cls['b'] += 1
            return f'({{ s->err |= s->spbe_{i}; s->spb_{i}; }})'
        j = len(self.year); self.year.append((ct, key, code)); self.cls['c'] += 1
        return f'((s->spyk_{j} == ({key})) ? ({{ s->err |= s->spye_{j}; s->spy_{j}; }}) : {self.px}SpY{j}(B, nd, s, t))'

    def memo_site(self, ct, suf, args, call):
        \"\"\"The run-time memo of one site: the last arguments (bit-equal), the value and the flags it set.\"\"\"
        i = len(self.memos); self.memos.append((ct, len(args), suf)); self.cls['memo'] += 1
        decl = ' '.join(f'{ct} a{q}_{i} = ({a});' for q, a in enumerate(args))
        same = ' && '.join(f'sp_beq_{suf}(a{q}_{i}, s->spma{q}_{i})' for q in range(len(args)))
        store = ' '.join(f's->spma{q}_{i} = a{q}_{i};' for q in range(len(args)))
        c = call(*[f'a{q}_{i}' for q in range(len(args))])
        return (f'({{ {decl} {ct} r_{i}; if (s->spmv_{i} && {same}) {{ s->err |= s->spme_{i}; r_{i} = s->spmr_{i}; }} '
                f'else {{ i64 e_{i} = s->err; s->err = 0; r_{i} = {c}; s->spme_{i} = s->err; s->err |= e_{i}; {store} '
                f's->spmr_{i} = r_{i}; s->spmv_{i} = 1; }} r_{i}; }})')
""")

# ---- the sites
rep("""        if op == 'pow':
            if ty == 'f64':
                return f'pow_{suf}(s, {F("a")}, {F("b")})'""",
"""        if op == 'pow':
            if ty == 'f64':
                if self.in_const: self.cls['const'] += 1
                cs = self.cached_site(n)
                if cs: return cs
                if self.sp_cache and not self.in_const and not self.in_site:
                    return self.memo_site(self.ctype('f64', P), suf, [F('a'), F('b')], lambda a, b: f'pow_{suf}(s, {a}, {b})')
                return f'pow_{suf}(s, {F("a")}, {F("b")})'""")
rep("""        if op == 'expm1':                            # stable form of exp(x) - 1: native maths (BACKEND-SPEC 6, 6b)
            return f'expm1_{suf}({F("x")})'
        if op == 'log1p':                            # log(1 + x): native; x < -1 sets POW and gives 0
            return f'log1p_{suf}(s, {F("x")})'""",
"""        if op in ('expm1', 'log1p'):                 # expm1: native maths (BACKEND-SPEC 6, 6b); log1p: x < -1 sets POW
            mk = (lambda x: f'expm1_{suf}({x})') if op == 'expm1' else (lambda x: f'log1p_{suf}(s, {x})')
            if self.in_const: self.cls['const'] += 1
            cs = self.cached_site(n)
            if cs: return cs
            if self.sp_cache and not self.in_const and not self.in_site:
                return self.memo_site(self.ctype('f64', P), suf, [F('x')], mk)
            return mk(F('x'))""")
rep("""        if op == 'hist':
            nm = n['name']
            return self.conv(f'{self.px}hist_{nm}(s, {self.E(n["t"])}, t + ({n["shift"]}LL))',
                             self.var_fp_ty(self.cells[nm]), P)""",
"""        if op == 'hist':
            nm = n['name']
            m = self.E(n["t"])
            ring = f'{self.px}hist_{nm}(s, {m}, t + ({n["shift"]}LL))'
            if not self.in_site: self.hist_all += 1
            D = self.rings[nm][0]
            if self.sp_hist and D <= 2 and self.cur_delay is not None and self.cells[nm]['delay'] == self.cur_delay \\
                    and not self.in_site:
                tn, k = n['t'], None
                if tn.get('op') == 'month': k = 0
                elif tn.get('op') == 'sub' and tn['a'].get('op') == 'month' and tn['b'].get('op') == 'const' \\
                        and isinstance(tn['b'].get('value'), int) and not isinstance(tn['b'].get('value'), bool):
                    k = tn['b']['value']
                if k is not None:
                    # the ring's latest written month at the read: t if its cell comes earlier in the month, else t - 1
                    age = k - (1 if self.order[nm] >= self.order[self.cur_name] else 0)
                    sh = n['shift']
                    # R.Hist cannot fire on this path except through m < T0, which the test keeps (m <= lat, lat - m <= D)
                    if 0 <= age <= D and 0 <= sh + k <= D:
                        self.hist_reads += 1
                        ring = f'((({m}) - s->T0) >= 0 ? s->sph{age}_{nm} : {ring})'
            return self.conv(ring, self.var_fp_ty(self.cells[nm]), P)""")

# ---- the body's context
rep("""        out = [sig + ' {']
        for l in fn['locals']:""",
"""        out = [sig + ' {']
        self.in_const = kind == 'const'
        self.cur_delay = fn['delay'] if kind == 'cell' else None
        self.cur_name = fn['name'] if kind == 'cell' else None
        self.cur_locals = self.top_lets(fn)
        for l in fn['locals']:""")

# ---- header: bodies first (they collect the sites), then the State with the speed fields
blk_start = "        defs, sigs = [], []\n"
blk_end = "        L += [sg + ';' for sg in sigs]\n"
i0, i1 = g.index(blk_start), g.index(blk_end)
block = g[i0:i1]
g = g[:i0] + g[i1:]
block += """        for j, (ct, key, code) in enumerate(self.year):
            w = f'PILOT_DEV {ct} {px}SpY{j}(const {px}Book* __restrict__ B, i64 nd, {px}State* s, i64 t)'
            sigs.append(w)
            defs.append(w + ' {\\n'
                        f'    i64 k = {key}; i64 e = s->err; s->err = 0; s->spy_{j} = {code}; s->spye_{j} = s->err;\\n'
                        f'    s->err = e | s->spye_{j}; s->spyk_{j} = k; return s->spy_{j};\\n}}')
        self.in_const = False; self.cur_delay = None; self.cur_name = None; self.cur_locals = {}
"""
rep("        # the State\n", block + "        # the State\n")
rep("""        L += ['    i64 err;', '    i64 err_cell;', '    i64 L;', '    i64 T0;', f'}} {px}State;', '']""",
"""        for i, (ct, code) in enumerate(self.pol):
            L.append(f'    {ct} spb_{i}; i64 spbe_{i};')
        for j, (ct, key, code) in enumerate(self.year):
            L.append(f'    {ct} spy_{j}; i64 spyk_{j}; i64 spye_{j};')
        for i, (ct, na, suf) in enumerate(self.memos):
            L.append(f'    {ct} ' + ', '.join(f'spma{q}_{i}' for q in range(na)) + f', spmr_{i}; i64 spme_{i}; int spmv_{i};')
        nring = 0
        if self.sp_hist:
            for nm, (D, size) in self.rings.items():
                if D <= 2:
                    nring += 1
                    L.append(f'    {self.body_ctype(self.cells[nm])} ' + ', '.join(f'sph{a}_{nm}' for a in range(D + 1)) + ';')
        SPEED_LOG.append(f'gen speed {px or "M"}: sites b={self.cls["b"]} c={self.cls["c"]} memo={self.cls["memo"]} '
                         f'const={self.cls["const"]}; rings depth<=2 {sum(1 for D, _ in self.rings.values() if D <= 2)} of '
                         f'{len(self.rings)} (scalars emitted for {nring}); hist reads scalar {self.hist_reads} of {self.hist_all}')
        L += ['    i64 err;', '    i64 err_cell;', '    i64 L;', '    i64 T0;', f'}} {px}State;', '']""")
# PolInit: memo valid flags, year keys, the per-policy sites (after the constants)
rep("""        for c in S['constants']:
            L.append(f'    s->k_{c["name"]} = {px}kb_{c["name"]}(B, nd, s, t);')
        hz = S['horizon']""",
"""        for c in S['constants']:
            L.append(f'    s->k_{c["name"]} = {px}kb_{c["name"]}(B, nd, s, t);')
        for i in range(len(self.memos)):
            L.append(f'    s->spmv_{i} = 0;')
        for j in range(len(self.year)):
            L.append(f'    s->spyk_{j} = (i64)(-9223372036854775807LL-1);')
        for i, (ct, code) in enumerate(self.pol):
            L.append(f'    {{ i64 e_ = s->err; s->err = 0; s->spb_{i} = {code}; s->spbe_{i} = s->err; s->err = e_; }}')
        hz = S['horizon']""")
# rotation at the ring writes (Month and MonthG)
rep("""            ring = (f' s->r_{nm}[(t - T0) & {self.rings[nm][1] - 1}] = s->c_{nm};' if nm in self.rings else '')
            L.append(f'    if (t >= T0 && t < L) {{ s->c_{nm} = {px}cb_{nm}(B, nd, s, t);{ring} }} '""",
"""            ring = (f' s->r_{nm}[(t - T0) & {self.rings[nm][1] - 1}] = s->c_{nm};' if nm in self.rings else '') + self.rot(nm)
            L.append(f'    if (t >= T0 && t < L) {{ s->c_{nm} = {px}cb_{nm}(B, nd, s, t);{ring} }} '""")
rep("""            ring = (f' s->r_{nm}[(t - T0) & {self.rings[nm][1] - 1}] = s->c_{nm};' if nm in self.rings else '')
            L.append(f'    t = t0 - {dl}LL; s->c_{nm} = {px}cb_{nm}(B, nd, s, t);{ring}')""",
"""            ring = (f' s->r_{nm}[(t - T0) & {self.rings[nm][1] - 1}] = s->c_{nm};' if nm in self.rings else '') + self.rot(nm)
            L.append(f'    t = t0 - {dl}LL; s->c_{nm} = {px}cb_{nm}(B, nd, s, t);{ring}')""")
rep("""    def var_fp_ty(self, fn):""", """    def rot(self, nm):
        if not (self.sp_hist and nm in self.rings and self.rings[nm][0] <= 2): return ''
        D = self.rings[nm][0]
        return ''.join(f' s->sph{a}_{nm} = s->sph{a - 1}_{nm};' for a in range(D, 0, -1)) + f' s->sph0_{nm} = s->c_{nm};'

    def var_fp_ty(self, fn):""")
# the bit-equality helpers, once, after pyrt.h
rep("""            L.append('#include "pyrt.h"')""",
"""            L.append('#include "pyrt.h"')
            if SPEED:
                L += ['#include <string.h>',
                      'static inline int sp_beq_d(double x, double y) { unsigned long long a, b; memcpy(&a, &x, 8); memcpy(&b, &y, 8); return a == b; }',
                      'static inline int sp_beq_r(float x, float y) { unsigned a, b; memcpy(&a, &x, 4); memcpy(&b, &y, 4); return a == b; }']""")
# the counts in the generator's log
rep("""    with open(out, 'w') as f:
        f.write(text)
    return S""", """    with open(out, 'w') as f:
        f.write(text)
    for x in SPEED_LOG:
        print(x, file=sys.stderr)
    with open(os.path.join(os.path.dirname(out), 'speed.txt'), 'w') as f:
        f.write('PILOT_SPEED=' + ','.join(SPEED) + '\\n' + ''.join(x + '\\n' for x in SPEED_LOG))
    return S""")
open(dst, "w").write(g)
print("patched", dst)
