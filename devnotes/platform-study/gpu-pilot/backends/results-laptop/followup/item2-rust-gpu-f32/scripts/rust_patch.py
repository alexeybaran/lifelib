"""Item 2c: in a copy of the Rust back end's generator (backends/rust-item2/gen.py), switch RB_HIST_SCALARS=1: rings of
depth 1 or 2 also kept as scalar State fields sh0_X .. shD_X, rotated where the ring is written (step, step_full); a
read of month t - k from a cell of the same delay takes the scalar when its month is in range (m >= T0), else the
ring read with its HIST check, as before (the same rule as dotnet-speed and item 1). Usage: rust_patch.py SRC DST"""
import sys
src, dst = sys.argv[1:3]
g = open(src).read()
def rep(old, new, cnt=1):
    global g
    assert g.count(old) == cnt, (old[:90], g.count(old))
    g = g.replace(old, new)

rep('''        self.cells = {c["name"]: c for c in S["month"]["cells"]}
''', '''        self.cells = {c["name"]: c for c in S["month"]["cells"]}
        self.hs = os.environ.get("RB_HIST_SCALARS") == "1"
        self.order = {c["name"]: i for i, c in enumerate(S["month"]["cells"])}
        self.cur_cell = None
        self.hs_reads = self.hs_all = 0
''')
rep('''        if op == "hist":
            if self.start is None:
                return f"{{ let m_ = {E(n['t'])}; h_{n['name']}(st, t + ({int(n['shift'])}_i64), m_) }}"
            return (f"{{ let m_ = {E(n['t'])} - st.t0s; "
                    f"h_{n['name']}(st, t + ({int(n['shift'])}_i64) - st.t0s, m_) }}")''',
'''        if op == "hist":
            nm = n['name']
            if self.start is None:
                pre, ring = f"let m_ = {E(n['t'])}; ", f"h_{nm}(st, t + ({int(n['shift'])}_i64), m_)"
            else:
                pre, ring = f"let m_ = {E(n['t'])} - st.t0s; ", f"h_{nm}(st, t + ({int(n['shift'])}_i64) - st.t0s, m_)"
            self.hs_all += 1
            D = self.rings[nm][0]
            cc = self.cur_cell
            if self.hs and D <= 2 and cc is not None and self.cells[nm]["delay"] == cc["delay"]:
                tn, k = n["t"], None
                if tn.get("op") == "month": k = 0
                elif tn.get("op") == "sub" and tn["a"].get("op") == "month" and tn["b"].get("op") == "const" \\
                        and isinstance(tn["b"].get("value"), int) and not isinstance(tn["b"].get("value"), bool):
                    k = tn["b"]["value"]
                if k is not None:
                    # the ring's latest written month at the read: t if its cell comes earlier in the month, else t - 1
                    age = k - (1 if self.order[nm] >= self.order[cc["name"]] else 0)
                    sh = int(n["shift"])
                    if 0 <= age <= D and 0 <= sh + k <= D:
                        self.hs_reads += 1
                        return f"{{ {pre}if m_ >= 0 {{ st.sh{age}_{nm} }} else {{ {ring} }} }}"
            return f"{{ {pre}{ring} }}"''')
rep('''        self.bt = self.ty(fn)
        self.lty = {}''', '''        self.bt = self.ty(fn)
        self.cur_cell = fn if (name == f"m_{fn.get('name')}" and fn.get("name") in self.cells) else None
        self.lty = {}''')
rep('''                o.append(f"    pub r_{c['name']}: [{t}; {rs}],")
                init.append(f"r_{c['name']}: [{self.zero(t)}; {rs}]")''',
'''                o.append(f"    pub r_{c['name']}: [{t}; {rs}],")
                init.append(f"r_{c['name']}: [{self.zero(t)}; {rs}]")
                if self.hs and self.rings[c["name"]][0] <= 2:
                    for a in range(self.rings[c["name"]][0] + 1):
                        o.append(f"    pub sh{a}_{c['name']}: {t},")
                        init.append(f"sh{a}_{c['name']}: {self.zero(t)}")''')
rot = '''(("".join(f" st.sh{a}_{nm} = st.sh{a - 1}_{nm};" for a in range(self.rings[nm][0], 0, -1)) + f" st.sh0_{nm} = v;") if self.hs and self.rings[nm][0] <= 2 else "")'''
rep('''                ring = f" st.r_{nm}[((t - st.t0s) & {self.rings[nm][1] - 1}) as usize] = v;"
''', '''                ring = f" st.r_{nm}[((t - st.t0s) & {self.rings[nm][1] - 1}) as usize] = v;" + ''' + rot + '''
''', 2)
open(dst, "w").write(g)
print("patched", dst)
