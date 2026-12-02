"""Load the ABS-2 model in one runtime: live (built here), export or compiled (BUILD/model<tag>).

    R = Runtime('compiled');  m = R.fresh(pool, template, sched, workers=1, method=0, ...)

Export / compiled: a new instance of the built model class with the tape and the Behaviour
inputs bound before any calculation (exported and compiled models have no invalidation).
"""
import sys

import env

env.use_lib(True)

import model as MD      # noqa: E402
import params as P      # noqa: E402


class Runtime:
    def __init__(self, rt):
        self.rt = rt
        self._live = []
        if rt != 'live':
            sys.path.insert(0, str(env.BUILD / f'model{env.TAG}'))
            pkg = __import__('model_cy' if rt == 'compiled' else 'abs2x')
            if rt == 'compiled':
                import model_cy._mx_classes as cls
                assert cls.__file__.endswith('.so'), cls.__file__
            self.base = pkg.mx_model

    def fresh(self, pool, template=None, sched=None, workers=1, terms=None, **inputs):
        if self.rt == 'live':
            while self._live:
                self._live.pop().close()
            m = MD.build_model(pool, template, sched, **inputs)
            self._live.append(m)
        else:
            m = type(self.base)()
            for k, v in MD.data_refs(pool, template, sched).items():
                setattr(m.Data, k, v)
            for k, v in inputs.items():
                setattr(m.Behaviour, k, v)
        for k, v in (terms or {}).items():
            setattr(m.Terms, k, v)
        if workers != 1:
            m._mx_collect_workers = workers
        return m
