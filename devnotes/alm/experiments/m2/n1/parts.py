"""Self Ir of a callgrind profile (cg_run.py) by asset part, for both forms.

usage: python parts.py PROFILE BUILD_PKG_DIR   -> JSON on stdout
The compiled module's functions are attributed to Cells: ``_c_Run_<cell>`` / ``_f_<cell>``
by name; ``_mx_dense_formula_N`` (a formula body) and ``_mx_cache_entry_N`` (a cache entry)
by the Cell whose method calls / whose cache they serve, read from the package's
``_mx_classes.py``; ``_mx_held_*`` are the array Cells' element reads.  Kernel functions by
name.  Everything else (the Python runtime, libc, libm, OpenBLAS, the market context and leg
kernel) by object, except where noted.
Parts:
  valuation      per-unit values of instruments: the value table (kernel _ensure, _slot_for,
                 t_* reads; leg kernel, market context, libm, numpy work of the table fill) and
                 form C's per-unit Cells pv_u, pvc_u, pvd_u
  receipts_margin   receipts and derivative MTM by netting set, before and after trades
                 (K: k_pre, k_rec, k_mtm_pre, k_mtm_post, k_mv; C: receipts, mtm_pre, vsum_pre,
                 mtm_post, mv, class sums for reports)
  book_update    units after the month (K: k_close and the cohort order; C: units, trade,
                 instrument index Cells book/birth/grow/prow/units0) and trade cash (K: k_tc,
                 _trade_cash; C: tcash, cost)
  decision_funding  the fixed-proportions decision and pro-rata funding (K: k_vpre, k_decide,
                 k_fund, BLAS ddot; C: hcls ... fct, fnet, fs)
  month_layer    the cash, collateral, sweep and value Cells common to both forms, array reads
  runtime        the compiled runtime's other functions and the Python interpreter
"""
import json, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cgparts  # noqa: E402  (parse)

VAL_K = {'_ensure', '_slot_for', 't_pv', 't_pvc', 't_pvd', 't_lv', 't_R', '_pv', '_lv', '_R', 'k_open',
         'k_mtm_open'}
REC_K = {'k_pre', 'k_rec', 'k_mtm_pre', 'k_mtm_post', 'k_mv', 'dot2'}
BOOK_K = {'k_close', '_union_order', '_ps_from', '_ps_resize', '_ps_add', '_ps_insert', 'k_tc',
          '_trade_cash', '_U'}
DEC_K = {'k_vpre', 'k_decide', 'k_fund', '_dot', '_pw'}
VAL_C = {'pv_u', 'pvc_u', 'pvd_u', 'wpv', 'scale'}
REC_C = {'receipts', 'mtm_pre', 'vsum_pre', 'mtm_post', 'mv', 'coll_open', 'opened', 'pre',
         'mtm_open'}
BOOK_C = {'units', 'trade', 'book', 'birth', 'grow', 'prow', 'units0', 'tcash', 'cost', 'closed',
          'trades', 'fund', 'tcs'}
DEC_C = {'hcls', 'hsv', 'lvs', 'at', 'hsum', 'w', 'tau', 'hsbar', 'newc', 'xit', 'buyit', 'hsk',
         'xx', 'xf', 'buy', 'newsel', 'fct', 'fnet', 'fs', 'value_pre', 'floor', 'need'}
# form C: Cells whose compiled symbol holds an inlined instrument loop of a precedent (coll ->
# mtm_post, cash_call -> vm_pre -> mtm_pre, value_pre -> vsum_pre): counted with receipts and
# margin.  The C split is by symbol and approximate; K's is exact (inclusive kernel costs).
C_INLINED = {'coll', 'cash_call', 'vm_pre', 'vm', 'value_pre'}
VAL_OBJ = ('nlegkern', 'context', 'libm', '_multiarray', 'nstep')


def cell_map(pkg):
    src = (Path(pkg) / '_mx_classes.py').read_text()
    mp = {}
    for m in re.finditer(r'def _f_(\w+)\(self[^\n]*\n\s+return (_mx_dense_formula_\d+)\(', src):
        mp[m.group(2)] = m.group(1)
    for m in re.finditer(r'\ndef (_mx_cache_entry_\d+(?:_inbounds)?)\(.*?\n(?=\S)', src, re.S):
        c = re.search(r'self\._(?:has|v)_(\w+)', m.group(0))
        if c:
            mp[m.group(1)] = c.group(1)
    return mp


SUFFIX = re.compile(r"('\d+|\.(?:isra|constprop|part|cold|lto_priv)(?:\.\d+)?)+$")


def arcs(path):
    """(caller, callee, calls, inclusive Ir) of every call arc, names normalised."""
    names = {}
    def nm(kind, s):
        m = cgparts.NAME_RE.match(s)
        if not m:
            return s
        i, n = m.groups()
        if n is not None:
            names[(kind, i)] = n
        return names.get((kind, i), i)
    fn = cfn = None
    pending = None
    out = []
    for line in open(path):
        line = line.rstrip('\n')
        if line.startswith('fn='):
            fn = SUFFIX.sub('', nm('fn', line[3:])); continue
        if line.startswith('cfn='):
            cfn = SUFFIX.sub('', nm('fn', line[4:])); continue
        if line.startswith(('ob=', 'cob=')):
            nm('ob', line.split('=', 1)[1]); continue
        if line.startswith('calls='):
            pending = int(line[6:].split()[0]); continue
        if pending is not None and line and (line[0].isdigit() or line[0] in '+-*'):
            parts_ = line.split()
            out.append((fn, cfn, pending, int(parts_[1]) if len(parts_) > 1 else 0))
            pending = None
    return out


KPART = {**{k: 'receipts_margin' for k in REC_K}, **{k: 'book_update' for k in BOOK_K},
         **{k: 'decision_funding' for k in DEC_K}}
VROOT = {'_ensure', '_slot_for', 't_pv', 't_pvc', 't_pvd', 't_lv', 't_R', 'k_open', 'k_mtm_open'}


def kname(f):
    m = cgparts.KERN_RE.match(f or '')
    return m.group(1) if m else None


def main(prof, pkg):
    self_ob, self_fn, calls_to, cross, fn_ob = cgparts.parse(prof)
    tot = sum(self_ob.values())
    mp = cell_map(pkg)
    form = 'K' if 'NK_' in str(pkg) else 'C'
    # kernel work, inclusive: entries called from outside the kernel module, and the value
    # table's roots (wherever called; subtracted from the entry that called them)
    parts = Counter()
    kern_incl = 0
    for caller, callee, n, inc in arcs(prof):
        kc, kr = kname(caller), kname(callee)
        if kr is None:
            continue
        if kc is None:                      # an entry called from the compiled Cells
            kern_incl += inc
            if kr in VROOT:
                parts['valuation'] += inc
            else:
                parts[KPART.get(kr, 'other_kernel')] += inc
        elif kr in VROOT and kc not in VROOT:   # the value table under another entry
            parts['valuation'] += inc
            parts[KPART.get(kc, 'other_kernel')] -= inc
    # everything else: self cost of the compiled module's functions by Cell, the rest by object
    cells = Counter()
    rest = 0
    for f, v in self_fn.items():
        if not v:
            continue
        ob = (fn_ob.get(f) or '').split('/')[-1]
        if 'kbook' in ob or kname(f):
            continue                        # in the inclusive kernel costs
        g = SUFFIX.sub('', f)
        mm = re.search(r'_mx_classes_(?:\d+)?(_mx_(?:dense_formula|cache_entry)_\d+(?:_inbounds)?)$', g)
        cm = cgparts.CELL_RE.match(g)
        cell = mp.get(mm.group(1)) if mm else (cm.group(1) if cm else None)
        if cell is None and ('_mx_held' in g or '_mx_hold' in g):
            cell = '(array reads)'
        if cell is None:
            rest += v
            continue
        cells[cell] += v
        part = ('valuation' if cell in VAL_C else 'receipts_margin' if cell in REC_C else
                'book_update' if cell in BOOK_C else 'decision_funding' if cell in DEC_C
                else 'month_layer')
        if form == 'K' and cell in ('value_pre', 'floor', 'need'):
            part = 'decision_funding'
        if form == 'C' and cell in C_INLINED:
            part = 'receipts_margin'
        parts[part] += v
    accounted = sum(parts.values())
    parts['runtime_and_unattributed'] = tot - accounted
    print(json.dumps(dict(profile=prof, total_ir=tot, kernel_inclusive=kern_incl,
                          parts=dict(parts.most_common()),
                          share={k: v / tot for k, v in parts.most_common()},
                          cells_top=dict(cells.most_common(25))), indent=1))


main(sys.argv[1], sys.argv[2])
