"""Representation (c): one Space `Arr` of per-month / per-date array Cells."""
import numpy as np

import book as B
import model_a


def build_model(c, mkt, name='XUnitC'):
    import modelx as mx
    import cells_c
    model = mx.new_model(name)
    model.new_space_from_module(cells_c, name='Arr', refs={
        **model_a.refs(c, mkt), 'np': np, 'civil': B.days_from_civil, 'base_year': B.BASE_YEAR,
        'base_days': B.BASE_DAYS, 'bp': B.BP})
    return model


def set_inputs(model, c, mkt):
    for k, v in model_a.refs(c, mkt).items():
        setattr(model.Arr, k, v)
