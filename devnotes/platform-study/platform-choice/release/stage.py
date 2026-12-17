"""Stage native sources, planners and runtime libraries. No prepared worker or plan."""
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
from control import HERE, STUDY, PINS, extract


def stage(root):
    lib = root / 'libraries'
    extract(os.environ['KIT'], PINS['KIT_REVISION'], lib,
            'pilot/dotnet/src/Runtime/Runtime.cs', 'pilot/dotnet/src/Runtime/Util.cs',
            'pilot/julia/Project.toml', 'pilot/julia/Manifest.toml', 'pilot/julia/PilotCore',
            *['pilot/julia/src/'+x+'.jl' for x in ('Common','ModelIO','Cells','proj_driver')])
    for name in ('native-study','round2','verified'):
        (root/name).symlink_to(STUDY/name, target_is_directory=True)
    # The historical patch targets the original emitter interfaces. Keep its
    # reproduction independent of later converter and cache changes.
    frozen = root/'historical'
    path = 'devnotes/platform-study/native-performance-recovery'
    extract(STUDY.parents[1], '972f0f869bfab125bd321c91a3c1efb3906fc79f', frozen,
            path+'/cs', path+'/jl')
    source = frozen/path
    dest = root/'native'
    for lang in ('cs','jl'):
        shutil.copytree(source/lang, dest/lang, ignore=shutil.ignore_patterns('evidence','bin','obj'))
    shutil.copy(HERE/'Fast.cs',dest/'cs')
    shutil.copy(HERE/'fast.jl',dest/'jl')
    shutil.copy(lib/'pilot/dotnet/src/Runtime/Runtime.cs',dest/'cs/Toolkit.cs')
    shutil.copy(lib/'pilot/dotnet/src/Runtime/Util.cs',dest/'cs')
    shutil.copy(STUDY/'gpu-pilot/backends/dotnet/src/R.cs',dest/'cs/Handover.cs')
    sp.run(['git','apply','--no-index',HERE/'release.patch'],cwd=dest,check=True)
    with (root/'build.log').open('w') as log:
        driver = root/'build/cs/driver'
        env = dict(os.environ, POC5_OUT=str(root/'build'), DOTNET_TieredCompilation='0')
        sp.run(['bash',dest/'cs/replay.sh','myga-base','myga-transfer'],env=env,stdout=log,stderr=log,check=True)
        env.update(CS_REUSE_DRIVER=str(driver), CS_REPORT='benchmark')
        sp.run(['bash',dest/'cs/replay.sh','myga-transfer'],env=env,stdout=log,stderr=log,check=True)


if __name__ == '__main__':
    stage(Path(sys.argv[1]).resolve())
