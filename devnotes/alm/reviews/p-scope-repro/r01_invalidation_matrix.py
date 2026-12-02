"""Invalidation of a durable collect result through scoped calls.

Run:  /home/user/alm_build/p-scope/venv/bin/python r01_invalidation_matrix.py

Run(s) is collected over s.  Each item calls scoped Cells/collects of other
Spaces (passing _space), nested up to three levels, and through a solver
callable invoked many times.  The scoped callees read:
  (a) a durable Cells           Data.level(t)
  (b) a Reference               Mkt.factor
  (c) another Space's ItemSpace Curve[s].rate()
  (d) another collect result    Agg.collect().sum.x
  (e) an input value            Data.level[0] = ...
plus edits of the callee formula, of an inherited (base) formula, of a
Space formula, adding/deleting a member, and a solver-driven nest.
Every edit is compared with a freshly built model with the same edit.
"""
import modelx as mx

FAILS = []


def check(name, got, want):
    ok = got == want
    print(('PASS ' if ok else 'FAIL ') + name, got, want)
    if not ok:
        FAILS.append(name)


def bisect(pred, lo, hi, tol=1e-6):
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if pred(mid):
            hi = mid
        else:
            lo = mid
    return round(hi, 4)


def _root():
    return bisect(lambda x: Mid.collect(_space, x).sum.w <= 0, 0.0, 100.0)


def _ctx2(run, t):
    return 3.0 * t + run.s


def _extra_ctx(run, t):
    return extra() + t


def _rate_half():
    return 0.5 * s


def _level5(t):
    return 5.0 + t


def _curve_formula(s):
    return {'refs': {'bump': 1.0}}


def _inner_formula0(outer, q, one):
    return {'refs': {'bump': 0.0}}


def _inner_formula5(outer, q, one):
    return {'refs': {'bump': 5.0}}


def _v_bump():
    return Mkt.context(outer.run, q) * 1.0 + bump


def _one():
    return 1


def _rate5():
    return 0.01 * s + bump


def _v2():
    return 2 * Mkt.context(outer.run, q)


def _shape1(run, t):
    return 1.0 * t


def _shape9(run, t):
    return 9.0 * t


def _ctx_initial(run, t):
    return (Data.level(t) * factor + Curve[run.s].rate() + Agg.collect().sum.x
            + shape(run, t) + run.weight)


def build():
    m = mx.new_model()
    Data = m.new_space('Data')
    Data.new_cells('level', lambda t: 1.0 + t)

    Curve = m.new_space('Curve', formula=lambda s: None)
    Curve.new_cells('rate', lambda: 0.01 * s)

    Agg = m.new_space('Agg', formula=lambda j: None, refs={'js': (1, 2)})
    Agg.new_cells('x', lambda: 10.0 * j)
    Agg.set_collect(over={'j': 'js'}, outputs=lambda: {'sum': {'x': x()}})

    Base = m.new_space('Base')
    Base.new_cells('shape', _shape1)
    Mkt = m.new_space('Mkt', bases=Base,
                      refs={'factor': 2.0, 'Data': Data, 'Curve': Curve, 'Agg': Agg})
    # level 1: scoped Cells reading (a)(b)(c)(d)
    Mkt.new_cells('context', _ctx_initial)

    # level 2 scoped collect, level 3 scoped collect inside it
    Inner = m.new_space('Inner', formula=lambda outer, q, one: None,
                        refs={'Mkt': Mkt, 'ones': (0,)})
    Inner.new_cells('v', lambda: Mkt.context(outer.run, q) * 1.0)
    Inner.set_collect(over={'one': 'ones'}, outputs=lambda: {'sum': {'v': v()}})

    Mid = m.new_space('Mid', formula=lambda run, x, one: None,
                      refs={'Inner': Inner, 'ones': (0,)})
    Mid.new_cells('w', lambda: Inner.collect(_space, 1).sum.v - x)
    Mid.set_collect(over={'one': 'ones'}, outputs=lambda: {'sum': {'w': w()}})
    Inner.formula = _inner_formula0
    Inner.v.formula = _v_bump

    Run = m.new_space('Run', formula=lambda s: None,
                      refs={'Mid': Mid, 'Mkt': Mkt, 'scens': (1, 2, 3),
                            'bisect': bisect, 'weight': 1.0})
    Run.new_cells('run_self', lambda: _space)
    # solver: many scoped Mid.collect calls with different x
    Run.new_cells('root', _root)
    Run.new_cells('ctx0', lambda: Mkt.context(_space, 0))
    Run.set_collect(over={'s': 'scens'},
                    outputs=lambda: {'individual': {'root': root(), 'ctx0': ctx0()}})
    Res = m.new_space('Res', refs={'Run': Run})
    Res.new_cells('table', lambda: tuple((r.root, r.ctx0) for r in Run.collect().individual.values()))
    return m


# Mid's items get the Run item as 'run' and Inner's items get Mid's item as 'outer';
# Inner reads outer.run, i.e. an object of the outermost frame (three levels).

EDITS = {
    'a_durable_cells_formula': lambda m: setattr(m.Data.level, 'formula', _level5),
    'b_reference': lambda m: setattr(m.Mkt, 'factor', 7.0),
    'c_itemspace_formula': lambda m: setattr(m.Curve.rate, 'formula', _rate_half),
    'c_itemspace_space_formula': lambda m: setattr(
        m.Curve, 'formula', _curve_formula) or setattr(m.Curve.rate, 'formula', _rate5),
    'd_other_collect': lambda m: setattr(m.Agg, 'js', (1, 2, 3)),
    'e_input': lambda m: m.Data.level.__setitem__(1, 100.0),
    'callee_formula': lambda m: setattr(m.Mkt.context, 'formula', _ctx2),
    'inherited_formula': lambda m: setattr(m.Base.shape, 'formula', _shape9),
    'inner_formula_l3': lambda m: setattr(m.Inner.v, 'formula', _v2),
    'new_ref_in_callee_space': lambda m: (m.Mkt.new_cells('extra', _one), setattr(
        m.Mkt.context, 'formula', _extra_ctx)),
    'mid_ref': lambda m: setattr(m.Mid, 'ones', (0, 1)),
    'scoped_callee_space_formula': lambda m: setattr(m.Inner, 'formula', _inner_formula5),
    'owner_space_ref_read_via_owner': lambda m: setattr(m.Run, 'weight', 4.0),
    'del_callee_cells_member': lambda m: (m.Mkt.new_cells('tmp', _one), m.Mkt.tmp._impl.spmgr.del_cells(m.Mkt._impl, 'tmp')),
}


def main():
    m = build()
    base = m.Res.table()
    print('baseline', base)
    for name, edit in EDITS.items():
        m = build()
        m.Res.table()
        edit(m)
        got = m.Res.table()
        fresh = build()
        edit(fresh)
        want = fresh.Res.table()
        check(name, got, want)
        if got == base:
            print('   note: edit did not change the answer; test is vacuous for', name)
        m._impl._check_sanity()
        m.close()
        fresh.close()
    print('FAILS:', FAILS)


if __name__ == '__main__':
    main()
