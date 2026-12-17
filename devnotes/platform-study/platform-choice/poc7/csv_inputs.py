"""Read SEC product CSVs through the repository's modelx Data cells.

Only the field contract comes from round2. Values, dimensions and policy order
are derived from the CSVs on each load. The input directory supplies data only,
never executable model source.
"""
import json
import os
from pathlib import Path
import re
from types import SimpleNamespace
from uuid import uuid4

import modelx as mx
import numpy as np
import pandas as pd


STUDY = Path(__file__).resolve().parents[2]
PRODUCTS = STUDY.parents[1] / 'lifelib/libraries/uslib/products'
FOLDERS = {
    'myga': 'fixed_deferred_annuity',
    'va': 'variable_annuity',
    'ulsg': 'guaranteed_ul',
}


def _key(product):
    if product == 'unseen':
        return 'ulsg'
    if product not in FOLDERS:
        raise ValueError(f'unknown CSV product {product}')
    return product


def product_dir(product, root=None):
    """The root contains the three product folders, like uslib/products."""
    if root is None:
        root = os.environ.get('POC7_CSV_ROOT', PRODUCTS)
    return (Path(root) / FOLDERS[_key(product)]).resolve(strict=True)


def schema(product):
    key = _key(product)
    task = 'unseen' if key == 'ulsg' else key
    return json.loads((STUDY / 'round2' / (task + '-inputs') / 'data.json').read_text())


def _point_id(text):
    # The original Data.point_id rejects 2**53 and above as a precaution
    # against float conversion. Parse the decimal text as an integer throughout.
    if not re.fullmatch(r'[+-]?[0-9]+', text):
        raise ValueError(f'invalid point_id {text!r}')
    value = int(text)
    if not -(1 << 63) <= value < 1 << 63:
        raise ValueError(f'point_id outside Int64 {text!r}')
    return value


class _CsvReader:
    """A local reference on Data, so unrelated pandas users are unaffected."""
    def __getattr__(self, name):
        return getattr(pd, name)

    @staticmethod
    def read_csv(path, **options):
        # pandas 2's default parser rounds some shipped money values differently.
        options['float_precision'] = 'round_trip'
        if options.get('index_col') == 'point_id':
            options['converters'] = {'point_id': _point_id}
        return pd.read_csv(path, **options)


def load(product, root=None):
    """Return Python integers and owned, little-endian, column-major ndarrays."""
    key = _key(product)
    directory = product_dir(key, root)
    contract = schema(key)
    source = PRODUCTS / FOLDERS[key] / (key.upper() + '_US_SEC')
    previous = mx.cur_model()
    model = mx.read_model(source, name='CsvInputs' + uuid4().hex)
    try:
        data = model.Data
        data.pd = _CsvReader()
        data.input_dir[()] = directory
        index = data.model_point_table().index
        if not len(index) or not index.is_unique or index.dtype != np.dtype('int64'):
            raise ValueError('expected nonempty unique Int64 point_id')
        ids = index.to_numpy(dtype=np.int64)
        data.point_id[()] = ids
        values = {}
        for name, spec in contract.items():
            field = getattr(data, name)
            value = field if spec.get('access') == 'attribute' else field()
            if spec['kind'] == 'scalar':
                if not isinstance(value, (int, np.integer)):
                    raise TypeError(f'expected integer {name}')
                values[name] = int(value)
                continue
            array = np.asarray(value)
            dtype = np.dtype(spec['dtype'])
            if array.dtype != dtype or array.ndim != len(spec['shape']):
                raise ValueError(f'unexpected dtype or rank for {name}')
            if np.isinf(array).any():
                raise ValueError(f'infinite input in {name}')
            # VA uses NaNs for unpopulated subaccount slots. Preserve their bits.
            values[name] = np.array(array, dtype=dtype.newbyteorder('<'), order='F', copy=True)
        return values
    finally:
        model.close()
        if previous is not None:
            mx.cur_model(previous)


class Table:
    def __init__(self, values):
        self.a = values

    def __getitem__(self, key):
        return self.a[key].item()


def namespace(values, contract):
    """Match Projection's data.NAME() and data.NAME reference conventions."""
    if isinstance(contract, str):
        contract = schema(contract)
    if set(values) != set(contract):
        raise ValueError('CSV fields differ from the projection contract')
    data = SimpleNamespace()
    for name, spec in contract.items():
        value = values[name]
        if spec['kind'] == 'array':
            value = Table(value)
        setattr(data, name, value if spec.get('access') == 'attribute' else lambda x=value: x)
    return data
