# Rust CPU cross-check

From verified/rust, after the main fast VA lag-2 case has produced a new schedule and a checked journal under build/RUN, run

```sh
bash setup.sh
python replay.py ../build/RUN/va/lag2
```

Setup takes the host commands from the original backend's setup.sh, including checksum verification of rustup 1.28.2, Rust 1.97.0 and Cargo.lock. Only setup requires network. All generated files, the backend copy and the local toolchain are under the ignored build directory. The working schedule directory contains only the newly derived lag-2 plan, with inputs.dir redirected to round2/va-inputs. The host runner is given links to those prepared data, bypassing its default data-prep phase. No historical schedule participates in code generation.

The CPU run uses the original Rust generator and release profile, native target, contraction off, no PGO. Results are compared after execution to the C++ result for the same edit, in shipped row order. Continuous output must be finite, have exactly 23 × 20 × 735 little-endian FP64 entries and pass the combined absolute and relative threshold (1e-6 and 1e-10) with exact structural zeros. All 23 × 22 × 735 little-endian int64 discrete values must match. These raw binaries rely on row order for policy identity. The backend's toolchain string includes its configured NVPTX nightly. No nightly, PTX generation or GPU execution is part of this test. Timings are diagnostic and include no process-pair uncertainty analysis.

During the original installation the checked rustup 1.28.2 bootstrap updated the manager to 1.29.3. The replay script disables automatic manager updates on fresh installs. The compiler stays pinned to rustc 1.97.0 (2d8144b78 2026-07-07) in both cases.
