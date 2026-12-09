# Pilot addendum: Codon

Read with `PILOT-BRIEF.md`. Your platform name is `codon`: directory `pilot/codon/`, branch `pilot/codon`.

## Platform
Codon 0.20.8 (tag `v0.20.8`, built from source with Codon's LLVM fork `codon-20.1.7`; X86 target only, so `@gpu` is not available), an ahead-of-time compiler for a statically typed dialect
of Python. It is not CPython: it compiles whole programs to native code through LLVM, with type inference
and specialisation. Both styles are written in Codon source: relationships as memoised functions or
methods (one per Cell) on item classes, direct code as ordinary functions. The Python formulas of
`formulas.json` are close to Codon source, but not identical (see below).

## Installation (part of your budget)
Codon's own installer and GitHub release downloads are not reachable. A relocatable toolchain built from
Codon's source is published in this repository:
1. `pilot-package/toolchains/codon/install-codon.sh PREFIX` reassembles the archive from its parts, checks
   its SHA-256, unpacks it into `PREFIX` and prints the line to add to `PATH`. `CODON-BUILD.md` beside it
   gives the version, the commit it was built from, and the system packages it needs:
   glibc 2.38 or newer (Ubuntu 24.04 or later), libstdc++ from GCC 13 or newer, `xz-utils` for the install script, and `g++` (Codon calls `g++` to link what `codon build` produces); optionally a libpython with `CODON_PYTHON` set to it for `from python import`. Install missing ones with `apt-get`. Executables made by `codon build` refer to the toolchain's install path, so keep `PREFIX` in place.
2. Run with `codon run -release FILE.py`, build with `codon build -release -exe -o NAME FILE.py`
   (`-lib` for a shared library, `-pyext` for a Python extension module). The default `-debug` mode is
   unoptimised; time only `-release` builds.
3. No package index is needed for Codon itself. Record the toolchain's version, commit and archive hash in
   `setup.json` (`toolchain_versions`).

## Starting material
The rule of the brief (section 3) applies. No published material in the repositories is written for Codon.
`INPUTS/dv01/types.json` gives, for every Cell, the Python type it returned and the range of its arguments.

## What being a Python dialect implies here (from Codon's documentation for this version)
- Every expression has a type known at compile time. An `int` is a 64-bit signed integer (it does not grow).
  Tuples have a fixed length and field types; a sequence whose length is known only at run time is a
  list. A class's fields cannot change at run time. Empty collections may need an annotation
  (`d: dict[int, float] = {}`).
- Python numerical semantics are the default (`-numerics=py`: `//` floors, division by zero raises);
  `-numerics=c` switches to C semantics and must not be used where it changes a result.
- `-fast-math` is off by default; keep it off (brief, section 7). Codon may optimise for the host CPU by
  default; `-disable-native` turns that off.
- Float `**` and `math.exp` compile to LLVM's `pow` and `exp` intrinsics, which call the C library's
  functions at run time; check on a sample that `**` gives the same bits as CPython before relying on it.
- Native standard-library modules include `math`, `json`, `os`, `sys`, `time`, `pathlib`, `functools`,
  `itertools`, `collections`, `threading`; Codon has its own native NumPy (`ndarray` typed by dtype and
  dimension; `np.fromfile(..., dtype=...)` and `ndarray.tofile` exist; arrays read from disk need their
  dtype and dimension given). Other modules are reachable through Python interoperability
  (`from python import X`, which needs `CODON_PYTHON` set to a CPython shared library); values that cross
  that boundary are converted, and code that runs there runs in CPython, not natively, so keep it out of
  the inner loops (brief, section 1: no interpreter in the inner loops).
- modelx itself cannot run inside Codon (it is a dynamic CPython library). Live modelx in a CPython
  process remains the reference.
- Parallel loops: `@par(num_threads=N)` on a `for` loop (OpenMP), or `OMP_NUM_THREADS`. Codon's memory is
  garbage-collected (Boehm GC); give each worker its own items and caches and sum results in policy order.
- A Python extension module built with `codon build -pyext`, or the `@codon.jit` decorator from the Python
  package `codon-jit`, are routes for calling Codon code from Python (dashboard integration); the latter
  needs the package index and a Codon installation at run time.

## Things to record
- Build time is measured: a clean `-release` build and a rebuild after touching one relationship.
