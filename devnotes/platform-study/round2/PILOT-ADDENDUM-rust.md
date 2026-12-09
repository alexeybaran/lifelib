# Pilot addendum: Rust

Read with `PILOT-BRIEF.md`. Your platform name is `rust`: directory `pilot/rust/`, branch `pilot/rust`.

## Platform
Stable Rust for both styles: a statically typed model that the compiler checks. Relationships are
memoised functions (one per Cell) on item structs, written by hand, through a macro of your design, or
generated from `formulas.json` by a program you write; direct code is ordinary functions. An optional
Python binding (PyO3, built with maturin) is the route to dashboards and wheels.

## Installation (part of your budget; about 10 s for the download and install before the pilot)
1. Download `https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init` and check it
   against `rustup-init.sha256` in the same directory (`sha256sum`; the file names it `*./rustup-init`).
   `sh.rustup.rs` and GitHub release downloads are not reachable. Run
   `RUSTUP_HOME=<dir> CARGO_HOME=<dir> ./rustup-init -y --profile minimal --default-toolchain stable --no-modify-path`
   (rustup downloads the toolchain from `static.rust-lang.org` and checks its hashes itself).
   Record `rustc --version` and pin it in `rust-toolchain.toml`.
2. If `static.rust-lang.org` is refused: `apt-get install -y rustc-1.97 cargo-1.97` (Ubuntu 24.04
   `noble-updates`; older than stable but sufficient), and say so in `REPORT.md`.
3. Crates come from `crates.io` (`index.crates.io`, `static.crates.io`). Commonly used: `rayon` or `std::thread`,
   `serde_json`; (`f64::powf` and `f64::exp` already call the system C library, see below; the `libm`
   crate is a separate software port); for a Python binding `pyo3` and, from the Python
   package index, `maturin`. Commit `Cargo.lock`.
4. A C compiler and linker from the system (`cc`) are needed by `rustc`.

## Starting material
The rule of the brief (section 3) applies. For Rust the relevant published material is
`devnotes/platform-study/experiments/rust-engine/` and `experiments/relproj/` (the first study's Rust code
for toys: typed indices, an observer, a deterministic `exp`, a 19-variable liability toy as one loop and as
memoised cells, a PyO3 wheel) and `review-experiments/handwritten/liab_blocked.rs`. Nothing there handles
these models. `INPUTS/dv01/types.json` gives, for every Cell, the Python type it returned and the range of
its arguments: enough to declare return types and cache sizes.

## Things known about the platform (so that you do not lose time on them)
- Python semantics to reproduce: `/` on two ints gives a float, `//` and `%` floor, `**` on floats is the C
  library's `pow`, `max`/`min` return their first argument unless the second is strictly greater/smaller,
  and `bool` values are used as numbers in a few places.
- `f64::powf` calls the system C library's `pow`, as Python does (checked before the pilot: same bits on a
  sample); the `libm` crate's `pow` is a software one and may differ in the last place. Rust does not fuse
  `a*b + c` unless you call `mul_add`, also with `-C target-cpu=native`.
- Items that refer to other items (`Valuation` reads its `Actual` item and a `Market` item; a shocked
  `Market` reads the unshocked one) and memoised mutual recursion need an ownership decision early: for
  example indices into arenas, or `&mut` contexts passed down, instead of references stored in structs.
  Recursion depth follows the projection length (about 500 months times a few frames); raise the thread
  stack size if needed.
- Build time is measured: record a clean release build and a rebuild after touching one relationship.
  Debug builds may be used while developing; timings come from `--release`.
