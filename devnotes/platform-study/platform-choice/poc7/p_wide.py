"""Opt-in editable P candidates. The paired handover controls remain untouched."""
import json
import os
from pathlib import Path
import shutil

from incumbent import change, controls


def enabled(side):
    return side == 'F' and (os.environ.get('POC7_WIDE') == '1' or turbo_enabled())


def cpp_stage(work, env):
    # The source is already a private copy of the checked effective schedule.
    from p_experiment import edit, ARCHIVE
    cpp = work/'cpp'
    patch = work/'wide.patch'
    patch.write_text(edit(cpp, 'combined'))
    for key in list(env):
        if key.startswith('PILOT_') and key != 'PILOT_CXXFLAGS_EXTRA':
            del env[key]
    env['PILOT_SPEED'] = 'cache,hist'
    return dict(variant='combined', archive=controls.digest(ARCHIVE),
                patch=controls.digest(patch), generator=controls.digest(cpp/'gen.py'),
                host=controls.digest(cpp/'host/pilot.cpp'))


def cpp_check(binary, report):
    log = (binary.parent/'speed.txt').read_text()
    header = binary.parent/'model.h'
    flags = report['toolchain']['cxxflags'].split()
    if not log.startswith('PILOT_SPEED=cache,hist\n') or 'gen speed ' not in log:
        raise ValueError('missing wide generator receipt')
    if not {'-ffp-contract=off', '-fno-fast-math'} <= set(flags) or report['pgo'] != 'off':
        raise ValueError('unexpected wide compiler settings')
    return dict(generator_log=log, header=controls.digest(header))


def recursive_stage(src):
    # Both shipped and timed paths use the same compiled gather. A shipped
    # row starts at zero. Each worker's total is private to a single pass.
    gen = src/'gather_gen.py'
    patch = change(gen, "    lines.append('    for t in range(n):')", """    lines.extend([
        f'    if out.shape[0] != {len(calls)} or n < 0 or n > out.shape[1]:',
        "        raise ValueError('invalid native projection extent')",
        '    for t in range(n):'])""")
    patch += change(gen, 'out[{q}, t] = p.', 'out[{q}, t] += p.')
    patch += change(src/'myga.py', '''    def native_outputs(model, i):
        p = model.Projection[i]
        out = np.zeros((len(plan), T))
        gather(p, out)
        del p, model.Projection[i]
        return out''', '''    def native_outputs(model, i, out=None):
        if out is None:
            out = np.zeros((len(plan), T), dtype=np.float64)
        p = model.Projection[i]
        try:
            gather(p, out)
            return out
        finally:
            del p, model.Projection[i]''')
    patch += change(src/'sec_run.py', '''        row = np.asarray(outputs(model, i), dtype=float)
        acc = row.copy() if acc is None else acc + row''',
                    '''        acc = outputs(model, i, acc)''')
    return patch


def recursive_build(root, case, work, build, env, command):
    src = work/'pilot/incumbent/src'
    key = build.name
    patch = work/'wide.patch'
    # Reuse only an already shipped, byte-verified editable candidate with the
    # same projection and build driver. Never import an H or stock module.
    previous = root.parent/'mx2cy'/case/'F'
    reuse = (previous/'identity.json').is_file() and (root.parent/'incumbent.jsonl').is_file()
    receipt = dict(variant='active-gather', reused_model=False)
    if reuse:
        identity = previous/'identity.json'
        digest = controls.digest(identity)
        with (root.parent/'incumbent.jsonl').open() as stream:
            if not any(row['case']==case and row['side']=='F' and row['timing']['book']=='shipped'
                       and row['artifact']==digest for row in map(json.loads,stream)):
                raise ValueError('missing verified editable model')
        hashes = json.loads(identity.read_text())
        if 'effective.json' not in hashes or any(controls.digest(previous/name)!=value for name,value in hashes.items()):
            raise ValueError('stale base model')
        for path in ('effective.json','pilot/incumbent/src/sec_build.py',
                     'pilot/incumbent/src/sec_models.py',f'pilot-package/{key}-inputs/results.json'):
            if (previous/path).read_bytes() != (work/path).read_bytes():
                raise ValueError('incompatible base '+path)
        old = previous/'build'/key
        package, = old.glob('*_US_SEC_nomx_cy')
        name = package.name.removesuffix('_nomx_cy')
        build.mkdir(parents=True)
        for folder in (package, old/(name+'_nomx')):
            shutil.copytree(folder, build/folder.name, ignore=shutil.ignore_patterns('*.c','__pycache__'))
        for module in (build/package.name).glob('*.so'):
            if controls.digest(module) != hashes[str(module.relative_to(work))]:
                raise ValueError('stale copied extension')
        for path in [old/'compile.log', *old.glob('*.csv')]:
            shutil.copyfile(path, build/path.name)
        command = [work/'venv/bin/python',src/'gather_gen.py',build,name,
                   work/'pilot-package'/(key+'-inputs')/'results.json']
        receipt.update(reused_model=True, source_identity=digest)
    transform=recursive_stage(src)
    if turbo_enabled():
        import gather_inline
        transform+=turbo_stage(src)
        transform+=gather_inline.stage(src, change)
        receipt['inline_gather']=gather_inline.enabled()
        receipt['variant']='pooled-gather'
    patch.write_text(transform)
    stamp = controls.invoke(command, work/'log', env=env, timeout=600)
    pyx = build/'sec_gather.pyx'
    if ' += p.' not in pyx.read_text() or 'invalid native projection extent' not in pyx.read_text():
        raise ValueError('missing checked additive gather')
    if turbo_enabled():
        pxd,=build.glob('*_US_SEC_nomx_cy/_mx_classes.pxd')
        if 'memset(&p._has_' not in pyx.read_text() or 'p.idx = policy_idx' not in pyx.read_text():
            raise ValueError('missing pooled projection')
        receipt.update(layout=controls.digest(pxd),fast_sites=pyx.read_text().count(' += p._v_'))
    if receipt.get('inline_gather'):
        receipt['inline_sites']=pyx.read_text().count('# inline dense report:')
        if not receipt['inline_sites']:
            raise ValueError('no eligible dense output wrappers')
    receipt.update(patch=controls.digest(patch), gather_source=controls.digest(pyx), build=stamp)
    (work/'wide.json').write_text(json.dumps(receipt,sort_keys=True))
    return [patch,work/'wide.json',pyx,src/'gather_gen.py',src/'sec_build.py']


def turbo_enabled():
    return os.environ.get('POC7_TURBO')=='1'


def turbo_gather(build, name, lines):
    """Emit the private-worker reset from the actual mx2cy declaration."""
    import re
    pxd=(Path(build)/(name+'_nomx_cy')/'_mx_classes.pxd').read_text()
    marker='cdef class _c_Projection(_mx_sys.BaseSpace):'
    if pxd.count(marker)!=1:
        raise ValueError('unknown Projection ABI')
    layout=pxd.split(marker)[1].split('\ncdef class ')[0]
    fields={}
    for line in layout.splitlines():
        if line.startswith('    cdef ') and '(' not in line:
            field_type,field=line.strip()[5:].rsplit(' ',1)
            if field in fields or not field.isidentifier():
                raise ValueError('ambiguous Projection field')
            fields[field]=field_type
    if fields.get('idx')!='public long long' or fields.get('_has_proj_len')!='bint':
        raise ValueError('expected indexed projection with scalar length cache')
    reset=[]
    dense={}
    for field,typ in fields.items():
        if field.startswith('_has_'):
            cell=field[5:]
            value=fields['_v_'+cell]
            if typ=='bint' and '[' not in value:
                reset.append(f'p.{field} = False')
                continue
            if not re.fullmatch(r'short(\[[1-9][0-9]*\])+',typ):
                raise ValueError('unsupported memo flag '+field)
            dims=typ[5:]
            if value not in [t+dims for t in ('double','long long','bint')]:
                raise ValueError('unknown dense value type '+value)
            dense[cell]=re.findall(r'\d+',dims)
            first='[0]'*len(dense[cell])
            reset.append(f'memset(&p.{field}{first}, 0, sizeof(p.{field}))')
        elif field.startswith('_mx_power_') and typ=='_mx_sys.PowerMemo':
            reset.append(f'p.{field}.ready = False')
        elif re.fullmatch(r'_mx_ta_\d+_ready',field) and typ=='bint':
            reset.append(f'p.{field} = False')
        elif re.fullmatch(r'_mx_ta_\d+',field) and typ.startswith('const ') and field+'_ready' in fields:
            continue
        elif field.startswith('_v_') and '_has_'+field[3:] in fields:
            continue
        elif field.startswith('_v_') and re.fullmatch(r'_mx_helper_[0-9a-f]+[.]NumericCache',typ):
            reset.append(f'p.{field}.reset()')
        elif not typ.startswith('public '):
            raise ValueError('unrecognized private state '+field)
    if not dense:
        raise ValueError('missing dense Projection cache')
    # Preserve demand order. The exact receiver's completed value is the same
    # value the public method returns. Every miss and out-of-range key still
    # goes through the generated public method with its original checks.
    for i,line in enumerate(lines):
        match=re.fullmatch(r'(        out\[\d+, t\] \+= )(p\.(\w+)\(([^()]*)\))',line)
        if not match:
            continue
        prefix,call,cell,indices=match.groups()
        args=indices.split(', ')
        if cell not in dense or len(args)!=len(dense[cell]) or not all(
                a.isidentifier() or re.fullmatch(r'-?[0-9]+',a) for a in args):
            continue
        bounds=' and '.join(f'0 <= {arg} < {width}' for arg,width in zip(args,dense[cell]))
        sub=''.join('['+arg+']' for arg in args)
        lines[i]=prefix+f'p._v_{cell}{sub} if {bounds} and p._has_{cell}{sub} else {call}'
    start=lines.index('def gather(_c_Projection p, double[:, ::1] out):')
    lines[start:start+2]=[
        'from libc.string cimport memset',
        'def gather(_c_Projection p, double[:, ::1] out, long long policy_idx):',
        '    cdef long long t, n',
        '    if type(p) is not _c_Projection or p._mx_spaces or p._mx_itemspaces or p._mx_cells:',
        "        raise ValueError('expected private childless Projection')",
        '    if policy_idx:',
        *['        '+line for line in reset],
        '    p.idx = policy_idx',
        '    n = p.proj_len()',
    ]
    return lines


def turbo_stage(src):
    import inspect
    gen=src/'gather_gen.py'
    anchor='def generate(build, name, results):'
    patch=change(gen,anchor,inspect.getsource(turbo_gather)+'\n\n'+anchor)
    anchor="    lines.append('    return n')"
    patch+=change(gen,anchor,anchor+'\n    turbo_gather(build, name, lines)')
    patch+=change(src/'myga.py', '''    def native_outputs(model, i, out=None):
        if out is None:
            out = np.zeros((len(plan), T), dtype=np.float64)
        p = model.Projection[i]
        try:
            gather(p, out)
            return out
        finally:
            del p, model.Projection[i]''', '''    def native_outputs(p, i, out=None):
        if out is None:
            out = np.zeros((len(plan), T), dtype=np.float64)
        gather(p, out, i)
        return out''')
    patch+=change(src/'sec_run.py', '''    if not total:
        return [np.asarray(outputs(model, i), dtype=float) for i in range(n)]
    acc = None
    for i in range(n):
        acc = outputs(model, i, acc)
    return acc, n''', '''    base = model.Projection
    slots = base._mx_itemspaces
    if slots or n < 1:
        raise ValueError('expected fresh nonempty worker')
    p = base[0]
    acc = None
    rows = []
    i = 0
    try:
        for i in range(n):
            if i:
                slots[i] = slots.pop(i-1)
            if total:
                acc = outputs(p, i, acc)
            else:
                rows.append(outputs(p, i))
        return (acc, n) if total else rows
    finally:
        del base[i]''')
    return patch
