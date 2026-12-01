"""Quote the generated C of the compiled loop Cells: the block under each source-line marker."""
import re, sys
c = open(sys.argv[1]).read().split('\n')
targets = ['s += self.bx.f_dd(1e-9 * i, 1.0)', 's += float(self.bx.f_dd(1e-9 * i, 1.0))',
           's += self.bx.f_mv(x, o)', 's += float(r.value(1e-9 * i))', 's += float(r.a)',
           'r = self.bx.make_rec(1e-9 * i, 1.0, 3)',
           "self.bk.scale_into(self.qty(u - 1, b)"]
out = []
for t in targets:
    for k, line in enumerate(c):
        if t in line and '# <<<<' in line:
            j = k + 1
            while not c[j].startswith('*/'):
                j += 1
            body = []
            j += 1
            while j < len(c) and not c[j].lstrip().startswith('/* "'):
                if c[j].strip() and 'GOTREF' not in c[j] and 'GIVEREF' not in c[j]:
                    body.append(c[j])
                j += 1
            out.append(f'==== {t}   (C line {k + 1})\n' + '\n'.join(body[:40]))
            break
    else:
        out.append(f'==== {t}: NOT FOUND')
print('\n\n'.join(out))
