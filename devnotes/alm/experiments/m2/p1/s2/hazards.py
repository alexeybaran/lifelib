"""S1's two silent failures, on the modelx-native options:
(1) base order (N1): reorder the library blocks; add a user block that collides; almx.check_bases.
(2) cached months: funding Cells on two paths as ItemSpaces; an input changed after a run (live:
    recomputed; exported: StaleItemSpaceError; fresh instance); state(t) re-runs inside an item.
(3) months as Cells (A2c) in N3, for the note: identical numbers, recursion depth.
Run from this directory: PYTHONPATH=.:../s1:../s1/user python hazards.py -> results/hazards.json"""
import importlib
import json
import os
import shutil
import sys

import modelx as mx
import numpy as np

import almx
import stubcore as core

out = {}
book = core.read_book('../s1/data/book.csv')
liab = np.load('../s1/data/liab.npy')


def cash(r):
    return r['cash']


# ---------------------------------------------------------------- (1) base order, N1
m = mx.read_model('lib/ALMBlocks', name='Order')
blocks = [m.Book, m.Market, m.Liabilities, m.Strategy, m.Outputs, m.Run]
A = m.new_space('A', bases=blocks, formula=lambda path: None)
B = m.new_space('B', bases=blocks[::-1], formula=lambda path: None)
for s in (A, B):
    s.book_file, s.liab_file, s.detail_year = '../s1/data/book.csv', '../s1/data/liab.npy', 11
out['n1_reversed_bases_identical'] = all(np.array_equal(A[0].result()[k], B[0].result()[k])
                                         for k in ('cash', 'value', 'value_by'))
almx.check_bases(A)
out['n1_library_blocks_check_bases'] = 'no collision'
# a user's own block that redefines outputs(), listed after the library's Outputs
My = m.new_space('MyOutputs')
My.new_cells('outputs', formula=lambda: [core.aggregated('cls'), core.detail(3)])
My.core = core
C = m.new_space('C', bases=blocks[:5] + [My, m.Run], formula=lambda path: None)
C.book_file, C.liab_file = '../s1/data/book.csv', '../s1/data/liab.npy'
out['n1_user_block_after_Outputs_detail_present'] = 'detail_value' in C[0].result()
try:
    almx.check_bases(C)
except ValueError as e:
    out['n1_user_block_check_bases_error'] = str(e)

# ---------------------------------------------------------------- (2) cached months, N3
t = mx.read_model('lib/R1Template', name='Paths')
R = t.Run
R.book, R.liab_cf, R.scen = book, liab, core.paths(2, 7)
R.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], list(outputs), floor)
cells_p = [R[p].result() for p in range(2)]
fn_p = [core.run(book, R.scen[p], liab, core.Policies([core.prorata_funding],
                                                     [core.aggregated('cls')]),
                 core.FixedProportions())[0] for p in range(2)]
out['n3_cells_policy_two_paths_identical_to_function'] = all(
    np.array_equal(cash(a), cash(b)) for a, b in zip(cells_p, fn_p))
out['n3_cells_policy_state600_equals_result'] = bool(R[1].state(600).cash == cells_p[1]['cash'][599])
out['n3_inspect_cells_need_net_s_85_path0'] = [float(R[0].need(85)), float(R[0].net(85)), float(R[0].s(85))]
n_items = len(R.itemspaces)
R.floor = 0.02                                    # an input changed after the run (live)
out['n3_live_itemspaces_before_after_input_change'] = [n_items, len(R.itemspaces)]
fresh = core.run(book, R.scen[0], liab, core.Policies([core.prorata_funding],
                                                      [core.aggregated('cls')], 0.02),
                 core.FixedProportions())[0]
out['n3_live_recomputed_after_input_change_correct'] = bool(np.array_equal(cash(R[0].result()),
                                                                           cash(fresh)))
R.floor = 0.01
# exported
EXP = 'results/_export_hazards'
shutil.rmtree(EXP, ignore_errors=True)
mx.export_model(t, os.path.join(EXP, 'Paths_nomx'))
sys.path.insert(0, EXP)
E = importlib.import_module('Paths_nomx').mx_model
E.Run[0].result()
try:
    E.Run.floor = 0.02
    out['exported_set_ref_after_items'] = 'no error'
    st = E.Run[0].result()
    out['exported_after_ref_change_result_is_stale'] = bool(
        np.array_equal(cash(st), cash(cells_p[0])) and not np.array_equal(cash(st), cash(fresh)))
    out['exported_after_ref_change_max_abs_cash_diff_vs_correct'] = float(
        np.abs(cash(st) - cash(fresh)).max())
except Exception as e:
    out['exported_set_ref_after_items'] = f'{type(e).__module__}.{type(e).__name__}: {e}'
E2 = type(E)()
E2.Run.floor = 0.02
out['exported_fresh_instance_correct'] = bool(np.array_equal(cash(E2.Run[0].result()), cash(fresh)))

# ---------------------------------------------------------------- (3) months as Cells (A2c), N3
a = mx.read_model('lib/R1Template', name='MonthsAsCells')
S = a.Run
S.book, S.liab_cf = book, liab


def month_(t):
    c = core.opening(book) if t == 0 else month_(t - 1)[0]
    return core.step(c, core.month_inputs(t, rates(), liab_cf), policies(), strategy)


S.new_cells('month_', formula=month_)
try:
    c137 = S[0].month_(137)[1]['cash']
    c599 = S[0].month_(599)[1]['cash']
    ref = S[0].result()
    out['a2c_identical_cash_137_599'] = bool(c137 == ref['cash'][137] and c599 == ref['cash'][599])
    out['a2c_values_kept'] = len(S[0].month_)
except Exception as e:
    out['a2c_error'] = f'{type(e).__name__}: {str(e)[:300]}'
json.dump(out, open('results/hazards.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
