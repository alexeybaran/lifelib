"""Representation (a): one Space `Assets` whose Cells call the batch kernel (bondkernel)."""
import numpy as np

import book as B
import cells_a
import kernel_driver


def refs(c, mkt):
    return {'issue_arr': c['issue'], 'term_arr': c['term'], 'day_arr': c['day'],
            'coupon_arr': c['coupon'], 'zspread_arr': c['zspread'], 'cohort_arr': c['cohort'],
            'curve': mkt['curve'], 'knots_arr': mkt['knots'], 'keys_arr': mkt['keys'],
            'valtime_arr': mkt['val_time'], 'decm_arr': mkt['dec_months']}


def build_model(c, mkt, name='XUnitA'):
    import modelx as mx
    model = mx.new_model(name)
    model.new_space_from_module(cells_a, name='Assets', refs={
        **refs(c, mkt), 'np': np, 'bm': B, 'kd': kernel_driver})
    return model


def set_inputs(model, c, mkt):
    for k, v in refs(c, mkt).items():
        setattr(model.Assets, k, v)
