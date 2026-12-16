"""Nonblind holdouts, committed independently before implementation.

1. On shipped data add a guarded two-month fee via fee_by_amount. Replace
the helper body with a 1.375% charge plus a fixed 0.125 if positive, else zero.
2. On the new book below and shipped control add 2.75 to the opening
account value at month 1 only when three positions are held. No fee change.
"""
import json
import shutil
import numpy as np


def reference(case, cells):
    if case == 'h1':
        cells['expenses'] = cells['expenses'].rstrip() + (
            ' + ((0.125 + premiums(t - 2) * 0.01375) if t >= 2 and premiums(t - 2) > 0 else 0.0)\n')
    elif case == 'h2':
        cells['av_pp'] = cells['av_pp'].replace(
            'return total', 'if subaccount_count() == 3 and t == 1:\n        total += 2.75\n    return total')


def book(root, source):
    dest = root / 'holdout'
    shutil.copytree(source, dest)
    specs = json.loads((dest / 'data.json').read_text())

    def a(name):
        s = specs[name]
        return np.memmap(dest / 'data' / (name + '.bin'), s['dtype'], 'r+',
                         shape=tuple(s['shape']), order='F')

    a('fund_sub_count')[1] = a('fund_sub_id_last')[1] = 3
    a('fund_sub_ids')[1, 2] = 3
    a('fund_held')[1, 3] = 1
    a('alloc_array')[1, 1:4] = [.45, .4, .15]
    a('fund_expense_array')[1, 3] = a('fund_expense_array')[1, 1]
    a('return_array')[:, 3, :] = a('return_array')[:, 1, :]
    a('return_first_mths')[:, 3] = a('return_first_mths')[:, 1]
    init = a('sa_pp_init_array')
    init[:, 3] = init[:, 1] / 4
    init[:, 1] -= init[:, 3]
    return dest
