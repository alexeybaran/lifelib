"""Reproduce the experimental native fund-date searches used by the benchmark."""

from copy import deepcopy
import importlib

import numpy as np


def bound_override(code, cell):
    code = code.replace(' space not None):', ' space not None, bound_values_override=None):')
    original = f'''        bound_values = np.empty(self.book.nrows, dtype=np.int64)
        for row in range(self.book.nrows):
            count = self.space[row].{cell}()
            if not isinstance(count, (int, np.integer)):
                raise TypeError("Bound policy Cell {cell} must return an integer")
            bound_values[row] = count'''
    assert code.count(original) == 1
    body = '\n'.join('    ' + line for line in original.splitlines())
    return code.replace(original, f'''        if bound_values_override is None:
{body}
        else:
            bound_values = bound_values_override''')


def scan_source(name, plan, spec, package, cells):
    from modelx_cython.prepared_loops import _emitter, _schedule_nodes, _validate

    output = {'ULB_UK_SEC': 'av_pp', 'WP_UK_SEC': 'units'}[name]
    scan = deepcopy(plan)
    assert scan['month']['max_delay'] == 0
    groups = dict(cur=scan['month']['cells'], const_ref=scan['constants'],
                  call_pure=scan['pure_functions'], call_keyed=scan['keyed_functions'])
    lookup = {(kind, c['name']): c for kind, group in groups.items() for c in group}
    live = {('cur', output), ('const_ref', scan['horizon']['constant'])}
    pending = list(live)
    while pending:
        cell = lookup[pending.pop()]
        for node in _schedule_nodes(cell['stmts']):
            role = node.get('op')
            key = ('cur' if role == 'hist' else role, node.get('name'))
            if key in lookup and key not in live:
                live.add(key)
                pending.append(key)
    for kind, group in groups.items():
        group[:] = [c for c in group if (kind, c['name']) in live]
        for c in group:
            c.pop('bind_monthly', None)
    # The full product caches supply the extent for this auxiliary projection.
    scan['inputs']['T'] = 1358
    scan['quantities'] = [dict(name=output, cell=output, index=0, delay=0)]
    _validate(scan, spec)
    generated = _emitter(scan, spec, package + '._mx_classes', '_c_Projection').render()
    generated = bound_override(generated, cells[0])
    return generated + f'''
    def first_at_or_below(self, const i64[::1] starts, double threshold):
        cdef State state
        cdef i64 nd, tick, start
        self.check_ready()
        if starts.shape[0] != self.book.nrows:
            raise ValueError("Invalid search start array")
        out = np.full(self.book.nrows, -1, dtype=np.int64)
        cdef i64[::1] view = out
        for nd in range(self.book.nrows):
            initialize(&self.book, nd, &state, 1358)
            start = starts[nd]
            for tick in range(state.length):
                if state.err or start >= state.length:
                    break
                interior(&self.book, nd, &state, tick)
                if tick >= start and state.v_{output} <= threshold:
                    view[nd] = tick
                    break
            if state.err:
                raise ValueError((nd, state.err, state.cell_error))
        return out
'''


def compile_scan(name, work, settings):
    from modelx_cython.prepared_loops import _validate
    from schedule import compile_extensions, resolve_schedule

    plan, spec = resolve_schedule(name, work, settings)
    _validate(plan, spec)
    package = name + '_nomx_cy'
    path = work / package
    cells = list(spec['bound_cells'].values())
    if len(cells) != 1:
        raise ValueError(f'{name} needs one bound policy Cell for its fund search')
    native = path / '_mx_prepared_loop.pyx'
    native.write_text(bound_override(native.read_text(), cells[0]))
    scan = path / '_mx_prepared_scan.pyx'
    scan.write_text(scan_source(name, plan, spec, package, cells))
    compile_extensions(work, [native, scan])


def bound_fund_dates(product, package, model):
    projection = model.Projection
    data = model.Data
    scan = importlib.import_module(package + '._mx_prepared_scan')
    duration = np.asarray(data.duration_mth())
    horizon = 12 * (int(projection.omega_age) - np.asarray(data.age_at_entry()))
    start = np.maximum(0, -duration)
    if product == 'ULB_UK_SEC':
        stop = horizon - duration
        search = scan.PreparedLoop(projection, stop)
        hit = search.first_at_or_below(start, projection.depletion_threshold)
        return np.where(hit >= 0, hit, stop)
    unitised = np.asarray(data.chassis_code()) == projection.UWP_BOND
    horizon = np.where(unitised, horizon, 12 * np.asarray(data.policy_term()))
    start = np.where(unitised & (np.asarray(data.wd_rate()) > 0), start, horizon - duration)
    search = scan.PreparedLoop(projection, horizon + 1)
    hit = search.first_at_or_below(start, 1e-9)
    return np.where((hit >= 0) & (hit < 1357), hit + duration, horizon + 1)
