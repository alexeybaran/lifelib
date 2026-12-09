"""Hazards under the import_module arrangements.  Run from this directory with a modelx on
PYTHONPATH: PYTHONPATH=<modelx>:.:../s2:../s1:../s1/user python hazards.py <out.json>
(1) base order; a helper turned into a Cell; star-composed module; (2) copy: of a derived Space,
independence; (3) cached months: Cells policy on two paths, input change live and exported."""
import importlib
import json
import os
import shutil
import sys

import modelx as mx
import numpy as np

import almx
from compare import same
import stubcore as core
from blocks import AllInOne, Book, Liabilities, Market, Outputs, Run, StarCompose, Strategy

out = {'modelx': os.path.dirname(mx.__file__)}
BOOK, LIAB = '../s1/data/book.csv', '../s1/data/liab.npy'


def err(f):
    try:
        r = f()
        return r if isinstance(r, (bool, int, float, str, list)) else repr(r)
    except Exception as e:
        lines = [x for x in str(e).splitlines() if x.strip()]
        msg = next((x for x in lines if 'Error' in x and 'FormulaError' not in x),
                   lines[-1] if lines else '')
        return f'ERROR {type(e).__name__}: {msg}'


m = mx.new_model('H')
mods = (Book, Market, Liabilities, Strategy, Outputs, Run)
B = [m.import_module(b, refs=b.REFS) for b in mods]
A = m.new_space('A', bases=B, formula=lambda path: None)
Z = m.new_space('Z', bases=B[::-1], formula=lambda path: None)
for s in (A, Z):
    s.book_file, s.liab_file, s.detail_year = BOOK, LIAB, 11
out['reversed_bases_identical'] = bool(same(A[0].result(), Z[0].result()))
out['check_bases_library_blocks'] = err(lambda: (almx.check_bases(A), 'no collision')[1])
# a user's own outputs block (a copy of the library's, formula changed) listed after Outputs
My = B[4].copy(m, 'MyOutputs')
My.outputs.formula = lambda: [core.aggregated(by), core.detail(3)]
C = m.new_space('C', bases=B[:5] + [My, B[5]], formula=lambda path: None)
C.book_file, C.liab_file = BOOK, LIAB
out['user_block_after_Outputs_used'] = any(k == 'detail_value' for k in C[0].result())
out['check_bases_user_block'] = err(lambda: almx.check_bases(C))
S = m.import_module(StarCompose)
out['star_composed_module_cells'] = sorted(S.cells)

# copy
Ac = A.copy(m, 'Acopy')
out['copy_of_derived_bases_cells'] = [[b.name for b in Ac.bases], sorted(Ac.cells)]
out['copy_of_derived_result'] = err(lambda: Ac[0].result()['cash'][137])
R1 = m.import_module(AllInOne, name='R1', refs=AllInOne.REFS, formula=lambda path: None)
R1.book_file, R1.liab_file = BOOK, LIAB
r0 = R1[0].result()
R2 = R1.copy(m, 'R2')
out['copy_itemspaces_source_copy'] = [len(R1.itemspaces), len(R2.itemspaces)]
R2.floor = 0.02
out['copy_independent_after_ref_change'] = bool(
    np.array_equal(R1[0].result()['cash'], r0['cash'])
    and not np.array_equal(R2[0].result()['cash'], r0['cash']))
R1.months = 600            # same value: does it clear the copy or the source?
out['source_after_setting_same_value_identical'] = bool(np.array_equal(R1[0].result()['cash'], r0['cash']))

# cached months: funding Cells on two paths, ItemSpaces
P = m.import_module(AllInOne, name='P', refs=dict(AllInOne.REFS, npaths=2), formula=lambda path: None)
P.book_file, P.liab_file = BOOK, LIAB
P.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], outputs(), floor)
book, liab = core.read_book(BOOK), np.load(LIAB)
fn = [core.run(book, core.paths(2, 7)[p], liab, core.Policies([core.prorata_funding],
                                                             [core.aggregated('cls')]),
               core.FixedProportions())[0] for p in range(2)]
out['cells_policy_two_paths_equal_function'] = all(
    np.array_equal(P[p].result()['cash'], fn[p]['cash']) for p in range(2))
out['cells_inspect_need_net_s_85'] = [float(P[0].need(85)), float(P[0].net(85)), float(P[0].s(85))]
n = len(R1.itemspaces)
R1.floor = 0.02
fresh = core.run(book, core.paths(1, 7)[0], liab, core.Policies([core.prorata_funding],
                                                                [core.aggregated('cls')], 0.02),
                 core.FixedProportions())[0]
out['live_input_change_itemspaces_before_after'] = [n, len(R1.itemspaces)]
out['live_input_change_correct'] = bool(np.array_equal(R1[0].result()['cash'], fresh['cash']))
R1.floor = 0.01

# exported: Reference set after an ItemSpace exists
tag = 'fork' if 'm2-modelx' in out['modelx'] else 'installed'
EXP = f'results/_export_hazards_{tag}'
shutil.rmtree(EXP, ignore_errors=True)
mx.export_model(m, os.path.join(EXP, f'H_{tag}_nomx'))
sys.path.insert(0, EXP)
E = importlib.import_module(f'H_{tag}_nomx').mx_model
E.R1[0].result()
out['exported_set_ref_after_items'] = err(lambda: (setattr(E.R1, 'floor', 0.02), 'no error')[1])
st = E.R1[0].result()
out['exported_result_after_ref_change'] = (
    'stale (old numbers)' if np.array_equal(st['cash'], r0['cash'])
    else 'correct' if np.array_equal(st['cash'], fresh['cash']) else 'other')
out['exported_max_abs_cash_diff_vs_correct'] = float(np.abs(st['cash'] - fresh['cash']).max())
E2 = type(E)()
E2.R1.floor = 0.02
out['exported_fresh_instance_correct'] = bool(np.array_equal(E2.R1[0].result()['cash'], fresh['cash']))
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print(json.dumps(out, indent=1))
