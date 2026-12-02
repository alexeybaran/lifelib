"""Maintenance and packaging from PyPI's JSON API: releases in the last 24 months, latest
version, licence, wheels of the latest release for CPython 3.10-3.14 and free-threaded 3.14t,
installed size of each package (and its own dependencies) in the 3.13 venv.
Usage: pypi_survey.py [venv site-packages]  -> results/raw/pypi.json + markdown"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from importlib.metadata import distribution, PackageNotFoundError

PKGS = ['pyoptinterface', 'cvxpy', 'ortools', 'pyomo', 'mip', 'linopy', 'pulp', 'highspy',
        'scipy', 'highsbox', 'pyscipopt', 'xarray', 'numpy']
NOW = dt.datetime(2026, 12, 2, tzinfo=dt.timezone.utc)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pypi(p):
    with urllib.request.urlopen(f'https://pypi.org/pypi/{p}/json', timeout=30) as r:
        return json.load(r)


def wheels(files):
    tags = set()
    for f in files:
        fn = f['filename']
        if not fn.endswith('.whl'):
            continue
        py, abi, plat = fn[:-4].split('-')[-3:]
        if 'linux' not in plat and 'any' not in plat:
            continue
        for v in ('310', '311', '312', '313', '314'):
            if f'cp{v}' in py and (abi in (f'cp{v}', 'abi3', 'none') or abi == f'cp{v}m'):
                tags.add(v)
            if py.startswith('cp3') and abi == 'abi3' and int(py[3:]) <= int(v):
                tags.add(v)
        if abi == 'cp314t':
            tags.add('314t')
        if py in ('py3', 'py2.py3') and abi == 'none':
            tags.update(('310', '311', '312', '313', '314', '314t'))
    return tags


def installed_mb(name):
    try:
        d = distribution(name)
    except PackageNotFoundError:
        return None
    tot = 0
    for f in d.files or ():
        p = d.locate_file(f)
        if os.path.isfile(p):
            tot += os.path.getsize(p)
    return tot / 2**20


def main():
    out = {}
    print('| package | latest | released | releases in 24 months | licence | Linux wheels '
          '(3.10-3.14, 3.14t) | installed MB |')
    print('|---|---|---|---:|---|---|---:|')
    for p in PKGS:
        d = pypi(p)
        info = d['info']
        rel = []
        for v, fs in d['releases'].items():
            ts = [dt.datetime.fromisoformat(f['upload_time_iso_8601'].replace('Z', '+00:00'))
                  for f in fs]
            if ts:
                rel.append((min(ts), v))
        rel.sort()
        n24 = sum(1 for t, v in rel if (NOW - t).days <= 730 and not re.search(r'(a|b|rc|dev)\d', v))
        last = rel[-1] if rel else (None, None)
        lic = info.get('license_expression') or (info.get('license') or '')[:30] or \
            ';'.join(c.split('::')[-1].strip() for c in info.get('classifiers', [])
                     if c.startswith('License'))
        w = wheels(d['urls'])
        mb = installed_mb(p)
        out[p] = dict(latest=info['version'], released=str(last[0])[:10], n24=n24, licence=lic,
                      wheels=sorted(w), installed_mb=mb)
        ws = ' '.join(x for x in ('310', '311', '312', '313', '314', '314t') if x in w)
        print(f"| {p} | {info['version']} | {str(last[0])[:10]} | {n24} | {lic} | {ws} | "
              f"{'' if mb is None else f'{mb:.0f}'} |")
    json.dump(out, open(os.path.join(ROOT, 'results', 'raw', 'pypi.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
