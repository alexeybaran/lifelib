"""Resolve native schedules using modelx-cython's planner and emitter."""

import gzip
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace


def resolve_schedule(name, work, settings):
    from modelx_cython.builder import ModuleInfo
    from modelx_cython.config import TransSpec
    from modelx_cython.monthly_planner import create_plan
    from modelx_cython.parser import ModuleVisitor
    from modelx_cython.tracer import MxCallTraceLogger

    exported = name + '_nomx'
    sys.path.insert(0, str(work))
    try:
        archive = importlib.import_module(exported + '._mx_model')
        module = exported + '._mx_classes'
        source = (work / exported / '_mx_classes.py').read_text()
        visitor = ModuleVisitor(module, source)
        config = TransSpec(settings)
        info = ModuleInfo(module, visitor, MxCallTraceLogger(exported), config)
        unit = SimpleNamespace(source=source, module_info=info)
        plan, spec, _ = create_plan(work, config.prepared_loop, unit, '_c_Projection', archive.mx_model)
        return plan, spec
    finally:
        sys.path.pop(0)


def compile_extensions(work, sources):
    from build import run

    modules = [str(file.relative_to(work)) for file in sources]
    setup = f'''from setuptools import setup
from Cython.Build import cythonize
setup(ext_modules=cythonize({modules!r}, compiler_directives={{'freethreading_compatible': True}}))
'''
    run([sys.executable, '-c', setup, 'build_ext', '--inplace'], work, 'schedule.log')


def replay_schedule(name, work, model, settings):
    from modelx_cython.prepared_loops import _emitter, _uses_floating_power, _validate

    path = Path(__file__).with_name('plans') / (name + '.json.gz')
    if not path.is_file():
        return
    with gzip.open(path, 'rt', encoding='utf-8') as file:
        snapshot = json.load(file)
    for source, digest in snapshot['source_sha256'].items():
        if sha256((model / source).read_bytes()).hexdigest() != digest:
            raise ValueError(f'{name} source has changed since its benchmark schedule was captured')
    current, spec = resolve_schedule(name, work, settings)
    plan = snapshot['plan']
    if (plan['inputs'] != current['inputs'] or plan['quantities'] != current['quantities']
            or _uses_floating_power(plan) != _uses_floating_power(current)):
        raise ValueError(f'{name} benchmark schedule has a different report or input layout')
    _validate(plan, spec)
    package = name + '_nomx_cy'
    native = work / package / '_mx_prepared_loop.pyx'
    native.write_text(_emitter(plan, spec, package + '._mx_classes', '_c_Projection').render())
    native.with_name('_mx_prepared_plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    compile_extensions(work, [native])
