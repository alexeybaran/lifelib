"""Memory of the compiled forms: RSS, the path table, the kernel book, the Cell caches.

usage: python mem.py FORM N     -> results/mem_{FORM}_{N}.json
Fixed (in-object) dense caches are read from the compiled class's .pxd (values double, flags
short); the item's size is its type's tp_basicsize.  Hash-store Cells are dicts (counted by
entries).  'c4' (heap dense caches allocated on first use): what the in-object caches of Cells
that a run does not evaluate would not take.
"""
import json, re, resource, sys
import run_model as rm


def rss_mb():
    for line in open('/proc/self/status'):
        if line.startswith('VmRSS'):
            return int(line.split()[1]) / 1024


def fixed_caches(pxd):
    sizes = {'double': 8, 'short': 2, 'long long': 8, 'bint': 4}
    cells = {}
    for line in open(pxd):
        mm = re.match(r'\s+cdef (double|short|long long)((?:\[\d+\])+) _(v|has)_(\w+)$', line)
        if mm:
            ty, dims, kind, name = mm.groups()
            k = 1
            for d in re.findall(r'\[(\d+)\]', dims):
                k *= int(d)
            c = cells.setdefault(name, dict(entries=0, bytes=0))
            c['bytes'] += k * sizes[ty]
            if kind == 'has':
                c['entries'] = k
    return cells


form, n = sys.argv[1], int(sys.argv[2])
r0 = rss_mb()
m, tb, t_path, _ = rm.load(form, 'cy', n)
r1 = rss_mb()
s = m.Run[0]
r2 = rss_mb()
rm.nalm.run_months(s)
r3 = rss_mb()
s1 = m.Run[1]
rm.nalm.run_months(s1)
r4 = rss_mb()
sub = form if form == 'K' else ('C100' if n <= 100 else 'C5000')
pkg = rm.ROOT / sub / 'cy' / f'N{form}_nomx_cy'
cells = fixed_caches(pkg / '_mx_classes.pxd')
basic = type(s).__basicsize__
# evaluated Cells of the run: dense flags set
used = {}
for name in cells:
    has = getattr(s, f'_has_{name}', None)
    used[name] = None
out = dict(form=form, n=n, rss_mb=dict(start=r0, loaded=r1, item0_made=r2, item0_run=r3,
                                       item1_run=r4),
           item_basicsize_mb=basic / 2 ** 20, table_bytes_mb=tb.table_bytes() / 2 ** 20,
           kbook_mb=(s.bk.nbytes() / 2 ** 20) if form == 'K' else None,
           maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
           fixed_caches={k: v for k, v in sorted(cells.items(), key=lambda x: -x[1]['bytes'])},
           fixed_cache_mb=sum(v['bytes'] for v in cells.values()) / 2 ** 20)
(rm.HERE / 'results' / f'mem_{form}_{n}.json').write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != 'fixed_caches'}))
big = sorted(cells.items(), key=lambda x: -x[1]['bytes'])[:8]
print([(k, round(v['bytes'] / 2 ** 20, 2)) for k, v in big])
