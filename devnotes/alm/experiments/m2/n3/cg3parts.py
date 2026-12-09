"""Summarise a callgrind region (cg3_run.py) as N1's cgparts.py does, plus the calls into the
interpreter by (caller, callee), and those whose caller is a link function of the asset model.

usage: python cg3parts.py FILE  -> JSON on stdout
Link functions (generated names in /root/alm_build/m2/n3/a/KL_O3/cy/NKL_nomx_cy/_mx_classes.py):
the Cells liab, lpay, liab_pv of Run (methods, ``_f_`` functions, ``_mx_cache_entry_39/40`` and
``_mx_dense_formula_39/40``), the held-array functions of lpay's field ``_mx_ta_5``, and every
function of the class _c_Liab (methods; ``_mx_cache_entry_41..44``, ``_mx_dense_formula_41..44``).
"""
import collections as C
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'n1'))
import cgparts  # noqa: E402

LINK_RE = re.compile(r'(_c_Run_\d*_?(f_)?(liab|lpay|liab_pv)$|_c_Liab|_mx_ta_5$'
                     r'|_mx_cache_entry_(39|40|41|42|43|44)(_inbounds)?$|_mx_dense_formula_(39|40|41|42|43|44)$)')


def parse_pairs(path):
    """Calls from a non-interpreter object into python3, by (caller, callee)."""
    names = {}

    def nm(kind, s):
        m = cgparts.NAME_RE.match(s)
        if not m:
            return s
        i, n = m.groups()
        if n is not None:
            names[(kind, i)] = n
        return names.get((kind, i), i)
    ob = fn = cob = cfn = None
    pairs = C.Counter()
    pending = None
    for line in open(path):
        line = line.rstrip('\n')
        if line.startswith('ob='):
            ob = nm('ob', line[3:]); continue
        if line.startswith(('fl=', 'fi=', 'fe=', 'cfi=', 'cfl=')):
            continue
        if line.startswith('fn='):
            fn = nm('fn', line[3:]); cob = None; continue
        if line.startswith('cob='):
            cob = nm('ob', line[4:]); continue
        if line.startswith('cfn='):
            cfn = nm('fn', line[4:]); continue
        if line.startswith('calls='):
            pending = int(line[6:].split()[0]); continue
        if line and (line[0].isdigit() or line[0] in '+-*'):
            if pending is not None:
                callee_ob = cob or ob
                if 'python3' in (callee_ob or '') and 'python3' not in (ob or ''):
                    pairs[(fn, cfn)] += pending
                pending = None; cob = None
    return pairs


def main(path):
    import io, contextlib
    buf = io.StringIO()
    old = sys.argv
    sys.argv = ['cgparts', path]
    with contextlib.redirect_stdout(buf):
        cgparts.main()
    sys.argv = old
    out = json.loads(buf.getvalue())
    pairs = parse_pairs(path)
    rx = LINK_RE
    out['cross_by_caller'] = {f'{a} -> {b}': v for (a, b), v in pairs.most_common(40)}
    out['cross_from_link'] = {f'{a} -> {b}': v for (a, b), v in pairs.items() if rx.search(a or '')}
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
