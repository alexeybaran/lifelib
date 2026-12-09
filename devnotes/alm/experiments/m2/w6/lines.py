"""Lines of code a user reads or writes to change one part, by form: top-level definitions
(Cython ``def / cpdef / cdef`` functions and classes of nkern/kbookb.pyx; Cells of the formula
modules) assigned to parts by name; lines counted without blank and comment-only lines
(docstrings counted: they are read).  The month layer is the same text in every form.
Also: number of Cells (formulas) per form.
-> results/lines.json"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
M2 = HERE.parents[2] / 'm2'

PARTS = {
    'valuation_receipts_margin': dict(
        kern=['_ab', '_nb', '_val', '_lvb', '_Rb', 'k_pre', 'k_rec', 'k_mtm_pre', 'k_vsum',
              'k_mtm_open'],
        K=['pre', 'receipts', 'mtm_pre', 'vsum_pre', 'coll_open'],
        C=['pv_u', 'pvc_u', 'pvd_u', 'coll_open', 'receipts', 'mtm_pre', 'vsum_pre']),
    'decision_funding': dict(
        kern=['_trade_cash', '_tradable', 'k_decide', 'k_fund', 'k_tc', 'k_kind', 'k_s', 'k_cost',
              'k_x', 'k_f'],
        K=['trades', 'fund', 'tcash'],
        C=['hcls', 'hsv', 'lvs', 'at', 'hsum', 'w', 'tau', 'hsbar', 'newc', 'xit', 'buyit', 'hsk',
           'xx', 'xf', 'buy', 'fct', 'fnet', 'fs', 'cost', 'tcash']),
    'book_update': dict(
        kern=['_stride', '_U', '_Uw', '_dq', 'k_close'],
        K=['closed'],
        C=['wpv', 'scale', 'units0', 'units', 'trade']),
    'closing_sums': dict(kern=['k_mtm_post', 'k_mv'], K=['mtm_post', 'mv'], C=['mtm_post', 'mv']),
}
# k_close holds both the book update and the closing sums (one function); its lines are counted
# under book_update.


def defs(path, cython):
    """{name: code lines} of the top-level definitions."""
    pat = re.compile(r'^(?:cpdef|cdef|def|class)\s+(?:class\s+)?(?:inline\s+)?(?:[\w\[\]\*]+\s+)*?\**(\w+)\s*[\(:]')
    out, cur = {}, None
    for ln in path.read_text().splitlines():
        if ln and not ln[0].isspace() and not ln.startswith('#'):
            m = pat.match(ln)
            cur = m.group(1) if m else None
            if cur:
                out[cur] = 0
        if cur and ln.strip() and not ln.strip().startswith('#'):
            out[cur] += 1
    return out


def code_lines(path):
    return sum(1 for ln in path.read_text().splitlines() if ln.strip() and not ln.strip().startswith('#'))


def main():
    kern = defs(M2 / 'native' / 'nkern' / 'kbookb.pyx', True)
    mods = {f: defs(M2 / (m + '.py'), False) for f, m in
            (('K', 'nform_kb'), ('C', 'nform_cb'), ('KP', 'nform_kpb'))}
    month = ['target', 'cash_open', 'cash_prev', 'coll_prev', 'cash_pre', 'coll_pre', 'vm_pre',
             'cash_call', 'liq_pre', 'cash_rep_pre', 'collf_pre', 'value_pre', 'floor', 'need',
             'coll', 'vm', 'pre_sweep', 'sweep', 'cash', 'cash_rep', 'collf', 'value']
    out = dict(files=dict(kbookb_pyx=code_lines(M2 / 'native' / 'nkern' / 'kbookb.pyx'),
                          kbookb_pxd=code_lines(M2 / 'native' / 'nkern' / 'kbookb.pxd'),
                          nform_kb=code_lines(M2 / 'nform_kb.py'), nform_cb=code_lines(M2 / 'nform_cb.py'),
                          nform_kpb=code_lines(M2 / 'nform_kpb.py')),
               cells={f: len(d) for f, d in mods.items()},
               month_layer=dict(cells=len(month), lines=sum(mods['C'][c] for c in month)))
    parts = {}
    for p, d in PARTS.items():
        kl = sum(kern.get(x, 0) for x in d['kern'])
        missing = [x for x in d['kern'] if x not in kern] + [x for x in d['K'] if x not in mods['K']] \
            + [x for x in d['C'] if x not in mods['C']]
        parts[p] = dict(K_kernel_lines=kl, K_formula_lines=sum(mods['K'][x] for x in d['K']),
                        K_cells=len(d['K']), C_formula_lines=sum(mods['C'][x] for x in d['C']),
                        C_cells=len(d['C']), missing=missing)
    out['parts'] = parts
    infra_k = [x for x in kern if not any(x in d['kern'] for d in PARTS.values())]
    out['K_kernel_other'] = {x: kern[x] for x in infra_k}
    c_index = ['nbuy', 'qlo', 'nq', 'qdec', 'qcls', 'qrow', 'grow', 'book', 'prow', 'birth']
    out['C_index_cells'] = dict(cells=len(c_index), lines=sum(mods['C'][x] for x in c_index))
    (HERE / 'results' / 'lines.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != 'K_kernel_other'}, indent=1))
    print('kernel other', sum(out['K_kernel_other'].values()), out['K_kernel_other'])


if __name__ == '__main__':
    main()
