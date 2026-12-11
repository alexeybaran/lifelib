# Follow-up item 2: Rust's single-precision GPU gap

**Outcome.** Item 2 stopped at a and b, as the spec asks when no cause is found within 45 minutes. Three of the
candidate causes are ruled out, and one difference remains that fits the pattern but is not proven: Rust's month loop
goes to memory more often than C++'s. One cheap change was tried, history scalars. It made the f32 kernel 19% slower
and is not kept. No main back end was changed.

## a. The comparison: MYGA kernels, rust main against cpp main

**Sources.**
- Registers, local bytes and shared bytes come from the driver's JIT of each back end's own PTX for this GPU (sm_86),
  read with `cuFuncGetAttribute` (`scripts/ptxinfo.py`). No CUDA toolkit is needed: only the driver.
- Load and store counts are static counts in the PTX of the main kernel, inside its loops, as an approximation of the
  month loop. They are not run-time counts: no profiler is available here, and Nsight would need a CUDA toolkit inside
  Linux, which is not allowed.
- No spill report is available, because the JIT's info log is empty under WSL even with the cache off. Each kernel's
  local bytes equal the local depot that its own PTX declares (968 B and 936 B), so the JIT added no spill space.

| kernel | registers / thread | local bytes / thread | shared bytes | JIT max threads / block | ld / st local (loops) | ld / st global (loops) | ld / st shared (loops) | f64 ops (loops) | cvt f32↔f64 (loops) | instructions (loops) |
|---|---|---|---|---|---|---|---|---|---|---|
| **rust f32** | 80 | 968 | 0 | 768 | **458 / 361** | **84** / 15 | 0 / 0 | 2 | 2 | 5,517 |
| **cpp f32** | 160 | 936 | 288 | 128 | **258 / 304** | **42** / 33 | 4 / 16 | 34 | 17 | 5,377 |
| rust f64 | 100 | 1,536 | 0 | 512 | 461 / 378 | 84 / 15 | 0 / 0 | 726 | 0 | 5,511 |
| cpp f64 | 228 | 1,440 | 544 | 128 | 258 / 351 | 42 / 33 | 4 / 16 | 1,422 | 0 | 6,754 |
| rust f32 + `.maxntid 128` | 72 | 968 | 0 | 128 | same as rust f32 | | | | | |
| rust f64 + `.maxntid 128` | 80 | 1,560 | 0 | 128 | same as rust f64 | | | | | |
| rust f32 + history scalars | 78 | 1,056 | 0 | 768 | 462 / 375 | 84 / 15 | 0 / 0 | 2 | 2 | 5,416 |

GPU runs: MYGA at 1,000,000 policies. The runs were interleaved over 3 rounds; the best kernel time is shown, with all
three in brackets (`json/gpu-runs-myga-1000000.json`). All runs had 0 error policies.

| run | kernel, best of 3 (s) | host to device (s) | device to host (s) | chunk | launches per pass | policies/s |
|---|---|---|---|---|---|---|
| rust f32 | 1.1178 (1.1178, 1.1488, 1.1237) | 0.084 | 0.0003 | 194,560 | 12 | 894,585 |
| cpp f32 | 0.6669 (0.6669, 0.6737, 0.6908) | 0.060 | 0.0003 | 262,144 | 8 | 1,499,473 |
| rust f64 | 2.5611 (2.5611, 2.6424, 2.7163) | 0.107 | 0.0003 | 67,840 | 30 | 390,464 |
| cpp f64 | 2.6681 (2.6681, 2.7113, 2.8007) | 0.076 | 0.0004 | 64,512 | 32 | 374,794 |
| rust f32, history scalars | 1.3305 (1.3305, 1.3601, 1.3516) | 0.070 | 0.0004 | 193,024 | 12 | 751,588 |

This reproduces the stated fact: Rust's f32 rate is 2.3× its f64 rate against C++'s 4.0×. Rust is 1.68× behind C++ in
f32 and level (4% ahead) in f64.

## b. What the comparison points to

1. **Not transfer, chunking or launches.** Transfer takes about 8% of the kernel time on both platforms. Rust's chunk
   comes out smaller (194,560 against 262,144, from the same "about 0.25 s per launch" calibration), so it launches 12
   times against 8. At about a millisecond per launch, that cannot explain 0.45 s.
2. **Not a wider type in the f32 kernel.** Rust's f32 month loop has 2 f64 operations and 2 conversions; C++'s has more
   (34 and 17, from its float64 block sum).
3. **Not the register limit.** Rust's PTX declares no thread bound, so the JIT allows for up to 768 threads per block.
   C++ declares `.maxntid 128`. Neither kernel spills. With Rust's PTX given the same bound, the JIT uses fewer
   registers (72 against 80), not more. Registers are not what limits Rust's kernel.
4. **The whole state in local memory: true, but of C++ too.** Both keep the per-policy State in about 950 B of local
   memory per thread in f32. What differs is how often the month loop touches it. Rust's loop has 458 local loads and
   361 stores against C++'s 258 and 304: 77% more loads.
5. **Warp sums through global memory: true.** Rust has no shared memory, so each month's warp sums and the block's
   horizons go through a global scratch area between barriers. C++ uses 288 B of shared memory instead. Rust's loop
   has twice C++'s global loads (84 against 42).

**Cause, as far as established.** Points 1 to 3 are ruled out. What remains is that Rust's month loop makes markedly
more memory accesses (local, and global for the warp sums) for the same arithmetic. That fits the pattern. In f32 the
arithmetic is cheap, so the extra memory work sets the pace. In f64, this GPU runs FP64 at 1/64 rate and the
arithmetic hides it, so Rust is level in f64. It is not proven. The counts are static, not run-time, and the split
between the local-memory part and the warp-sum part was not measured. Whether the same holds for ULSG and DV01 (Rust
1.5× to 2.5× behind in f32) was not checked; VA, where Rust is level in f32 too, was not examined.

## c. The change tried

Depth-1 and depth-2 histories as rotating scalars, in a copy `backends/rust-item2/` (not committed). The switch is
`RB_HIST_SCALARS=1`; the diff is in `rust-histscalars-gen.diff`. With the switch off, the copy's `model.rs` is
byte-identical to main's. With it on, 27 reads of MYGA's rings take the scalar.

It does not address the cause. Rust keeps the whole State in local memory, the new scalars included, so removing the
dynamic ring indexing frees nothing for registers. Local bytes rose to 1,056, local loads stayed at about 460, and the
kernel was **19% slower** (1.3305 s against 1.1178 s). It is not kept.

So, per the 45-minute rule:
- the other models' timings, the GPU calibrations and the checks of c and d were not run;
- the `.maxntid` variant was examined only through the JIT, not timed;
- the next candidates would be per-block shared memory for the warp sums, or keeping the State as separate locals.
  Neither is cheap in Rust on this target: there is no shared memory, and the generator passes one `&mut St`
  everywhere.

## Files

- `json/`: the JIT and PTX counts of the main, `.maxntid` and history-scalar kernels, and the GPU runs.
- `ptx-notes/table.md`: the counts table.
- `rust-histscalars-gen.diff`: the change tried.
- `scripts/`:
  - `ptxinfo.py`: JIT and PTX counts.
  - `i2d.sh`: the `.maxntid` test.
  - `rust_patch.py`, `i2setup.sh`, `i2build.sh`: the copy and the builds.
  - `i2gpu.py`: the GPU runs.
