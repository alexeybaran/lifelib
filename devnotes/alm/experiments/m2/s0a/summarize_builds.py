"""Markdown table of S0a builds from their s0a_build.json files.
usage: summarize_builds.py BUILD_DIR ... """
import json
import sys
from pathlib import Path

print('| Build | Total s | build_model+export | Trace | Translate | Cythonize | C compile (wall) | '
      '_mx_classes cc | Other modules cc (each) | Cells | _mx_classes.c lines | flags |')
print('|---|---|---|---|---|---|---|---|---|---|---|---|')
for d in sys.argv[1:]:
    p = Path(d) / 's0a_build.json'
    if not p.exists():
        continue
    r = json.loads(p.read_text())
    sp = r.get('split', {})
    cc = {c['what'].split('/')[-1]: c['seconds'] for c in r['cc'] if c['what'].startswith('cc')}
    main = cc.pop('_mx_classes.c', float('nan'))
    others = ', '.join(f'{v:.1f}' for k, v in sorted(cc.items()))
    cells = sum(r.get('admitted_cells', {}).values())
    lines = r['c_lines'].get('_mx_classes.c', 0)
    flags = ''
    log = (Path(d) / 'compile.log').read_text(errors='replace')
    for line in log.splitlines():
        if '-c model_cy/_mx_classes.c' in line:
            opt = [w for w in line.split() if w.startswith('-O') or w.startswith('-g') or w in ('-w', '-Wall')]
            flags = ' '.join(opt)
            break
    s = r['seconds']
    print(f"| {Path(d).name} | {s['total']:.1f} | {s['build_model'] + s['export']:.1f} | "
          f"{sp.get('trace', float('nan')):.1f} | {sp.get('translate', float('nan')):.1f} | "
          f"{sp.get('cythonize', float('nan')):.1f} | {sp.get('cc_wall', float('nan')):.1f} | "
          f"{main:.1f} | {others} | {cells} | {lines:,} | {flags} |")
