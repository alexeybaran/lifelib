"""What a user can click into, per representation (live modelx, 50 loans, path 1)."""
import sys

import env

env.use_kernel(True)
import numpy as np        # noqa: E402
import absparams as P     # noqa: E402
import absmodel as MD     # noqa: E402
import pool as L          # noqa: E402

pool = L.make_pool(50)
act = P.VIEWS_PER_PATH
out = []
pr = out.append
for rep in ('a', 'b', 'c'):
    m = MD.build_model(rep, pool, name=f'I{rep}')
    m.Val.date_vk(1, 5)
    view = m.Views.of(1, 5, 2)
    pr(f'== representation {rep}')
    if rep == 'a':
        ln = m.Loan[7, view]                  # loan 7, date 5 (month 60), key rate 10y
        pr(f'Loan[7, view].bal(70) = {ln.bal(70):.6f}; smm(70) = {ln.smm(70):.6e}; '
           f'mdr(70) = {ln.mdr(70):.6e}; cum(69) = {ln.cum(69):.6f}; rate(70) = {ln.rate(70):.6f}')
        for node in ln.bal.precedents(70):
            pr(f'  precedent: {node!r}')
        pr(f'  state at v0 (from the path): st(0..3) = {[round(ln.st(k), 6) for k in range(4)]}')
        pr(f'  items in Loan after collect: {len(m.Loan.itemspaces)} (collect items released; '
           f'Loan[7, view] made on demand)')
    elif rep == 'b':
        vc = m.Vec[view, 0]
        pr(f'Vec[view, 0].bal(70) -> ndarray {np.asarray(vc.bal(70)).shape}; loan 7: '
           f'{np.asarray(vc.bal(70))[7]:.6f}; smm(70)[7] = {np.asarray(vc.smm(70))[7]:.6e}')
        pr(f'  precedents of bal(70): {[repr(x) for x in vc.bal.precedents(70)][:6]}')
    else:
        rows = np.asarray(m.Kern.run(view)[0])
        pr(f'Kern.run(view): pool rows {rows.shape}; inside a loan: nothing cached. One loan by '
           f're-running the kernel on rows 7..8:')
        kd = MD.kerndrv
        st = kd.state_at(m.Kern.run(act)[1], 5)
        t = m.Mkt.table(1)[view % P.VIEWS_PER_PATH]
        r7, _ = kd.run(MD.kerndrv.__dict__.get('K') or __import__('loankernel'), m.Kern.pool(), 60,
                       st, t[0], t[1], r0=7, r1=8, prm=m.Kern.prm)
        pr(f'  loan 7 balance at 70: {r7[3, 70]:.6f} (no smm / mdr / cum per month)')
    wf = m.WF[view]
    pr(f'WF[view].bal(70, 2) = {wf.bal(70, 2):.2f}; precedents: '
       f'{[repr(x) for x in wf.bal.precedents(70, 2)]}')
    m.close()
text = '\n'.join(out)
print(text)
(env.HERE / 'results' / 'inspection.txt').write_text(text + '\n')
