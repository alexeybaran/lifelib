"""Portable exposure scenarios over checked, per-policy VA projections."""
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE.parent/'end-to-end-trial/eval'))
from check import validate, require

HEADER = ['point_id:int64','scenario:int64','exposure:float64']


def int64(text):
    n = int(text)
    if not -(2**63) <= n < 2**63:
        raise ValueError('outside Int64')
    return n


def join(text, ids):
    reader = csv.reader(io.StringIO(text))
    if next(reader) != HEADER:
        raise ValueError('wrong schema')
    table = {}
    for point, scenario, amount in reader:
        key = int64(point)
        if key in table:
            raise ValueError('duplicate policy')
        exposure = float(amount)
        if not math.isfinite(exposure) or exposure < 0:
            raise ValueError('invalid exposure')
        table[key] = int64(scenario), exposure
    if set(table) != set(ids) or len(table) != len(ids):
        raise ValueError('missing or unexpected policy')
    return [table[k] for k in ids]


def main(root):
    key = 'amount2-2'
    gold = root/'gold'
    meta = json.loads((gold/f'{key}.json').read_text())
    ids = meta['ids']
    ix = meta['columns'].index('net_cf')
    truth = np.load(gold/f'{key}.npz')['values']
    scenarios = [2**53, 2**53+1]
    header = ','.join(HEADER)+'\n'
    rows = [f'{i},{scenarios[i%2]},{1+i/32}\n' for i in reversed(ids)]
    table = header+''.join(rows)
    (root/'exposure.csv').write_text(table)
    require(join(header+f'{2**53},1,1\n{2**53+1},2,1\n',scenarios)==[(1,1.),(2,1.)],'large IDs')
    for invalid in [table+rows[0],header+''.join(rows[1:])]:
        try:
            join(invalid,ids)
        except ValueError:
            continue
        raise AssertionError('bad join accepted')
    for route in 'PCJ':
        report = root/'screen'/route/key/'recursive/report'
        receipt = validate(report,key,gold)
        ordered = np.fromfile(report/'ids.bin','<i8').tolist()
        values = np.fromfile(report/'values.bin','<f8').reshape(truth.shape)
        start = time.perf_counter()
        mapping = join(table,ordered)
        conversion = time.perf_counter()-start
        dest = root/f'{route}-grouped.csv'
        with dest.open('w') as stream:
            writer = csv.writer(stream)
            writer.writerow(['scenario:int64','month:int64','net_cf:float64'])
            for scenario in scenarios:
                series = sum(values[j,ix]*x for j,(s,x) in enumerate(mapping) if s==scenario)
                writer.writerows((scenario,t,v) for t,v in enumerate(series))
        with dest.open() as stream:
            reader = csv.reader(stream)
            next(reader)
            for s in scenarios:
                for t in range(truth.shape[-1]):
                    scenario,month,value = next(reader)
                    ref = math.fsum(truth[j,ix,t]*(1+i/32) for j,i in enumerate(ids) if i%2==s-2**53)
                    require((int64(scenario),int(month))==(s,t),'group order')
                    require(abs(float(value)-ref)<=1e-6+1e-10*abs(ref) and
                            (ref!=0 or float(value)==0),'group mismatch',s,t)
            require(next(reader,None) is None,'extra rows')
        print(json.dumps(dict(route=route,status='pass',input=hashlib.sha256(table.encode()).hexdigest(),
              projection=receipt['hashes'],conversion_s=conversion,groups=scenarios,
              rejected=['duplicate','missing'],rows=2*truth.shape[-1],
              export=hashlib.sha256(dest.read_bytes()).hexdigest())))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
