"""Load X-ABS in one runtime: live (built here), export or compiled (from BUILD/<rep><tag>/).

    m = runtime.Runtime(rep, rt).fresh(pool, cdr_mult=1.0, workers=1)

Export/compiled: a new instance of the built model class with the pool bound before any
calculation (exported and compiled models have no invalidation).
"""
import sys

import env

KERN = env.use_kernel(True)

import absparams as P     # noqa: E402
import absmodel as MD     # noqa: E402


class Runtime:
    def __init__(self, rep, rt):
        self.rep, self.rt = rep, rt
        self._live = []
        if rt != 'live':
            sys.path.insert(0, str(env.BUILD / f'{rep}{env.TAG}'))
            pkg = __import__('model_cy' if rt == 'compiled' else 'model')
            if rt == 'compiled':
                import model_cy._mx_classes as cls
                assert cls.__file__.endswith('.so'), cls.__file__
            self.base = pkg.mx_model

    def fresh(self, pool, cdr_mult=1.0, workers=1, template=None, revolve=0, nested=0):
        cdr = P.CDR_BASE * cdr_mult
        if self.rt == 'live':
            while self._live:
                self._live.pop().close()
            old = P.CDR_BASE
            P.CDR_BASE = cdr
            try:
                m = MD.build_model(self.rep, pool, template=template, revolve=revolve, nested=nested)
            finally:
                P.CDR_BASE = old
            self._live.append(m)
        else:
            m = type(self.base)()
            MD.set_pool(m, pool, self.rep, template, revolve, nested)
            if self.rep == 'a':
                m.Loan.cdr_base = cdr
            elif self.rep == 'b':
                m.Vec.cdr_base = cdr
            else:
                old = P.CDR_BASE
                P.CDR_BASE = cdr
                m.Kern.prm = MD.kerndrv.params()
                P.CDR_BASE = old
        if workers != 1:
            m._mx_collect_workers = workers
        return m
