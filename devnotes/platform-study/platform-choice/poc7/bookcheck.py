"""Validate the public VA position axis before deriving a Python or native worker."""
import json
from pathlib import Path
import numpy as np


def positions(book, values=None):
    schema=json.loads((book/'data.json').read_text())
    def table(name):
        info=schema[name]
        if info['dtype']!='int64':
            raise ValueError(f'{name} must be Int64')
        if values is not None:
            return values[name]
        return np.fromfile(book/'data'/(name+'.bin'),'<i8').reshape(info['shape'],order='F')
    counts=table('fund_sub_count')
    positions=table('fund_sub_ids')
    if counts.ndim!=1 or positions.shape!=(len(counts),9):
        raise ValueError('unsupported position table shape')
    if (counts<0).any() or (counts>positions.shape[1]).any():
        raise ValueError('unsupported subaccount width')
    for count,row in zip(counts,positions):
        if any(key<0 or key>=10 for key in row[:count]):
            raise ValueError('position outside key domain')
