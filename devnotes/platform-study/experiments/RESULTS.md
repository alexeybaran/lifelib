# Experiments for PLATFORM-CHOICE.md: what was run and what came out

Machine: Linux container, 4 cores (Intel Xeon 2.3 GHz, AVX-512), 15 GB. Other work ran on the
machine during the timings (load average about 2), so times are best of 3 and good to about
10 %. Date 2026-12-09. Build outputs are outside the repository, in
`/root/alm_build/platform-study/`. Nothing here depends on the project's own code.

Versions: Python 3.13.18 and free-threaded 3.14.6; NumPy 2.5.5; Numba 0.68.1; JAX 0.12.1;
Polars 2.2.0; rustc 1.97.0; PyO3 0.29.3; maturin 1.16.0; g++ 13.3.
Not run: Julia (its download hosts are outside this session's allowed network; conda-forge was
reachable but is not the official source). Mojo (released 1.0 in August 2026, after the
assistant's knowledge ends; not attempted).

## 1. Bond toy (`toy/`): 2,000 bonds, 64 scenarios, 600 months

`toy/ref.py` defines the model and the numerical contract (plain Python, sums in index order).
Each month: discount tables, coupons and redemptions, reissue at par, pay the liability, value
every bond by a loop over its remaining cash flows, rebalance to a 2 % cash target.

| Implementation | Lines | Build or JIT | 1 thread | 4 threads | Same bits as `ref.py` |
|---|---|---|---|---|---|
| Plain Python `ref.py` | 126 | none | 52 s (1.63 s for 2 scenarios) | — | reference |
| NumPy arrays `numpy_impl.py` | 73 | none | 40.2 s | — | no: 1.9e-15 relative |
| JAX on CPU `jax_impl.py` | 80 | 0.9–3.8 s per process | 4.64 s | 4.71 s | no: 9.7e-15 relative, 96 % of values |
| Numba `numba_impl.py` | 96 | 1.5–1.8 s per process | 1.63 s | 0.57 s | yes |
| C++ `-O2`, OpenMP | 116 | 1.2 s | 1.49 s | 0.51 s | yes |
| C++ `-O3 -march=native` | same | 0.5 s | 1.42 s | — | **no** (fused multiply-add) |
| Rust, sequential `toy/rust` | 149 | 10.7 s first, 0.9–3 s after an edit | 1.67 s | 0.58 s | yes |
| Rust library with observer `rust-engine` | 219 | 3.7 s | 1.74 s | 0.60 s | yes |
| Relationship model on the vector engine (`relproj`) | 69 model | trace 0.2–0.4 ms | 2.71 s | 0.91 s | equal to its own live form; 7e-15 from `ref.py` (different summation order by design) |

Checks on numbers:
- `np.exp` differs from the C library `exp` in 93,619 of 2,000,000 arguments (1 ulp). With
  AVX-512 switched off in NumPy (`NPY_DISABLE_CPU_FEATURES`) on the same machine the same
  93,619 results change. So NumPy results depend on the processor.
- Rust with the standard `exp`: a build against glibc and a build against musl differ in 5,118
  of 76,800 results (9e-16 relative). With `exp` from the pure-Rust `libm` crate (feature
  `det-math`) the two builds are equal bit for bit; cost 3 to 6 %.
- All native results are equal on 1 and 4 threads.

Explain on request from the Rust library: `bondproj2 2000 64 600 explain 0 7 12 12` prints the
11 named values behind one bond in one month in 0.6 ms; the fast path is unchanged (1.74 s
against 1.67 s without the observer calls).

## 2. Relationship models (`relproj/`)

`relproj.py` (213 lines) is a miniature model layer. A model is a set of Python functions, one
per variable, each stating one relationship in `t` and `t-1`. The same source runs:
- **live**: memoised recursion in Python with NumPy vectors over instruments (like modelx);
- **traced**: each function is called once with a symbolic `t`; the graph is checked, ordered
  and written as a plan; `engine/` (Rust, 377 lines) executes the plan over whole vectors of
  instruments, one scenario per task, on all cores. No compiler runs when a model changes.

Kernels (discount tables, bond price, par coupon) are direct code called once per month with
whole arrays.

Liability toy (`liab_model.py`, 19 variables, no kernels), 1,000 policies, 64 scenarios, 600
months = 730 million variable values:

| Form | 1 thread | 4 threads | ns per variable value | Ratio to sequential |
|---|---|---|---|---|
| Rust, one sequential loop per policy (`liab_direct seq`) | 0.233 s | 0.082 s | 0.32 | 1.0 |
| **Relationships, traced, on the vector engine** | 0.307 s | 0.108 s | 0.42 | 1.3 |
| Rust, every variable a memoised recursive cell with a dense cache (`liab_direct memo`) | 1.63 s | 0.56 s | 2.2 | 7.0 |
| Relationships lowered to Polars expressions (`polars_backend.py`) | 2.74 s | 2.74 s | 3.8 | 12 |
| Relationships live in Python (NumPy vectors, memoised) | 7.0 s (0.875 s for 8 scenarios) | — | 9.6 | 30 |

All forms except Polars are equal bit for bit (Polars: 1.4e-15 relative; its sums have no
defined order). For comparison, the project measured 5 ns per Cell evaluation for the compiled
modelx-cython liability model at its best (NATIVE-EXECUTION-ANALYSIS A2), a different model.

Bond toy as relationships (`bond_model.py`, 17 variables, three kernels): 2.71 s against
1.67 s for the sequential Rust loop (1.6 times); 0.91 s on 4 threads. Engine equal to the live
Python form bit for bit.

Mistakes made on purpose (`mistakes.py`): a circular definition inside a month, a Python `if`
on a model value, a lag outside the window, a misspelt variable, a missing opening value. All
five are reported when the model is traced (0.2 ms), before any number is produced.

Deployment (`use_engine.py`): the engine built as a wheel with maturin (13 s), installed in a
clean environment and called from Python: same bytes as the command line, 2.70 s and 0.91 s
(1 and 4 threads, interpreter lock released). One wheel serves CPython 3.11 and later; a second
build runs on free-threaded 3.14 with the lock off (2.60 s and 0.89 s). A price kernel written
in Python and compiled by Numba to a C function at run time, passed to the engine by address:
same bytes, 2.49 s and 0.86 s.

## 3. How to rerun

```
B=/root/alm_build/platform-study; E=devnotes/platform-study/experiments
python $E/toy/ref.py 200 2 600 $B/out/ref_small.bin
CARGO_TARGET_DIR=$B/rust-target cargo build --release --manifest-path $E/toy/rust/Cargo.toml
$B/rust-target/release/bondproj 2000 64 600 4 $B/out/rust_4.bin
g++ -O2 -std=c++17 -fopenmp -o $B/cpp/bondproj $E/toy/cpp/bondproj.cpp
python $E/toy/numba_impl.py 2000 64 600 4;  python $E/toy/jax_impl.py 2000 64 600 4
python $E/relproj/run_liab.py plan $B/out/liab_plan.txt
CARGO_TARGET_DIR=$B/relproj-target cargo build --release --manifest-path $E/relproj/engine/Cargo.toml
$B/relproj-target/release/relproj_engine $B/out/liab_plan.txt 1000 64 600 4 $B/out/liab_eng.bin
$B/relproj-target/release/liab_direct memo 1000 64 600 4 $B/out/liab_memo.bin
python $E/relproj/run_liab.py live 200 2 600 $B/out/liab_live_small.bin      # then cmp
python $E/relproj/mistakes.py
maturin build --release -m $E/relproj/engine/Cargo.toml -o $B/wheels   # then pip install, use_engine.py
```
