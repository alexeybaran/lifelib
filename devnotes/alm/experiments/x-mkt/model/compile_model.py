"""Export and compile a Market variant of dv01_sec (as dv01_sec/compiled.py does for the
original), into a build directory outside the repository.

    compile_model.py VARIANT BUILD_DIR      VARIANT: scalarA | scalarB | context | context_std

scalarA: dv01_sec as shipped (Market.rate dense: X-SKEL's build A);
scalarB: the same with Market.rate in the hash store (X-SKEL's build B);
context: Market over MarketContext, monthly grid; context_std: the 30-node grid.
"""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_mkt  # noqa: E402

_ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""


def main(variant, folder):
    folder = Path(folder).expanduser().resolve()
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import compiled as dv
    market = 'scalar' if variant.startswith('scalar') else 'context'
    grid = 'standard' if variant == 'context_std' else 'monthly'
    m = build_mkt.build_model(market, grid, model_name=f'X{variant}')
    try:
        dv.copy_inputs(folder)
        locked = ['ESG', 'Market', 'Data', 'Actual'] + (['Scenarios'] if market == 'context' else [])
        m.export(folder / 'model', locked_spaces=locked)
        spec = dv.spec(m)
        mk = spec['spaces']['Market']
        if variant != 'scalarA':
            mk['cells'] = {'rate': {'max_dense_entries': 1}, 'price': {'max_dense_entries': 1}}
        if market == 'context':
            spec['spaces']['Scenarios'] = {'cells_param_size': {
                'scen_id': spec['spaces']['ESG']['cells_param_size']['scen_id'],
                'shock': (-1, 64), 'as_of_month': (0, 1202)}}
        (folder / 'spec.py').write_text(repr(spec) + '\n')
    finally:
        m.close()
    shutil.copyfile(Path(dv.__file__).parent / 'sample.py', folder / 'sample_dv01.py')
    shutil.copyfile(HERE / 'sample_mkt.py', folder / 'sample.py')
    with open(folder / 'compile.log', 'w') as fh:
        r = subprocess.run([sys.executable, '-c', _ENTRY, 'model', '--sample', 'sample.py',
                            '--spec', 'spec.py'], cwd=folder, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode:
        raise SystemExit(f'compiler failed: see {folder / "compile.log"}')
    print('built', folder)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
