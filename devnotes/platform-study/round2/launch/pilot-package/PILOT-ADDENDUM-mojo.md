# Pilot addendum: Mojo

Read with `PILOT-BRIEF.md`. Your platform name is `mojo`: directory `pilot/mojo/`, branch `pilot/mojo`.

## Platform
Mojo 1.2.0, a compiled language with Python-like syntax, static types (`struct`, `fn`/`def`, parametric
types) and native code through MLIR/LLVM. Both styles are written in Mojo: relationships as memoised
methods or functions (one per Cell) on item structs, written by hand or generated from `formulas.json` by a
program you write; direct code as ordinary functions.

Mojo 1.x is newer than most public Mojo code, and its syntax and standard library changed between versions.
Rely on the installed compiler's messages, `mojo --help` and the documentation at `docs.modular.com`, not on
remembered syntax of older versions.

## Installation (part of your budget; about 5 s for the download and install before the pilot)
1. A virtual environment of the system's Python 3 (3.13 here); `pip install mojo==1.2.0` from the Python
   package index (it pulls `mojo-compiler`, `mojo-lldb-libs`, `mblack`; manylinux_2_34 x86_64 wheels, about
   690 MB installed). This gives `bin/mojo` in the environment. Install only from the package index: the
   vendor's own sites (`conda.modular.com`, `dl.modular.com`) are not reachable. Documentation:
   `docs.modular.com` (allowed).
2. `mojo run FILE.mojo` and `mojo build FILE.mojo -o EXE` work; a message "Failed to initialize Crashpad"
   is harmless. Record `mojo --version` (1.2.0 (2016d0cd) before the pilot) and pin the wheel versions
   (`pip freeze`).

## Starting material
The rule of the brief (section 3) applies. No published material in the repositories is written for Mojo.
`INPUTS/dv01/types.json` gives, for every Cell, the Python type it returned and the range of its arguments.

## Things known about the platform (so that you do not lose time on them)
- Python semantics to reproduce: `/` on two ints gives a float, `//` and `%` floor, `**` on floats is the C
  library's `pow`, `max`/`min` return their first argument unless the second is strictly greater/smaller,
  and `bool` values are used as numbers in a few places.
- **`**` on `Float64` and `std.math.exp` are not the C library's functions**: checked before the pilot,
  `1.0234 ** 37.5` and `exp(0.37)` differ from CPython's results by about 1,500 and 1,800 units in the last
  place. `external_call["pow", Float64](a, b)` (from `std.ffi`) calls the C library's `pow` and gave the same
  bits as CPython. The DV01 tolerances (brief, section 6) are tight enough that the difference can matter.
- Parallel work: `std.algorithm.parallelize` or the runtime's tasks; give each worker its own items and
  caches and sum results in policy order. Check the current API in the documentation.
- Python interoperability (`from python import Python`) runs CPython code, not native code: keep it out of
  the inner loops (brief, section 1).
- An executable from `mojo build` links Mojo runtime libraries from the installation
  (`libKGENCompilerRTShared.so`, `libMSupportGlobals.so`, `libAsyncRTRuntimeGlobals.so`, found through the
  run path into the virtual environment).
- Build time is measured: a clean build and a rebuild after touching one relationship.
