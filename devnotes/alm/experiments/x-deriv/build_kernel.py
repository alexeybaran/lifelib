"""Compile xd/legkern.py (and bench/dedicated.py) with Cython into $XD_BUILD (outside the repo)."""
import os
import shutil
import sys
from pathlib import Path

from Cython.Build import cythonize
from setuptools import Extension
from setuptools.dist import Distribution

HERE = Path(__file__).resolve().parent
BUILD = Path(os.environ.get("XD_BUILD", os.path.expanduser("~/alm_build/x-deriv/build")))
BUILD.mkdir(parents=True, exist_ok=True)
SRC = {"xd_legkern": HERE / "xd" / "legkern.py", "xd_dedicated": HERE / "bench" / "dedicated.py",
       # X-UNIT's fixed-bond kernel, compiled unchanged, as the fixed-kernel baseline
       "xd_xunit_bondkernel": HERE.parent / "x-unit" / "bondkernel.py"}
exts = []
for name, src in SRC.items():
    if not src.exists():
        continue
    dst = BUILD / (name + ".py")
    shutil.copy(src, dst)
    exts.append(Extension(name, [str(dst)], extra_compile_args=["-O3"]))
os.chdir(BUILD)
mods = cythonize(exts, language_level=3, annotate=True, quiet=True)
dist = Distribution({"ext_modules": mods})
cmd = dist.get_command_obj("build_ext")
cmd.inplace = True
cmd.build_temp = str(BUILD / "tmp")
dist.run_command("build_ext")
print("built", [e.name for e in exts], "in", BUILD)
