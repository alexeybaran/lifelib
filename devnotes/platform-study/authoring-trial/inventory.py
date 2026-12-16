"""Physical source lines and generated files. No weighting or line-based platform score."""
import json
from worker import *
def inventory(work):
    shared=HERE.parent
    def files(paths):
        return {str(p.relative_to(shared)):len(p.read_bytes().splitlines()) for p in paths}
    record={
      'shared':files([HERE/f for f in ['lower.py','worker.py','native.py','collect.py']]),
      'pin_planner':files(sorted((shared/'gpu-pilot/looptool').glob('*.py'))),
      'pin_driver':files([shared/'verified'/f for f in ['derive.py','experiment.py','oracle.py']]),
      'pin_backend':files([shared/'gpu-pilot/backends/cpp'/f for f in ['gen.py','host/pilot.cpp','run.sh']]),
      'pin_native':files([*sorted((shared/'native-study/cs').glob('*.cs')),shared/'native-study/julia/NativeCells.jl',
           shared/'native-study/cs/models/va.cs',shared/'native-study/julia/models/va.jl']),
      'routes':{}
    }
    for route in ['py','cs','jl']:
        author=e.read(work/(route+'2')/'amount2.json')
        info=e.read(work/f'{route}-amount2.json')
        root=Path(info['stage'])
        generated=root/'cpp/build/va/f64/bin'
        record['routes'][route]=dict(
            sources=files(sorted(p for p in (HERE/route).iterdir() if p.suffix in ['.cs','.csproj','.py','.jl'])),
            emitted_ir_lines={k:len(v.splitlines()) for k,v in author['cells'].items()},
            generated_bytes={p.name:p.stat().st_size for p in [root/'schedule/va.json',generated/'pilot',
               *generated.glob('*.h'),*generated.glob('*.cu')]})
    print(json.dumps(record,indent=2))
if __name__=='__main__':inventory(Path(sys.argv[1]))
