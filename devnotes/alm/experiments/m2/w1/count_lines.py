"""Lines of kernel code of nkern/kreal.pyx by part (code lines: no blank, comment or docstring
lines).  -> results/lines.json"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2] / 'm2' / 'native' / 'nkern'
ORDER = {'_ddot_address', 'set_plain', 'plain', 'fma3', '_ps_init', '_ins_clean', '_ps_resize',
         '_ps_add', '_ps_from', '_ps_merge', '_union_order', 'union_order', 'PSet', '_dot'}
VALUATION = {'_vtab', '_bkc', '_cxc', '_dfd_c', '_sc_clear', '_leg_value_c', '_val',
             '_check_df'}
TIMERS = {'_now'}


def code_lines(lines):
    indoc = False
    out = []
    for i, l in enumerate(lines):
        s = l.strip()
        if indoc:
            if '"""' in s:
                indoc = False
            continue
        if s.startswith(('"""', 'r"""')):
            if s.count('"""') == 1:
                indoc = True
            continue
        if not s or s.startswith('#'):
            continue
        out.append(i)
    return out


def main():
    lines = (SRC / 'kreal.pyx').read_text().split('\n')
    code = code_lines(lines)
    owner = {}
    cur = None
    for i, l in enumerate(lines):
        m = re.match(r'(?:cpdef|cdef|def)\s+(?:inline\s+)?(?:class\s+|struct\s+)?[\w\s\*]*?(\w+)\s*[\(:]', l)
        if m and not l[0].isspace():
            cur = m.group(1)
        elif l and not l[0].isspace() and not l.startswith('#'):
            cur = '<module>'
        owner[i] = cur
    parts = {'order_emulation': 0, 'valuation_from_N2': 0, 'timers': 0, 'real_state': 0}
    # inline [ORDER] blocks inside real-state functions: the plain-order branch of k_close and
    # the compensated sum of k_fund (counted by hand-marked ranges)
    inline = 0
    for i in code:
        o = owner[i]
        if o in ORDER or (o == '<module>' and re.search(r'DDOT|PLAIN|SETMAX|DEF LP', lines[i])):
            parts['order_emulation'] += 1
        elif o in VALUATION or (o == '<module>' and re.search(r'DFDAY|DF =|DF\b', lines[i])):
            parts['valuation_from_N2'] += 1
        elif o in TIMERS or re.search(r'_now\(\)|\.tm\[', lines[i]):
            parts['timers'] += 1
        else:
            parts['real_state'] += 1
    # the inline emulation in real-state functions
    txt = '\n'.join(lines)
    a = txt.index('# [ORDER] (O4)')
    b = txt.index('A += cmp_', a)
    inline += len([l for l in txt[a:b].split('\n') if l.strip() and not l.strip().startswith('#')])
    a = txt.index('if PLAIN:                           # library order')
    b = txt.index('m = _union_order(a, na, b, nb_, o)', a)
    inline += len([l for l in txt[a:b].split('\n') if l.strip()]) + 1
    parts['order_inline_in_real_state'] = inline
    pxd = (SRC / 'kreal.pxd').read_text().split('\n')
    out = dict(pyx_total_lines=len(lines), pyx_code_lines=len(code), parts=parts,
               pxd_code_lines=sum(1 for l in pxd if l.strip() and not l.strip().startswith('#')))
    (HERE / 'results' / 'lines.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == '__main__':
    main()
