import json, sys, collections as C
a = json.load(open(sys.argv[1]))
by = C.defaultdict(list)
for k, v in a.items():
    parts = k.split('.')
    cls = [p for p in parts if p.startswith('_c_')][0]
    by[cls].append((parts[-1], v))
tot = C.Counter()
for cls, items in sorted(by.items()):
    f = C.Counter(v['formula'] for _, v in items)
    r = C.Counter('obj' if v['return_type'] == 'object' else ('arr' if '[' in str(v['return_type']) else v['return_type']) for _, v in items)
    c = C.Counter(v['cache'] for _, v in items)
    sp = sum(1 for _, v in items if v['slow_paths'])
    ol = sum(1 for _, v in items if v['object_locals'])
    print(cls, len(items), dict(f), dict(r), dict(c), 'slow_paths', sp, 'object_locals', ol)
    tot.update(f)
print('total', sum(tot.values()), dict(tot))
if len(sys.argv) > 2:
    for cls, items in sorted(by.items()):
        if cls != sys.argv[2]: continue
        for n, v in items:
            print(' ', n, v['formula'], v['return_type'], v['cache'], v['arguments'], v['slow_paths'], v['object_locals'], v['reasons'][:3])
