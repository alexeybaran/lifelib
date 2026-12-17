"""Opt-in editable P candidates. The paired handover controls remain untouched."""
import json
import os
from pathlib import Path
import shutil

from incumbent import change, controls


def enabled(side):
    return side == 'F' and os.environ.get('POC7_WIDE') == '1'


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
    patch.write_text(recursive_stage(src))
    stamp = controls.invoke(command, work/'log', env=env, timeout=600)
    pyx = build/'sec_gather.pyx'
    if ' += p.' not in pyx.read_text() or 'invalid native projection extent' not in pyx.read_text():
        raise ValueError('missing checked additive gather')
    receipt.update(patch=controls.digest(patch), gather_source=controls.digest(pyx), build=stamp)
    (work/'wide.json').write_text(json.dumps(receipt,sort_keys=True))
    return [patch,work/'wide.json',pyx,src/'gather_gen.py',src/'sec_build.py']
