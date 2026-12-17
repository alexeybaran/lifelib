"""Offline evaluator for direct CSV reports and Linux file access traces."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import numpy as np

HERE = Path(__file__).resolve().parent
CASES = ('myga-base','myga-transfer','base-2','amount2-2','ulsg-base','S-fee')
FOLDERS = ('fixed_deferred_annuity','variable_annuity','guaranteed_ul')
REQUIRED = {
    FOLDERS[0]: 'surr_charge_table surr_charge_age_cap rate_scenario withdrawal_table mva_factor_table',
    FOLDERS[1]: 'fund_table return_scenario_sec rate_scenario_sec gawa_pct_table cdsc_table transaction_table',
    FOLDERS[2]: 'coi_rates corridor_factors class_factor_table lapse_table surr_charge_table rop_table',
}
MODES = ('recursive','cpu')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def complete_lines(trace):
    # strace interleaves worker system calls when several threads are active.
    pending = {}
    for line in trace.read_text().splitlines():
        pid, _, body = line.partition(' ')
        if body.endswith('<unfinished ...>'):
            pending[pid] = line.removesuffix('<unfinished ...>').rstrip()
        elif body.lstrip().startswith('<... ') and ' resumed>' in body:
            yield pending.pop(pid) + body.split(' resumed>',1)[1]
        else:
            yield line


def inspect_trace(trace, route, directory):
    reads, programs = set(), {}
    runtime = {'C':'dotnet', 'J':'julia'}.get(route)
    for line in complete_lines(trace):
        if match := re.search(r'openat\([^,]+, "([^"]+)", O_RDONLY.* = [0-9]+$',line):
            path = Path(match[1])
            if path.suffix=='.bin' and 'data' in path.parts:
                raise ValueError(f'binary input in {trace.name}: {path}')
            pid = line.split()[0]
            if (path.suffix=='.csv' and path.parent==directory and
                    (not runtime or programs.get(pid)==runtime)):
                reads.add(path.name)
        if match := re.search(r'execve\("([^"]+)".* = 0$',line):
            programs[line.split()[0]] = Path(match[1]).name
    names = REQUIRED[directory.name].split() + ['model_point_table_sec', 'mort_table']
    missing = {name+'.csv' for name in names} - reads
    if missing:
        raise ValueError(f'missing source tables in {trace}: {sorted(missing)}')
    if runtime and any(p.lower().startswith(('python','pypy')) for p in programs.values()):
        raise ValueError(f'Python in native worker trace {trace}')
    return sorted(reads)


def inspect(root, gold, products, key, case, mode):
    route = key[0]
    product = FOLDERS[CASES.index(case)//2]
    compiled = key=='P-compiled'
    tag = f'compiled-{case}' if compiled else f'{route}-{case}-{mode}'
    trace = root/(tag+'.trace')
    files = inspect_trace(trace,route,(products/product).resolve())
    tables = {file:digest(products/product/file) for file in files}
    if compiled:
        row = json.loads((root/(tag+'.log')).read_text())
        if row['side']!='F' or row['case']!=case or row['checked']['strict_errors'] or row['timing']['book']!='shipped':
            raise ValueError(tag)
        for file in files:
            if row['csv']['tables'][file]!=tables[file]:
                raise ValueError('changed compiled input '+file)
        checked = row['checked']
    else:
        folder = root/tag
        with np.load(gold/(case+'.npz')) as oracle:
            for field in ('ids','flags'):
                if not np.array_equal(np.fromfile(folder/(field+'.bin'),'<i8'),oracle[field].ravel()):
                    raise ValueError(f'{tag} {field}')
            expected = oracle['values']
            if case=='base-2':
                expected = expected[:,:20,:]
            values = np.fromfile(folder/'values.bin','<f8').reshape(expected.shape)
            error = np.abs(values-expected)
            bad = ~np.isfinite(values) | ~np.isfinite(expected) | ((expected==0)&(values!=0)) | (error > 1e-6+1e-10*np.abs(expected))
            if bad.any():
                raise ValueError((tag,np.argwhere(bad)[0]))
            checked = dict(values=values.size,output_sha256=digest(folder/'values.bin'),
                           max_abs_error=float(error.max()),strict_errors=0)
    return dict(route=route,implementation=key,case=case,mode=mode,checked=checked,
                csv=tables,trace_sha256=digest(trace))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('gold',type=Path)
    parser.add_argument('--products',type=Path,default=HERE.parents[3]/'lifelib/libraries/uslib/products')
    args=parser.parse_args()
    for key in ('P-compiled','P','C','J'):
        for case in CASES:
            for mode in (('recursive',) if key=='P-compiled' else MODES):
                print(json.dumps(inspect(args.root,args.gold,args.products,key,case,mode),sort_keys=True),flush=True)


if __name__=='__main__':
    main()
