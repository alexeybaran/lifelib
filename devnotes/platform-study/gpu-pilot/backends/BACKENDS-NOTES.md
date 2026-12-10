# Notes for the coordinator: what will be hard, per platform, and what is not finished

The schedule is small: 133 to 366 kB of JSON per model. VA is the heavy one throughout.

| | MYGA | ULSG | VA |
|---|---|---|---|
| per-policy constants | 47 | 41 | 54 |
| month cells | 79 | 95 | 175 |
| pure / keyed functions | 22 / 4 | 0 / 7 | 6 / 11 |
| history rings (slots per policy) | 12 (37) | 24 (92) | 57 (394) |
| deepest look-back | 13 | 23 | 12 |
| history reads with a computed month | 3 of 15 | 1 of 28 | 5 of 131 |
| delayed cells, longest delay | 0 | 0 | 30, 11 months |
| exact `round(x, n)` | – | 2 | – |
| float `pow` | 9 | 8 | 3 |

The references are the pilot's measurements:
- **ptxas, route a (CUDA C++), float64:** 168–220 registers, stack 0.75–3.6 kB.
- **ILGPU, float64:** 232–255 registers, stack up to 3.2 kB.
- **Compile time:** NVRTC takes seconds; ILGPU's PTX translation for VA took 8 s.

## Hard for every platform

1. **Size of the month body (VA).** 175 cells per month plus 11 keyed functions, inlined, produce about 6,000 lines
   of generated code.
   - CPU: JIT compilers may hit limits; .NET needed the month split into parts of at most 100 cells.
   - GPU: register pressure is at the 255 cap, and the rest spills to local memory.
   - Watch compile time and stack size.
2. **History rings with checked, partly computed look-backs.** Most reads are month − k, but 9 reads compute the
   month (for example from a policy constant) and must be bounds-checked at run time, as `hist`.
   - GPU: rings are thread-local arrays indexed dynamically, so they live in local memory, not registers.
   - JAX: `dynamic_slice` on a carried array per read.
3. **The retimed part (VA).** 30 cells run 10 or 11 months behind the month loop, with quantity delays. The loop
   runs L + 11 iterations, and each delayed cell has its own validity window. A back end that "simplifies" this
   breaks VA.
4. **`round(x, n)` (ULSG) and `pow`: native is allowed** (owner's rule; spec section 6a). Round-half-even of the
   scaled binary64 value and the platform's `pow` are enough. The interpreter switched to them changes no value on
   any book of the three models: 1,566 rounds and 99,072 pows, none differ. The exact versions are no longer
   needed; the reference GPU routes keep them behind `PILOT_EXACT_ROUND=1` for comparison with the earlier laptop
   run.
5. **FMA contraction:** the platform's default is allowed; it is stated in the report. Fast-math and compiler
   reordering of sums stay forbidden.
6. **Python integer and float semantics.**
   - `//` and `%` floor toward −∞, with the sign of the divisor. C, Rust, CUDA and Julia's `rem` truncate (Julia:
     use `fld`/`mod`).
   - i64 wraps (Rust panics in debug unless `wrapping_*`).
   - f64 → i64 truncates (Julia's `trunc(Int, x)` throws: use `unsafe_trunc`).
   - `min`/`max` are `b > a ? b : a`, not IEEE `fmin`/`fmax` (Rust's `f64::max`, Julia's `max` and CUDA's `fmax`
     treat NaN and −0.0 differently).
7. **Errors that do not stop the policy.** `raise` sets a flag and gives zero, and the policy goes on. Division by
   zero, bad indices and bad history reads likewise. No flag fires on the three books, so a wrong flag
   implementation would not show in the checks. The spec is the only guard.
8. **Laziness.** `select` evaluates one branch; `and`/`or` short-circuit; cached pure functions run at most once a
   month. With flags as the only side effect, evaluating both branches changes no result **only if** the untaken
   branch's flags are discarded. That matters for JAX and for any branch-free GPU code.
9. **The GPU reduction order** (block partials in float64, warp tree, then warps in order, blocks in order) is
   prescribed so that GPU totals are comparable across platforms. Only JAX cannot impose it.

10. **Mixed precision.** Each floating node carries its precision (`"p"`), so a back end only needs two float types,
    and conversions where they meet. ULSG's double set is one per-policy constant (`sg_rate_mth`), so mixed costs
    almost nothing over f32 there. In GPU kernels the cost of a `d` operation on a consumer GPU (FP64 at 1/64 rate on
    the RTX 3070) matters only if it sits in the month loop. In ULSG one multiply per month does.
11. **Nested levels (DV01, stage 2):** a second kernel per chunk, one thread per (item, policy) item-major, fed by the
    policy kernel's captured imports. The Market functions are evaluated per call, reading the ESG table in device
    memory (SPEC section 10). Single precision fails DV01's test badly (dv01 7.3e-2, cs01 3.1e-1 of the book total
    in the interpreter's f32), so its mixed build is where the double set matters most.

## Per platform

- **Julia.**
  - CUDA.jl kernels are the natural native route: CUDA artifacts, no Toolkit; libdevice `pow`; no contraction unless
    `@fastmath` or `muladd`.
  - Rings: `MVector`/`NTuple`, kept off the heap inside kernels.
  - Generating code by `eval` of expressions is easy. VA's size makes Julia's first compile (CPU and GPU) long:
    report it as `compile_s`.
  - `fld`/`mod`/`unsafe_trunc` as above.
- **Rust.**
  - The native GPU options are immature: Rust-CUDA/`cuda_std` (revived in 2025, nightly toolchain) or `rust-gpu`
    (SPIR-V; float64 support varies).
  - A hosted route (`cudarc` + NVRTC on generated CUDA C++) is the likely result: reported as `cuda-cpp-hosted`.
  - CPU: `wrapping_*`, explicit floor division, our own `min`/`max`. LLVM does not contract by default.
- **.NET.**
  - ILGPU 1.5.3 is proven here: it needs ILGPU.Algorithms for `pow`, and inline PTX for the exact round.
  - On the laptop, ILGPU float64 was slower than the CPU on MYGA and ULSG (`gpu/REPORT-WINDOWS.md`). The cause is
    found (`gpu/ILGPU-F64-INVESTIGATION.md`): ILGPU.Algorithms' software float64 `pow`/`exp`/`log`, about 90% of
    MYGA's kernel time. Linking ILGPU to libdevice from NVIDIA's `nvidia-nvvm` pip wheel (no CUDA Toolkit), plus
    hoisting pow, brings route b to route a's time: MYGA +3%, ULSG −19%, VA +18% (cause not found). Start from that.
  - The CPU loop exists; the agent must generate it from the JSON, not reuse `emit_cs.py`.
- **Codon.**
  - Python semantics for `//`, `%`, `round` and wrapping i64 help.
  - Its GPU support (`@par(gpu=True)` and its GPU module) is the least documented of the seven: fixed-size local
    arrays, float64 maths in kernels and shuffle intrinsics may be missing. A hosted CUDA C++ route is the likely
    fallback.
  - Linux only, so it runs only in WSL.
- **Mojo.**
  - Native GPU kernels exist, and `InlineArray` suits the rings. Ampere (sm_86) support and float64 `pow` on the
    GPU must be confirmed.
  - The language changes between releases: pin the version in `setup.sh`.
  - Linux only, so WSL.
- **Python/Cython.**
  - Loop form: generated Cython with typed memoryviews. Avoid Python objects in the month loop, and make
    `cdivision` explicit: Python semantics are needed, and Cython's default `cdivision=False` gives them.
  - GPU: Numba CUDA (`numba-cuda`) with `cuda.local.array` for rings. NVVM may contract to FMA unless told not to
    (check the option), so float64 bit-equality on the shipped book is the test.
  - The agent must not reuse the reference CuPy route as its own result.
- **JAX.**
  - `lax.scan` over T + DMAX months, `vmap` over policies; rings as carried arrays; per-policy horizon by masking.
  - Every `if`/`select` becomes `where`, with flags masked by the condition.
  - Expect long XLA compile times on VA, and a large graph from inlined keyed functions.
  - `jax_enable_x64` must be set before any array is created.
  - XLA may fuse a multiply and an add on CPU and GPU. Check the float64 bit-equal count, and look at the XLA flags
    for fast-math and contraction.
  - The reduction order is JAX's own.
  - CPU and GPU from one source is the point. Report the CPU-thread settings used for the loop-form timing.

## Not finished, or not verified

- **The C# and CUDA code were not regenerated from the JSON.** I relied on the alternative the task allowed:
  - the exporter walks the same in-memory structure (`emit_cs.Gen`) that produces the C#, CUDA and ILGPU code
    (BACKEND-SPEC section 9);
  - the plain-Python interpreter reproduces every shipped value and timing total bit for bit from the JSON alone
    (`results/backends/interp_check.txt`).

  A JSON-to-C# emitter would make the equivalence mechanical. It is about 200 lines and was not written.
- **`setup_wsl.sh` and `README-LAPTOP-WSL.md` are untested on WSL2.** Only the shell syntax and a dry run were
  checked. The pip pins are the ones that installed and ran in the cloud and in the laptop's Windows run.
- **The runner was tested end to end in the cloud** with the reference entry only:
  - C# loop, and route a on the CPU shim (no GPU), for MYGA and ULSG timing and shipped books;
  - the ILGPU reference entry on ILGPU's CPU accelerator, MYGA shipped.

  Its handling of a platform that fails or prints no JSON was exercised only for a missing `run.sh`.
- **The `--cpu-threads` option** for `gpu/run_gpu_pilot.py` was re-implemented from the laptop report's description
  (`1,4,8`, or `all`), because the laptop's local change was not committed. It may differ from that change in
  details.
- **The per-platform `setup.sh` files** are each agent's job; none exists yet.
- **The reference entries have no f32 or mixed loop form and no mixed GPU build**, and they do not write
  `discrete_shipped.bin`, so the precision test's (iv) shows them as missing. The reference interpreter covers all
  three variants and writes it.
- **DV01 (stage 2) is published** (`schedule/dv01.json`; spec section 10 as exported). It differs from the first
  description in two points:
  - Market became keyed functions with explicit as_of and shock arguments, so it is not tabulated per book;
  - item parameters and imports are input fields with roles `item_param` and `import`, read by the ordinary nodes,
    so there are no new node kinds.

  The month loop gained a `start` (rings and history checks relative to it). The reference entry runs DV01's C#
  loop form; it has no GPU form of DV01.
