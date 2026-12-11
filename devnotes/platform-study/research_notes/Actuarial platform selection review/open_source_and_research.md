# Open-source and published research evidence: high-performance actuarial projection, nested stochastic modelling and numerical precision (as of 11 December 2026)

Conventions used throughout:
- Number labels: **[measured]** = timed by the source on stated hardware; **[extrapolated]** = scaled by the source from a smaller measured run; **[estimated]** = the source's back-of-envelope figure with no run; **[vendor]** = manufacturer or provider claim (specification sheet or price list); **[derived]** = arithmetic done in these notes from cited figures.
- Verification labels: **(verified: primary)** = read in the original document, page, source code or log during this session; **(secondary)** = only seen through a search-engine summary, an abstract index or another author's citation; **(unverified)** = claim carried over from the handover that I could not locate.
- Access notes: `juliaactuary.org`, `www.milliman.com`, `lifelib.io`, `cashflower.acturtle.com` and `proteusllp-actuarial-library.readthedocs.io` failed DNS through WebFetch. I read them from their primary sources instead (the JuliaActuary site's GitHub source, Milliman regional mirrors and CDN PDFs, the GitHub repositories, and `modelx.io`). TechPowerUp returned HTTP 403, so GPU specifications come from NVIDIA pages, the CUDA Programming Guide and the Milliman table, which was compiled from TechPowerUp. The GitHub REST API was not available, so release dates come from PyPI, the Julia General registry and `git` metadata.

---

## 1. JuliaActuary "Nested Stochastic Projections: Python vs. Julia" and the SOA 2021 reference problem

### Takeaway
The post is real and dated 31 July 2026. It was written by AI (Anthropic's Claude) under the direction of Alec Loudenback and reviewed by him. Its one fully measured headline is the full-problem H100 run: 24.8 minutes in FP32 on a 190,000-policy book that is the 38,000-policy Gan–Valdez block tiled five times. The NumPy (~10 months), CuPy (~17 days) and laptop Julia (~3 days) figures are linear extrapolations, not runs. The "560-day" label the post and the handover attach to this configuration is wrong. The SOA's 560-day figure refers to a different, larger configuration (100K policies × 2K × 2K). For the 190K × 1,000 × 500 × 120 configuration, the SOA estimated about 72 years.

### Cited findings

**Identity, authorship and code (verified: primary).**
- Title "Nested Stochastic Projections: Python vs. Julia"; author line "Alec Loudenback"; date 2026-07-31; closing disclosure: "this post was written by AI (Anthropic's Claude) under the direction of and with review by Alec Loudenback." — [post source, index.qmd](https://github.com/JuliaActuary/JuliaActuary.org/blob/master/posts/nested-stochastic-va/index.qmd) (rendered at https://juliaactuary.org/posts/nested-stochastic-va/)
- Code: Julia cells execute at render time inside the post. Python reference scripts are in `pysrc/`, adapted from the BSD-3 reference repository. The GPU bundle in `gpu/` contains `model.jl`, `kernels.jl`, `validate.jl`, `bench.jl`, `bench_cupy.py`, `full_run.jl`, `prep_data.jl`, `setup.sh` and run logs in `gpu/results/`. — [gpu folder](https://github.com/JuliaActuary/JuliaActuary.org/tree/master/posts/nested-stochastic-va/gpu)
- Reference implementation reworked: [rranxxi/soa_nested_stochastic](https://github.com/rranxxi/soa_nested_stochastic) (cited by both the SOA report and the post).

**Workload actually run (verified: primary).**
- Model: variable annuities with GMWB, GMDB and GMMB riders. Each policy has 10 funds mapped from 5 indices. Steps are quarterly over 30 years, giving T = 121 points (t = 0..120). Every quarter s is a switch point at which N inner continuations start. The tracked output is R[s], the inner-average PV of guarantee payouts summed over policies, plus a scalar per outer scenario. The post calls these "benchmark metrics under reference semantics … rather than actuarially defensible reserves." — [post](https://github.com/JuliaActuary/JuliaActuary.org/blob/master/posts/nested-stochastic-va/index.qmd)
- Data: the original 190K Gan–Valdez inforce "is no longer readily downloadable". The post uses the 38,000-policy version (19 product types × 2,000) from the authors' `vamc20180422` bundle. — same
- The 190K book used for the GPU runs is "the 38K Gan-Valdez block tiled 5x" (comment in `full_run.jl`; `prep_data.jl` adds "same 19 product types, same maturity mix"). — [full_run.jl / prep_data.jl](https://github.com/JuliaActuary/JuliaActuary.org/tree/master/posts/nested-stochastic-va/gpu)
- Scenarios: a seeded lognormal generator calibrated to the bundle's 5-index statistics, not the Academy ESG. Outer scenarios use real-world drift, with 8 outer scenarios generated for the laptop work and 1,000 (`scenarios_rw1000.csv`) for the GPU full run. There are 500 inner scenarios at a flat 3% drift. The post says the inner set is "risk-free-drifted, not risk-neutral in the pricing-measure sense". — post; prep_data.jl
- Policies mature at different dates. The median runs 58 of 120 quarters and none runs all 120. Stepping each policy only to its own maturity does about 28% of the "full time rectangle" work. — post
- Reference-semantics quirks kept on purpose so cross-language checksums stay exact:
  - the inforce `withdrawal` field is used as the initial per-quarter withdrawal;
  - roll-up rates and rider fee fields are unused;
  - fund fees are applied at their stated rate every quarter (about 4× annual);
  - quarterly mortality is q/4;
  - deaths are weighted by post-decrement survivorship;
  - the GMMB is unfloored and can be negative;
  - discounting is effectively applied twice in the scalar.
  
  — post, footnotes "semantics" and "metric"

**Timings: what was measured and what was extrapolated.**

| Item | Value | Label | Basis |
|---|---|---|---|
| Python naive loops | 34,237 µs per policy·inner scenario | [measured] | 8 policies × 2 inner, one outer, all 120 switch points, Apple M4 Max |
| NumPy vectorised (completed RISP) | 353 µs (2,000 × 10); 285 µs (38,000 × 10) | [measured] | same laptop, NumPy 2.5 / Python 3.14 |
| Julia naive translation, Julia broadcast, Julia fused (1 core), Julia fused (10 threads) | measured live at render. The chart's hard-coded authoring values are 400, 110, 22 and 2.6 µs | [measured] | 38,000 policies × 10 inner, one outer |
| CuPy vectorised on H100, float64 | 29.6 s for 190K × 10 inner = 15.6 µs per policy·scenario; float32 25.4 s | [measured] | log `stage2.log` |
| KA fused kernel on H100, FP32 | 38K × 10: 0.01 s (73.85 Gsteps/s); 38K × 100: 0.05 s (141 Gsteps/s); 38K × 500: 0.33 s; 190K × 500 (one full outer scenario): 1.45 s, 131.4 Gsteps/s | [measured] | log `stage1.log` |
| Same-box CPU, 26 threads, **FP64** | 2.08–2.09 µs per policy·scenario; GPU speed-up 76.5–146.9× | [measured] | `stage1.log`. The GPU side is FP32, so this is not a like-for-like precision comparison |
| Full problem 190K × 1,000 outer × 500 inner × 120 switch points on H100 | "1000 outer scenarios in 0.41 h (this session)", reported as 24.8 minutes | [measured] | `results_full.log`. The first outer scenario took 13.0 s (includes JIT compilation); steady state about 1.4–1.5 s per outer. R values were checkpointed to CSV after every outer scenario |
| NumPy full problem "~10 months"; Julia broadcast "~4 mo"; Julia naive "~1.2 yr"; Python naive "~100 yr"; Julia fused 1 core "~24 d"; Julia fused 10 threads "~2.8 d" | | [extrapolated] | linear scaling of per-unit costs measured at 38K policies (× 190,000 × 500 × 1,000). The post assumes a similar maturity mix at 190K |
| CuPy on H100 full problem "~17 d proj." | | [extrapolated] | 15.6 µs × full units |
| "roughly a dollar of rented compute" | | [estimated] | no instance price is stated |

— Sources for the table: [post](https://github.com/JuliaActuary/JuliaActuary.org/blob/master/posts/nested-stochastic-va/index.qmd) and [gpu/results logs](https://github.com/JuliaActuary/JuliaActuary.org/tree/master/posts/nested-stochastic-va/gpu/results) (verified: primary)

- The README's own pre-run expectation was "single-digit hours on an A100/H100 if the kernel sustains ≥10 Gsteps/s (total work is 1.9e14 policy-quarter-steps)". The achieved rate was about 131 Gsteps/s. — [gpu/README.md](https://github.com/JuliaActuary/JuliaActuary.org/tree/master/posts/nested-stochastic-va/gpu) (verified: primary)
- Timing boundaries: `@elapsed` around `value_portfolio_ka`. This includes moving policies, snapshots and scenarios to the device, launching 120 kernels per outer scenario, the device-to-host copy of workgroup partials and the host-side Float64 sum. Data preparation (CSV generation) is excluded. The 24.8 min is wall time of the full-run session, including per-outer CSV appends and first-call compilation. — kernels.jl, full_run.jl (verified: primary; the boundary is my reading of the code)

**Hardware (verified: primary).**
- Laptop: Apple M4 Max with 10 performance cores. The Python reference numbers were also measured on it. — post colophon
- GPU: Lambda on-demand instance. `validate` log reports "NVIDIA H100 80GB HBM3 (sm_90, 79.176 GiB / 79.647 GiB available)", CUDA runtime 13.3.0, driver 580.105.8, Julia 1.12.6, KernelAbstractions 0.9.42, CUDACore 6.2.1. Same-box CPU used 26 threads. — `stage1.log`
- (Inference) "HBM3" with 80 GB indicates the SXM5 form factor, because the H100 PCIe uses HBM2e. The SKU is not stated.

**FP32 choice and FP64 validation metric (verified: primary).**
- "Everything is Float32 on device; the blog post measured Float32 vs Float64 agreement at ~8e-6 on this model." — gpu/README.md
- Precision path inside the kernel:
  - `Policy{Float32}` and `PathState{Float32}` state;
  - a per-thread accumulator `pv = 0.0f0`, so per-path PV sums are FP32;
  - a 256-thread workgroup tree reduction in `@localmem Float32`;
  - workgroup partials `Rpart[sp, group]` in Float32, copied to the host and summed in Float64.
  
  The `:atomic` variant adds FP32 partials with atomics. — kernels.jl
- Metric: `relerr(a, b) = maximum(abs.(a .- b) ./ max.(abs.(b), 1e-6))`. This is the maximum over the 120 switch points of the relative error of the block-aggregated R[s]. It is not a per-policy or per-path error. Validation used **one outer scenario and N = 3 inner scenarios**, on 500 policies and on the full 38K block. — validate.jl
- Results on the H100 (`stage1.log`):
  - 500 policies: KA blockreduce vs CPU FP32 2.57e-7; KA blockreduce vs CPU FP64 8.16e-6; CPU FP32 vs CPU FP64 8.16e-6; KA atomic vs CPU FP32 1.12e-6.
  - Full 38K block: KA blockreduce vs CPU FP64 **7.25e-7** (the "7.2e-7" quoted); CPU FP32 vs FP64 9.11e-7; KA blockreduce vs CPU FP32 1.00e-6; **KA atomic vs CPU FP32 1.51e-5**. The atomic kernel's order-dependent accumulation gives a larger discrepancy.
- Pass criterion in the validation script: "everything vs Float64 within Float32 accumulation tolerance (~1e-4)". — validate.jl
- In the post body, FP32 reproduces FP64 switch-point values "to ~1e-5" (500 policies, 3 inner scenarios). — post
- The full 1,000 × 500 run and its tail statistics were **not** re-run in FP64. The tail figures are computed from the FP32 run: year-5 5th–95th percentile \$6.7B–\$11.4B, CTE95 \$12.7B; year-10 CTE95 ≈ \$15.4B. — post; full_run.jl
- Cross-language agreement in FP64: naive Julia vs archived naive Python ~1e-11 path by path ("libm `exp` differing by an ulp"); vectorised pair ~1e-13; whole-block and edge cases ~1e-14. — post

**Kernel design (verified: primary).**
- *State fusion*: each live path carries a 15-number immutable `PathState` (10 fund values, AV, benefit base B, withdrawal W, GWB balance GB, withdrawal taken WAV). One `step(state, policy, returns, q_t, surv_t, at_maturity)` function returns `(state′, payout)` and is the whole model. — post; model.jl
- *Restart from outer state*: the outer backbone is walked once per policy with a snapshot at each quarter. On CPU this is a ~13 KB snapshot vector per policy, the RISP idea reduced to "save your state before trying alternatives". On GPU a separate `backbone!` kernel writes snapshots `121 × 190,000 PathState{Float32}` ≈ 1.4 GB, and each inner work-item starts from `snaps[sp, i]`. — post; README
- *Thread mapping*: one work-item per (policy, inner scenario), with inner scenarios varying fastest. A warp therefore holds one policy: snapshot loads broadcast, scenario loads coalesce (`scenario_matrix` is n-major), and the maturity bound `tp` is warp-uniform. — kernels.jl header
- *Grouping by maturity*: `order = sortperm(policies; by = p -> p.tp, rev = true)` "so workgroups stay coherent". — kernels.jl
- *GPU-side reduction*: there is one launch per switch point (120 per outer scenario), with all `@synchronize`s at kernel top level (a KernelAbstractions CPU-backend requirement). Only `T-1 × ngroups` partials are copied back. — README; kernels.jl
- *Portability*: the same KA kernel was validated on the laptop with the KernelAbstractions CPU backend "before the instance existed". — post
- *Same-GPU comparison*: CuPy issues about 1.45 million small kernel launches per valuation. It is launch-bound (FP32 barely helps), and the fused kernel does about 1,000× more work per second on the same GPU. — post ([measured] ratio from the logs above)
- *Where the CPU gain comes from*: on CPU the fused kernel's per-unit-of-work advantage over arrays is only about 1.3–3.6×. The rest comes from doing 72% less work (ragged maturities) and from threading (about 8.5×). — post

**Limitations stated by the post (verified: primary).**
- Simplified model: flat risk-free discounting, quarterly steps, fixed fees, no dynamic lapse or hedging, one fund mapping, synthetic scenarios. Outputs are "computational benchmarks, not priced reserves". The reference repo's own two implementations disagree (NaN on zero AV paths; GMMB floored in one, unfloored in the other), and its RISP file was unfinished (hard-coded 10 inner scenarios, `pdb.set_trace()` left in). The author completed and improved the NumPy rung before benchmarking. — post, "What porting found" and "Objections"
- Reproducibility note: "Per-task partial sums keep the reduction deterministic for a fixed task count; a production system wanting bitwise reproducibility across machines would pin the chunking too." — post
- Pathwise AD: the same kernel with dual numbers gives two partials for "roughly the cost of one extra valuation". A central finite difference agrees to about 2e-4. The post warns that at max/min kinks AD returns a one-sided derivative and that the derivative of a finite-sample estimator is not the derivative of the expectation. — post

**SOA 2021 report (verified: primary).**
- Exact title: "Discussion of Efficient Computational Structure of Nested Stochastic Modeling — With an Open-Sourced Python Code for VA Valuation". Victoria Zhang, FSA, FCIA; July 2021; sponsored by the SOA Actuarial Innovation and Technology Steering Committee. — [SOA PDF](https://www.soa.org/globalassets/assets/files/resources/research-report/2021/efficient-computation-nested-stochastic.pdf); [landing page](https://www.soa.org/resources/research-reports/2021/efficient-computation-nested-stochastic/)
- Reference problem: T = 120 quarterly points (30 years); I = 190,000 policies (the Gan–Valdez synthetic portfolio); F = 10 funds; M real-world outer scenarios, N risk-neutral inner scenarios; up to 120 switch points per (RW, RN) pair. — SOA §3.1.3
- Its "560 days" applies to a **different** configuration: "for a portfolio of 100K policies, with 2K real-world and 2K risk-neutral scenarios, a quarterly time-step projected over 30 years will require 100K*2K*2K*4*30 = 4.8*10^13 projections. Even with … 10^6 projections per second … 560 days" [estimated]. — SOA p. 9
- For 190,000 × 1,000 RW × 500 RN × 120 = 1.14 × 10^13 simulations: "Assuming a modern CPU could process 5,000 simulations per second, we are talking about 72 years" [estimated]. — SOA §3.2
- Naive code takes "about 0.2 seconds to process one single policy with one real-world and one risk-neutral scenario" on an Intel Core i7-8850H [measured]. — SOA §3.2
- Methods studied, all intended to be exact rather than approximate:
  1. NumPy vectorisation and broadcasting (about 50× in the case study);
  2. Reverse Inner Switch Points (RISP), which regroups paths by switch point so each cohort recomputes only one step, roughly halving runtime;
  3. CuPy GPU, about 9× at 200K and 18× at 400K policies, with "a runtime reduction of over 1000X with large-size portfolio".
  
  — SOA executive summary
- The report also reviews the approximation families (policy clustering, scenario reduction, proxy regression). It cites Gan (2013) clustering with 1% representative contracts, "about 14 to 66X faster", and the Cui, Feng & Li (2016) survey. — SOA §2
- Table 3 per-policy times at 200K inforce: 77.34 (loop), 1.48 (broadcast), 0.17 (CuPy), "Total Speedup 468.45"; at 400K: 0.08 CuPy, 986.56×. The report text calls these "seconds per policy", but its Appendix A notebook prints the same quantities as **microseconds** (77.70, 1.604, 0.2077 µs), so the units are inconsistent within the source. Appendix A sets the CuPy array to 190,000 rows but divides by 200,000. The GPU model is not stated; the text mentions an RTX 3060 Ti only as an example. — SOA §4.3.2 and Appendix A
- Code: "full script is uploaded at: https://github.com/rranxxi/soa_nested_stochastic". — SOA

### Inferences
- The handover's table mixes a measured run with extrapolations. Only the H100 fused-kernel row is a measured full-problem run. The "~560 days original SOA estimate" row should be relabelled: for this configuration the SOA estimated about 72 years at an assumed 5,000 simulations per second.
- The 7.2e-7 figure is an aggregate, block-level relative error over 120 switch-point totals on 3 inner scenarios and 1 outer scenario. It says nothing about per-policy, per-path or tail-quantile error, and it was not measured on the full run. Accumulation precision was mixed: FP32 per path and per workgroup, FP64 across workgroups on the host. Per-thread PV accumulation over up to 120 terms stayed FP32.
- The GPU-vs-CPU factors (77–147×) compare FP32 GPU with FP64 CPU, so part of the gap is precision and memory footprint rather than architecture. The ~1,000× fused-vs-CuPy factor is the cleanest structural evidence (same silicon, same model), but CuPy was run in FP64 for the headline 15.6 µs figure.
- The reusable design mechanisms are the ones the handover names: compact persistent state, restart from snapshots, maturity sorting, warp-uniform loop bounds and on-device reduction. The kernel was hand-written, not generated from a formula framework.

### Gaps
- No FP64 run of the full 1,000 × 500 problem, so the cost of FP64 on the H100 for this kernel is unmeasured. H100 FP64 vector throughput is half of FP32 [vendor], but the kernel may be memory or latency bound.
- No independent reproduction of the post was found. The original 190K Gan–Valdez inforce was not used.
- The H100 instance price at run time is not stated.

---

## 2. Milliman papers: workloads, languages, numbers and caveats

### Takeaway
Milliman's 2023–2026 papers consistently show that compiled Python (Numba), Julia and Mojo reach similar single-node CPU speeds, and that GPUs give one to two orders of magnitude on suitable, mostly embarrassingly parallel workloads. The baselines, precision and timing boundaries differ from paper to paper, and the Mojo, Julia and Numba GPU comparison on an RTX 5090 does not state its precision or implementation details. The Numba 2025 paper is about Numba OOP extensions, not a cross-language benchmark.

### Cited findings

**"An actuary's guide to Julia: Use cases and performance benchmarking in insurance" (29 January 2024), by Yun-Tien Lee, Victor Morales, Jim Brackett, Joe Long and Thomas Peplow (verified: primary).** — [PDF via Milliman mirror](https://ae.milliman.com/-/media/milliman/pdfs/2024-articles/1-29-24_an-actuarys-guide-to-julia.ashx); [landing page](https://www.milliman.com/en/insight/an-actuary-guide-to-julia-use-cases-performance-benchmarking-insurance)
- Languages: Julia, Python (plus Cython), Rust, C# (.NET) and C++ ("C++ with Boost only"); Mojo was attempted for two use cases.
- Use cases: (1) similarity calculation on bit arrays; (2) parameter estimation via sparse matrix decomposition with factorisation machines; (3) simulation, "reserves in terms of maximum deficiency of a certain variable annuity contract", with 10,000 policies and 1,000 scenarios.
- Main VM: Windows 11, Intel Core i7-1270P (12 physical / 16 logical cores), 32 GB. The appendix adds a Windows 10 VM with i9-12900 (16P/24 logical, 64 GB), an Ubuntu VM with 1 core of a Xeon Platinum 8168, and GitHub Actions runners. Results are min/mean/max over 20 runs.
- Simulation use case [measured]:
  - Julia about 1.5× faster than Python on the main VM. Julia was then parallelised over 16 workers. Mojo (parallel scenarios plus vectorised policies) took about 4.3 s against about 39.7 s for plain Python.
  - Appendix means: Linux 1-core VM: C# 33,888, C++ 14,234, Julia 26,431, Python 78,274, Rust 83,100. Windows i9: C# 4,491, C++ 1,775, Julia 1,910, Python 45,637, Rust 14,301. GitHub: C++ 19,300, Cython 71,760, Julia 18,860, Python 73,660. **Units are not legible in the extracted text** (probably ms).
- Caveats stated by the authors: "competent developers spend similar time coding each example". The C++ code "do[es] not excel". "It's likely that the best developer in the world could spend enough time to make C++ … run the fastest." A ChatGPT-converted C++ version did not outperform the hand-written one. GitHub runners are not guaranteed the same hardware.

**"Building a high-performance in-house life projection and ALM model: Architecture and implementation considerations in Python" (13–14 March 2023), by Karol Maciejewski, Mehdi Echchelh and Dominik Sznajder (verified: primary).** — [PDF](https://edge.sitecorecloud.io/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2023-Articles/3-13-23_Building-In-House-Projection.pdf); [landing page](https://www.milliman.com/en/insight/building-in-house-projection-alm-model-python)
- Workload: a simplified European savings-with-guarantee liability model. It projects monthly mathematical reserves, premiums, death, lapse, partial lapse and maturity outgoes, investment income and gross profit. Expenses and commissions are zero. It is "equivalent to the liability component for a flexing ALM model". The projection horizon is not stated for the benchmark (the paper's general text says 30–100 years monthly).
- Hardware: Intel Core i7-12700K (16 cores), 32 GB RAM, NVIDIA RTX A4000 (6,144 CUDA cores, 16 GB).
- Timing boundary: "pure calculation run time—excluding … reading in data, compilation of the code, allocation of memory … or writing out results".
- Implementations: Pandas, Dask, CuDF (data-frame family, time not a dimension); NumPy and CuPy (arrays, time loop in Python, "99% of the code base remained unchanged" for CuPy); Numba JiT, Numba JiT parallel and Numba CUDA JiT ("not done any optimisations"). The dictionary-based index mapping in Numba had to be replaced with raw indices, which gave about 10× but hurt readability.
- Figure 16 [measured], seconds:

  | Implementation | 10K | 100K | 500K |
  |---|---:|---:|---:|
  | Third-party benchmark | – | 120 | – |
  | Pandas | 31 | 430 | 2,105 |
  | CuDF | 20 | 27 | 54 |
  | Numba JiT | 1.2 | 12 | 60 |
  | NumPy | 0.87 | 8.26 | 45.8 |
  | CuPy | 1.18 | 1.22 | 2.82 |
  | Numba CUDA | 0.08 | 0.55 | 2.93 |
  | Numba parallel (16 cores) | 0.12 | 1.13 | 7.68 |

  Speed factor at 100K vs the third-party benchmark: Numba CUDA 218×, Numba parallel 106×, CuPy 98×, NumPy 14.5×.
- Precision is not stated in the paper.
- (Derived) The "20-fold increase … after translating the model into GPU-enabled code (for a sample size of 0.5 million policies)" quoted in the 2026 GPU paper equals Numba JiT single-core 60 s / Numba CUDA 2.93 s. Against the 16-core Numba parallel run (7.68 s) the GPU gain at 500K is only about 2.6×.

**"Python and Numba: Techniques for maximizing acceleration" (15 April 2025), by Jim Brackett, Chad Schuster, Donal McGinley, Corey Grigg and Kshitij Srivastava (verified: primary).** — [PDF](https://edge.sitecorecloud.io/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2025-Articles/4-15-25_Python-and-Numba.pdf); [landing page](https://www.milliman.com/en/insight/python-and-numba-techniques-maximizing-acceleration)
- Topics: Numba compilation pipeline; debugging and typing/lowering errors; extension APIs (intrinsics); OOP via jitclasses ("experimental"; "not yet supported when compiling for GPU"), structrefs and a proprietary "MPOC" approach.
- Reference model: Solvency II BEL for a unit-linked contract, 100,000 contracts, monthly time step for 50 years, multiple market scenarios. Numba versions "significantly outperform" interpreted Python. Jitclass compile time is 1.6–1.7× that of structref and MPOC. Excluding compile time, jitclass beats structref by about 1.5×, and MPOC beats both by more than 2×. At 10× fewer model points, structref's lower compile time makes it faster overall. The exact numbers are only in a chart (Figure 7) and could not be extracted. The paper asserts Numba is "one to two orders of magnitude faster than its interpreted counterpart" and that GPU kernels gain "one or two orders of magnitude". There is no cross-language comparison and no precision discussion.

**"GPU: Exploring use cases in actuarial modeling" (February 2026; the in-hand text), by K. Maciejewski, C. Schuster, J. Brackett and C. Grigg (verified: primary, local file).**
- FIA GLWB toy model (Python/Numba): 50 years monthly, 1,000 real-world scenarios. Hardware: Azure HB176rs_v4 (176 cores, "\$7.20/h") vs NC80adis_H100_v5 (2×H100, "\$13.96/h"), with only one GPU used. **FP64**. I/O and compile time are excluded; GPU time includes host↔device transfers.
- Figure 9 CPU (172 cores) vs GPU, seconds [measured]: 32 policies 0.05/0.01 (3.98×); 1,280: 1.03/0.12 (8.52×); 20,480: 15.91/2.67 (5.95×); 81,920: 63.82/10.24 (6×).
- Bond valuation (Python/Numba, **FP32**, Fortran order; random discount factors; annual valuation; average term 20 years). Hardware: EPYC 7402P with 4×P100 16 GB, plus a RunPod H100 80 GB. Total vs compute-only, against 16 CPU cores [measured]: about 40× (P100) and 50× (H100) total; about 65× (P100) and about 240× (H100) compute-only. The 10-billion-cell column was partly proxied: "calculated as a proxy using actual memory transfer times and calculation time, and an average overhead from 1 billion sample runs" [extrapolated, partial].
- Cost: Azure GPU-vs-CPU cost-adjusted benefit about one order of magnitude. RunPod H100 PCIe at "\$1.99 per hour" (accessed 12 December 2025) vs the Azure 176-core VM.
- The checkpoint and ALM results are in Section 7 of these notes.

**"Actuarial use cases, model development, and governance in Julia" (March 2026; the in-hand text), by Y.-T. Lee, P. Rupireddy, M. Echchelh, V. Morales and P. Miehe (verified: primary, local file).**
- Compared: Julia, Python (plain and Numba), Mojo (GPU only) and Milliman Mind (an Excel-converted model).
- Use case 1: asset allocation via HiGHS MIP; all languages call the same solver, so timings are close (Julia 6.448 s mean vs Python 7.624 s). SciPy bundles an older HiGHS, which gave a slightly different objective.
- Use case 2 is the reserve and profit model, run on an 8-core i9-9900 with 128 GB under Windows 11 [measured, 30 runs]:
  - Seriatim 1M: Julia 76.8 s, Python Numba 77.4 s, plain Python 10,393 s.
  - Parallel 1M: Julia 11.7 s, Numba 11.9 s. 10M parallel: Julia 117.7 s, Numba 119.1 s.
- **Figure 4, GPU, RunPod RTX 5090 32 GB with 16 vCPU EPYC 9354**, seconds [measured]:

  | Language | 100K | 250K | 1M |
  |---|---:|---:|---:|
  | Julia | 0.429 | 2.074 | 4.127 |
  | Numba CUDA | 0.783 | 3.915 | 7.825 |
  | Mojo | 0.221 | 1.103 | 2.207 |

  - Julia and Python were "converted in a straightforward and direct manner"; Mojo "required a more complex approach due to its more involved and evolving syntax". The paper says this "highlights potential opportunities for further enhancements in GPU codebase".
  - Precision, timing boundaries (transfers, compile, aggregation) and kernel design are **not stated**.
  - (Derived) Time per policy is not linear. From 250K to 1M, time roughly doubles for 4× the policies in all three languages, while from 100K to 250K it rises about 5×. Mojo/Julia and Mojo/Numba ratios are constant (about 1.9× and 3.5×) at every size, which suggests systematic implementation differences rather than scaling effects.
- Use case 3 is the ALM exercise: one representative aggregate policy with dynamic lapse, several asset classes and rebalancing, run over 1M interest-rate scenarios [measured]:
  - Seriatim: Julia 7.72 s, Numba 10.43 s, plain Python 667 s.
  - Parallel: Julia 2.37 s, Numba 6.50 s.
  - Numba needed asset arrays converted to pure float64, whereas Julia passed vectors of structs and used multiple dispatch.
- The paper refers to a "reference implementation of Use Case 2 … in the accompanying GitHub repository" but gives no URL. Code is otherwise "on request".

### Inferences
- Across these papers, the CPU language choice (Julia vs Numba) matters little for simple loops once compiled (within about 1–3× on use cases 2 and 3). Larger differences come from parallel structure, data layout and work avoided.
- None of the Milliman GPU numbers is a like-for-like precision comparison. FIA was FP64 and the bond engine FP32; the RTX 5090 runs did not state precision. An RTX 5090 has 1/64-rate FP64 (see section 6), so if use case 2 ran in FP64 on it, the absolute times would understate what a data-centre GPU could do. That is inference only, because the precision is unknown.

### Gaps
- The RTX 5090 Figure 4 implementation code, precision and timing boundaries are not published. The GitHub repository mentioned is not linked.
- The numeric values in the Numba 2025 paper's Figure 7 were not extractable from the PDF text.

---

## 3. Open-source frameworks: evaluation models, maturity, licence, GPU support, last release

### Takeaway
The open-source Python ecosystem offers three evaluation styles:
- demand-driven memoised recursion: modelx/lifelib and heavylight;
- dependency-graph scheduled time loops: Cashflower;
- array or tensor vectorisation over model points: lifelib's `_M`/`_ME` models, ULP Model Torch, fastcashflow and Proteus.

GPU support is limited. Proteus offers optional CuPy, fastcashflow has a `backend="gpu"` (work in progress), and ULP Model Torch runs on PyTorch CUDA. lifelib's GPU experiments date from 2022 and use CuPy. JuliaActuary is a library ecosystem, not a model engine.

### Cited findings

| Framework | Evaluation model | Latest release / activity (checked 11 Dec 2026) | Licence | GPU | Evidence |
|---|---|---|---|---|---|
| **modelx** | Formulas in Cells/Spaces; demand-driven recursive evaluation with caching and dependency tracking; models can be exported to self-contained pure Python | PyPI 0.33.0, uploaded 2026-09-05; last commit 2026-12-06 | LGPLv3 | none native | [PyPI](https://pypi.org/project/modelx/); git (verified: primary) |
| **modelx-cython** | Cythonises a *exported* modelx model (`mx2cy`), using a sample run (MonkeyType) for types plus a spec file; "highly experimental"; v0.1.0 supports `locked_spaces` exports for free-threaded Python 3.13t/3.14t | PyPI 0.1.0, 2026-09-05; last commit 2026-10-18 | LGPLv3 | no | [README](https://github.com/fumitoh/modelx-cython) (verified: primary) |
| **lifelib** | Library of modelx models. Seriatim (`_S`) and vectorised (`_M`, `_ME`) variants operate on NumPy/pandas over all model points | PyPI 0.17.6, 2026-12-05; last commit 2026-12-06 | MIT | 2022 CuPy experiments only | [PyPI](https://pypi.org/project/lifelib/) (verified: primary) |
| **Cashflower** | Builds a directed graph of variable calls; variables with no predecessors are ordered first; **cyclic groups get the same order index and are computed together**, period by period; non-cyclic variables are computed whole-vector in a direction (0 normal, +1 forward, −1 backward). Model points run one at a time (`calculate_model_point(row)`); `MULTIPROCESSING` splits model points across cores; `@variable(array=True)` gives NumPy whole-vector variables (cannot be in a cycle); stochastic variables take `(t, stoch)`; values are float64 | PyPI 0.10.9, 2026-10-12; last commit 2026-10-12 | MIT (licence file; PyPI field empty) | none | [docs/algorithm.rst, array_variables.rst, settings.rst, core.py](https://github.com/acturtle/cashflower) (verified: primary) |
| **heavylight** | Subclass `heavylight.Model` with methods `f(t)`; memoised recursion; "calculates t=0, 1... in order"; README warns forward references (NPV) can hit the Python stack limit | PyPI 1.0.11, 2026-03-01 | MIT | none | [README](https://github.com/lewisfogden/heavylight) (verified: primary) |
| **heavymodel** | — | not on PyPI (404) | — | — | (unverified) |
| **fastcashflow** | IFRS 17 GMM/PAA/VFA engine; monthly projection; NumPy/Numba (parallel kernel in `measure(full=False)` carries in-force as a scalar); polars I/O; `measure_stream` for larger-than-RAM books; "GPU backend (`backend="gpu"`)"; README: "Work in progress … not yet on PyPI" | last commit 2026-07-02; no tags | MPL-2.0 | claimed | [README](https://github.com/seokhoonj/fastcashflow) (verified: primary) |
| **Proteus Actuarial Library (PAL)** | Stochastic capital and P&C-style modelling (distributions, frequency-severity, reinsurance, copulas, RQMC) as vectorised NumPy/SciPy over simulations, with "optional CuPy GPU acceleration"; status "beta" | PyPI 0.4.5, 2026-12-02; first release 2025-05-31; last commit 2026-12-05 | MIT | optional CuPy | [README](https://github.com/ProteusLLP/proteusllp-actuarial-library); [PyPI](https://pypi.org/project/proteus-actuarial-library/) (verified: primary) |
| **ULP Model Torch** | Universal life projection as PyTorch tensors `[batch, T]` stepped monthly; Part 3 has two backward passes; rolling buffers in summary mode; `float_precision` float64 (default, recommended) or float32; stochastic mode "Not yet implemented"; personal project with fabricated inputs | tag v3.0.0; last commit 2026-05-18 | MIT | PyTorch CUDA | [README](https://github.com/doandanhtu/ulp-model-torch) (verified: primary) |
| **pyliferisk** | Life contingency functions library | PyPI 1.13.0, 2026-11-11 | GPL-3.0-or-later | no | [PyPI](https://pypi.org/project/pyliferisk/) (verified: primary) |
| **actuarialmath** | Textbook life-contingency solver | PyPI 1.1.0, 2026-04-22 | not stated | no | [PyPI](https://pypi.org/project/actuarialmath/) |
| **chainladder** (P&C reserving, for reference) | Triangle methods | PyPI 0.10.1, 2026-09-15 | MPL-2.0 | — | [PyPI](https://pypi.org/project/chainladder/) |
| **JuliaActuary** (LifeContingencies, FinanceModels, EconomicScenarioGenerators, MortalityTables, ActuaryUtilities) | Typed composable functions (multiple dispatch); not a model engine | Registry latest: LifeContingencies 3.0.0, FinanceModels 7.6.0, EconomicScenarioGenerators 0.7.0, MortalityTables 3.0.0, ActuaryUtilities 6.1.0. Last commits: FinanceModels 2026-12-08, LifeContingencies 2026-10-29, ESG 2026-10-25 | not checked this session (unverified) | via generic Julia GPU stack | [Julia General registry](https://github.com/JuliaRegistries/General) (verified: primary for versions) |
| KernelAbstractions.jl / CUDA.jl | GPU kernel layer used by the nested VA post | registry latest KA 0.10.9; CUDA.jl 6.6.0 (the post used KA 0.9.42, CUDACore 6.2.1) | — | — | registry (verified: primary) |

**lifelib and modelx's own performance evidence (verified: primary, modelx.io blog).**
- Export (modelx 0.23.0, lifelib 0.9.2, Python 3.11.4, i7-12700KF) for BasicTerm_S [measured]:
  - 1,000 model points (implied): run time 25.42 s → 1.87 s (13.6×); memory 2,800.6 MB → 179.4 MB (15.6×).
  - 10,000 model points: 291.67 s → 18.44 s (15.8×).
  
  The post also notes vectorised `BasicTerm_M` finished in seconds while `BasicTerm_S` took minutes for a 10,000-scenario test, and that "many actuarial projection models are too intricate for the vectorized approach". — [Enhanced Speed for Exported lifelib Models, 19 Aug 2023](https://modelx.io/blog/2023/08/19/enhanced-speed-for-exported-lifelib-models/)
- modelx-cython on the exported BasicTerm_S [measured]: pure Python 17.7 s (Windows) / 14.1 s (Linux/WSL) vs Cythonised 7.8 s / 6.4 s, i.e. 2.3× / 2.2×. Model-point count not captured. — [Introducing modelx-cython, 21 Oct 2023](https://modelx.io/blog/2023/10/21/introducing-modelx-cython/)
- Vectorised models, 10K model points, i7-12700KF [measured]: BasicTerm_ME 1.50 s (Py 3.9.7) → 0.88 s (Py 3.10.2); CashValue_ME 13.61 s → 9.85 s. — [How fast are lifelib models now?, 26 Feb 2022](https://modelx.io/blog/2022/02/26/how-fast-are-lifelib-models-now/)
- GPU (CuPy) lifelib test [measured]:
  - Local GeForce GTX 1650, 50,000 model points, about 6 s after removing a slow `max` over a CuPy array (10 s → 6 s).
  - GCP Tesla V100 16 GB: 250,000 model points in about 12 s; 300,000 failed (GPU memory exhausted); only about 2.5× faster than the local GPU; GPU quota hard to obtain in Jan 2022.
  
  — [Testing GPU model on Cloud, 20 Feb 2022](https://modelx.io/blog/2022/02/20/testing-gpu-model-on-cloud/)

**Third-party claims inside READMEs (author-measured, not independently verified).**
- fastcashflow: `measure(full=False)` takes 0.07 s for 1,000,000 and 0.41 s for 5,000,000 model points on a Ryzen 7 3700X (8 cores), 120-month single-coverage term life; a 10M-row parquet read, measure and write takes about 2.5 s [measured by author]. — [README](https://github.com/seokhoonj/fastcashflow)
- ULP Model Torch, "all figures … measured runtimes":
  - 0.5M model points: Excel orchestration 20,617 s; Prophet 2,128 s ("without MPF batching"); PyTorch CPU (i7-14700) 244 s; GTX 1060 120 s; T4 47 s; A100 40GB 17 s; A100 80GB 11 s; RTX Pro 6000 Blackwell Server 96GB 8.5 s.
  - 10M model points: T4 834 s, A100 80GB 151 s, RTX Pro 6000 119 s.
  - The precision used in the benchmark is not stated (the default is float64). GPUs were tested via Google Colab Pro.
  
  — [README](https://github.com/doandanhtu/ulp-model-torch)

### Inferences
- Cashflower's scheduler (topological order plus whole-vector per variable, with cycles computed jointly over t) is an explicit "compile the schedule once, run each model point through it" design. modelx is demand-driven with caching. These are the two non-array baselines the platform study can compare. Neither targets GPUs.
- The modelx export plus modelx-cython path gives about 14–16× (export) and a further about 2.2× (Cython) on a seriatim model. That is far from the fused native-kernel factors in section 1, but it preserves the formula-level model definition.
- Several GPU projects (ULP Model Torch, fastcashflow, Proteus) are single-maintainer or beta and should not be treated as enterprise-equivalent. Their performance tables are self-reported.

### Gaps
- No R package was found with GPU or nested-stochastic engine features. The CRAN `lifecontingencies` package was not checked this session.
- The "Actuarial Open Source" community listing was not examined.
- JuliaActuary package licences, and whether lifelib publishes its own benchmark page beyond the modelx blog, were not checked (lifelib.io was unreachable through WebFetch).
- fastcashflow's GPU backend and the docs site `docs.fastcashflow.org` were not opened.

---

## 4. Academic and conference literature: GPU and many-core actuarial computing, nested stochastic valuation and how to avoid it

### Takeaway
Published actuarial GPU work is sparse and mostly old (2013–2018) or practitioner-grade. Actulus/Alea (Tesla K40, FP64, 30–65× against single-threaded CPU) is the best-documented academic case. The nested-simulation literature offers two strategies: allocate the inner/outer budget well (Gordy & Juneja; Broadie et al.), or replace the inner loop with proxies (LSMC, kriging and metamodels, clustering). The SOA 2021 and JuliaActuary 2026 work argue for exact brute force with better computational structure instead.

### Cited findings

**Actulus (Edlund A/S, University of Copenhagen, IT University of Copenhagen).** — [NVIDIA blog, Peter Sestoft, 15 Mar 2016](https://developer.nvidia.com/blog/gpus-dsls-life-insurance-modeling/) (verified: primary)
- Products are declared in the Actulus Modeling Language (continuous-time Markov states, transition intensities, payment intensities). Reserves come from Thiele's differential equations solved backwards with fixed-step RK4 in **double precision**. Kernels were written in, or automatically generated from, F# and compiled with QuantAlea's Alea GPU.
- Hardware: NVIDIA Tesla K40. Production CPU code "running on a single core at 3.4 GHz, can process between 0.75 and 1.03 collective spouse annuity insurance products per second"; the GPU processes 30–50 per second, "a speed-up factor in the range of 30 to 65" [measured, against a single-threaded baseline]. The product is a seven-state Markov model.
- The project was funded by the Danish Advanced Technology Foundation (contract 017-2010-3).
- The Harrington, Dahl, Sestoft & Christiansen (2013) "Actuarial Calculation Processor" paper URL returned 404/503 (unverified).

**Tucker & Bull (Edinburgh Parallel Computing Centre), "An efficient algorithm for the calculation of reserves for non-unit linked life policies", arXiv:1401.1757 v2 (27 Jun 2014).** — [arXiv](https://arxiv.org/abs/1401.1757) (verified: primary)
- Vector recurrence relations make reserve cost linear in time steps, about two orders of magnitude better than summation for monthly 25–50-year projections.
- Prior work (Tucker & Bull 2012): 3.9 × 10^5 single-life annuity policies per second on a 48-core SMP vs "1 per second" for a commercial package [measured in the cited earlier work]. The authors attribute about two orders of magnitude to hardware and OpenMP, two to the recurrence, and one to manual optimisation.
- Brute-force solvency estimate with 1,000 scenarios at every future month for a 500,000-annuity book: about 550 hours on a dual-core laptop [extrapolated]. "GPUs can process data roughly 50 to 60 times more quickly than CPUs … a single GPU might … [take] roughly 10 hours" [estimated, no GPU run].

**GPU ALM.**
- Fernández, Ferreiro, García-Rodríguez and Vázquez, "GPU parallel implementation for asset-liability management in insurance companies", *Journal of Computational Science* 24 (2018). Bonds, equities and cash, with monthly rebalancing to target proportions; the stated aim is "just to illustrate the advantages of GPU computations … of the simple model". — [DOI 10.1016/j.jocs.2017.05.010](https://doi.org/10.1016/j.jocs.2017.05.010) (secondary; the full text returned 403)
- Milliman's London 2023 talk (K. Maciejewski): a flexing ALM PoC with three liability products, a "complete asset model and asset-liability strategy" and "typical EoY data sizes … (stochastic ALM)", gives "10-15x performance improvements to 8 core, 80-120x to single core" [measured by source, no detail]. — [slides](https://insurancedatascience.gitlab.io/downloads/London2023/Karol_Maciejewski.pdf) (verified: primary)

**Nested simulation theory.**
- Gordy & Juneja, "Nested Simulation in Portfolio Risk Measurement", *Management Science* 56(10):1833–1848 (2010); Federal Reserve FEDS 2008-21. A small number of inner trials can give accurate VaR/ES estimates. The paper derives the MSE-optimal inner/outer allocation for a fixed budget and adds a jackknife bias correction. — [IDEAS/RePEc](https://ideas.repec.org/a/inm/ormnsc/v56y2010i10p1833-1848.html); [FEDS](https://www.federalreserve.gov/pubs/feds/2008/200821/index.html) (secondary)
- Broadie, Du & Moallemi's efficient risk estimation via nested sequential simulation appeared in search results ([Columbia PDF](https://business.columbia.edu/sites/default/files-efs/pubfiles/4700/efficient%20risk.pdf)) but was not opened (unverified content).
- Cui, Feng & Li, "Nested Stochastic Modeling for Insurance Companies" (SOA, 2016), a two-report project (industry survey plus acceleration techniques). — [SOA](https://www.soa.org/resources/research-reports/2016/nested-stochastic-modeling/) (secondary; cited by both the SOA 2021 report and the JuliaActuary post)

**Proxy and LSMC approaches.**
- Bauer, Reuss & Singer, "On the Calculation of the Solvency Capital Requirement based on Nested Simulations", *ASTIN Bulletin* (2012). Regression on Monte Carlo output in the style of Longstaff–Schwartz LSMC; earlier Ulm preprint 2009-05. — [Cambridge](https://www.cambridge.org/core/journals/astin-bulletin-journal-of-the-iaa/article/on-the-calculation-of-the-solvency-capital-requirement-based-on-nested-simulations/12D5BBA4DEBEC58B0AD9AEFEA880404E); [Ulm preprint](https://www.uni-ulm.de/fileadmin/website_uni_ulm/mawi2/dokumente/preprint-server/2009/0905_200905_solvency_preprint-server.pdf) (secondary)
- Milliman practitioner papers describe LSMC as using only a small number of inner scenarios (for example about 10) instead of thousands. — [Milliman, "Solvency II proxy modelling via LSMC"](https://us.milliman.com/en/insight/solvency-ii-proxy-modelling-via-least-squares-monte-carlo) (secondary)
- Krah, Nikolić & Korn, an LSMC proxy framework for life insurers, *Risks* 6(2):62 (2018). — [DOI 10.3390/risks6020062](https://doi.org/10.3390/RISKS6020062) (secondary)
- Machine-learning LSMC proxy work in *Risks* (2020, 2023). — [MDPI](https://mdpi.com/2227-9091/8/1/21) (secondary)

**VA metamodelling (Gan, Valdez and co-authors).**
- Representative-contract selection plus kriging. Gan & Valdez's rank-order kriging was tested on a 190,000-policy synthetic portfolio (NAAJ 2020).
- Synthetic datasets for nested stochastic valuation (*Data*, 2018).
- The 190K VA synthetic dataset (*Dependence Modeling*, 2017, DOI 10.1515/demo-2017-0021) underlies both the SOA 2021 report and the JuliaActuary post.
- Hejazi, Jackson & Gan (2017) compare spatial interpolation against nested MC.

— [Gan publications](https://www2.math.uconn.edu/~gan/ggpaper/gan2019rok.pdf); [Data 2018 via DOAJ](https://doaj.org/article/57fe793f99f9405bab0c0522d220ae67); [software/data page](https://www.math.uconn.edu/~gan/software.html) (secondary)
- The SOA 2021 report cites Gan (2013) clustering at 1% of contracts as "about 14 to 66X faster" than brute force. — [SOA PDF](https://www.soa.org/globalassets/assets/files/resources/research-report/2021/efficient-computation-nested-stochastic.pdf) (verified: primary)

**Automatic differentiation in actuarial work.**
- Joshi & Pitt, "Fast Sensitivity Computations for Monte Carlo Valuation of Pension Funds", *ASTIN Bulletin* 40(2):655–667 (2010). Applies adjoint methods to a defined-benefit scheme (mortality, interest and salary inflation sensitivities). — [IDEAS/RePEc](https://ideas.repec.org/a/cup/astinb/v40y2010i02p655-667_00.html) (verified: abstract page)
- AAD in finance reviews: Capriotti & Giles, "15 Years of Adjoint Algorithmic Differentiation in Finance" (2024); Homescu (2011). An industry talk frames AAD for MCEV sensitivities post-Solvency II. — [Giles review PDF](https://people.maths.ox.ac.uk/gilesm/files/AAD_Review.pdf); [arXiv 1107.1831](https://ar5iv.arxiv.org/html/1107.1831); [IAA talk (S. Ludwig)](https://actuaries.org/app/uploads/2025/06/AFIRERM4_SvenLudwig.pdf) (secondary)
- A 2026 arXiv preprint (SNAPO, arXiv:2605.06570) reportedly includes an insurance/pension ALM example with adjoint cost constant in the number of risk factors. — [arXiv](https://arxiv.org/pdf/2605.06570) (secondary, not opened)
- JuliaActuary 2026 applies forward-mode duals through the nested kernel (section 1). This is the only actuarial nested-stochastic AD example found that has runnable code.

**Cloud and GPU cost studies.**
- The only actuarial cost-per-performance study found with explicit prices is the Milliman February 2026 paper (section 6). No peer-reviewed actuarial cloud-cost study was found.

### Inferences
- Avoiding nested simulation (LSMC, kriging, clustering, scenario reduction) and computing it faster (recurrences, state snapshots, fused kernels, GPU) are complementary. The structural speed-ups in sections 1 and 4 (Tucker & Bull's recurrence, RISP and snapshots, fused kernels) all cut asymptotic or constant work before any hardware change.
- The academic GPU evidence predates modern data-centre GPUs and usually benchmarks against single-threaded CPU code. The Milliman paper explicitly warns against this ("Reference CPU count", "Quality of the reference CPU code", "Sample bias").

### Gaps
- No full text was obtained for: Harrington et al. (2013), Fernández et al. (2018), Bauer et al. (2012), Broadie et al., Gordy & Juneja.
- No published GPU implementation of LSMC proxy calibration for life insurers was found.
- No peer-reviewed AAD application to full life ALM projection with management actions was found.

---

## 5. Precision: FP32 vs FP64, mixed precision, reproducibility, FMA, and NVIDIA's documentation

### Takeaway
Evidence that FP32 is adequate is workload-specific: Monte Carlo option prices where the sampling error dominates, and one simplified VA benchmark at aggregate level. No source tests FP32 for long-horizon liability projections at policy level, for tail quantiles, for reserves near zero, or for ALM with reinvestment. NVIDIA documents the sources of non-reproducibility: FMA contraction, reduction order and thread count, and non-correctly-rounded maths functions. The standard mitigations are a fixed reduction order and higher-precision accumulation. The FP32/FP64 throughput ratio is 64:1 on consumer cards, so FP64 on a consumer GPU can cost far more than FP32.

### Cited findings

**NVIDIA white paper "Floating Point and IEEE 754 Compliance for NVIDIA GPUs"** (CUDA docs v13.5, "Last updated on Dec 03, 2026"). — [docs.nvidia.com/cuda/floating-point](https://docs.nvidia.com/cuda/floating-point/index.html) (verified: primary)
- FMA: "In general, the fused multiply-add operation is faster and more accurate"; the compiler merges multiply and add into FMA by default. Merging can be prevented with explicit-rounding intrinsics or a compiler flag.
- Flags `-ftz`, `-prec-div` and `-prec-sqrt` affect **single precision only**. Default IEEE mode keeps denormals and correctly rounded division and sqrt; "fast mode" flushes denormals and approximates division and sqrt. GPUs have no floating-point exception traps or status flags.
- Math functions are not correctly rounded. For example, the double-precision `sin` is accurate to within 2 ulp, so CPU and GPU libm results can differ.
- "Core Counts": changing threads per block "rearranges parentheses" in a reduction, and CPU and GPU typically use very different thread counts.
- "Verifying GPU Results": differences are "not automatically evidence that the result computed by the GPU is wrong". Comparing against a higher-precision computation helps judge whether lower precision is adequate, but "rounding high precision results to a lower precision is not equivalent to performing the entire computation in" lower precision.
- Caveat: parts of the document's text are dated. It says hardware FMA is "not yet available on the CPU" and names "Tesla Kxx, GTX 8xx" as current, even though the page was updated in 2026.

**Published FP32 vs FP64 tests in Monte Carlo pricing.**
- NAG technical report (du Toit & Ehrlich, ~2013): 10-FX-rate local-volatility basket, 150,000 paths × 360 steps, Xeon E5-2670 vs Tesla K20Xm [measured]:
  - FP64 price 0.5892381192 (CPU) vs 0.5892391192 (GPU);
  - the 98% confidence interval width is 0.05% of the price;
  - single precision is "stable and accurate" and about 2× faster on both platforms;
  - the texture-memory FP32 version runs in 153 ms with error 2.60e-7 relative to FP64.
  
  — [NAG TR1/13](https://support.nag.com/doc/techrep/pdf/tr1_13.pdf) (verified: primary)
- SABR Monte Carlo calibration (Fernández et al., arXiv:2407.20713, 2024; Fermi GeForce GTX 470): 2^20 paths, 123 steps; single vs double prices 224.544601 vs 224.545954 (about 6e-6 relative); speed-ups over CPU 357–567× in SP vs about 74× in DP [measured]. — [arXiv](https://arxiv.org/pdf/2407.20713) (verified: primary)
- In both studies the SP/DP difference is orders of magnitude below the Monte Carlo standard error. Neither is an insurance-liability projection.

**Actuarial precision evidence.**
- JuliaActuary nested VA: FP32 vs FP64 block-level R[s] max relative error 9.1e-7 (38K, 3 inner scenarios) and 8.2e-6 (500 policies). The GPU blockreduce kernel gave 7.25e-7; the atomic-add variant gave 1.5e-5 against CPU FP32. — section 1 (verified: primary)
- Milliman FIA GPU benchmark in FP64; bond valuation in FP32 with no accuracy comparison reported. — Milliman Feb 2026 (verified: primary, local)
- ULP Model Torch recommends float64 and allows float32 as a configuration option; no accuracy comparison is published. — [README](https://github.com/doandanhtu/ulp-model-torch) (verified: primary)
- Actulus used FP64 RK4 on the K40. — [NVIDIA blog](https://developer.nvidia.com/blog/gpus-dsls-life-insurance-modeling/) (verified: primary)

**Mixed precision and accumulation.**
- A Monte Carlo guidance example from spin models: single precision for state, double for aggregates. — [arXiv:1101.1427](https://arxiv.org/pdf/1101.1427) (secondary)
- The JuliaActuary kernel is an instance of FP32 state with FP32 per-thread and in-block accumulation and an FP64 cross-block sum on the host. — kernels.jl (verified: primary)

**Reproducibility.**
- ReproBLAS (Ahrens, Nguyen, Demmel): summation whose result is independent of order, using only IEEE 754-2008 operations; with a 6-word accumulator it costs about 7n additions; one reduction per sum. The project page says the C library supports only single-core use (may be dated). — [UCB EECS-2016-121](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2016/EECS-2016-121.html); [ReproBLAS](https://bebop.cs.berkeley.edu/reproblas) (secondary)
- ExBLAS (Iakymchuk et al.) shows reproducible reductions on a Tesla K20c. — [NIST slides](https://www.nist.gov/document/nre-2015-04-iakymchukpdf) (secondary)
- JuliaActuary's CPU driver: "Per-task partial sums keep the reduction deterministic for a fixed task count; a production system wanting bitwise reproducibility across machines would pin the chunking too." — post (verified: primary)

**FP64 hardware ratio** (CUDA Programming Guide, Compute Capabilities table, "Last updated on Oct 31, 2026"), FP32:FP64 throughput by compute capability. — [CUDA Programming Guide](https://docs.nvidia.com/cuda/cuda-programming-guide/05-appendices/compute-capabilities.html) (verified: primary, parsed from table colspans)

| Compute capability | Example GPUs | FP32:FP64 |
|---|---|---|
| 7.5 | Turing | 32:1 |
| 8.0 | A100 | 2:1 |
| 8.6, 8.7, 8.9 | RTX 30xx; Ada RTX 40xx / L40S | 64:1 |
| 9.0, 10.0 | H100/H200; B200 | 2:1 |
| 10.3 | B300 / Blackwell Ultra | 64:1 |
| 10.7 | — | 4:1 |
| 11.0, 12.x | 12.x includes RTX 50xx and RTX PRO Blackwell | 64:1 |

**Stable functional forms.**
- No actuarial or finance source was found that measures the effect of `expm1`/`log1p` reformulation, compensated (Kahan) summation or FMA on reserves or cash flows (see Gaps).

### Inferences
- The JuliaActuary result supports FP32 only for that model, that aggregate metric and that scenario subset. Discounted sums of differences of similar quantities can lose relative accuracy in FP32 more than a block-level relative error shows, for example reserves near zero, net cash flows or guarantee shortfalls `max(0, W − AV)` near the kink. This is inference; no source tested it.
- A practical mixed-precision pattern supported by the sources: FP32 or FP64 state as validated, FP64 (or compensated) accumulation of PVs and of all cross-thread reductions, fixed-order tree reductions (no atomics) when reproducibility matters, FMA either pinned on both CPU and GPU or disabled for validation runs, and an FP64 reference run on a sample. All of these appear in the NVIDIA paper or the JuliaActuary code. Combining them is my inference.
- Because FP64 runs at 1/64 rate on consumer and some new AI-focused data-centre parts (RTX 30/40/50, B300), "use FP64" and "use a consumer or newest AI GPU" pull in opposite directions. H100/H200/B200 (2:1) and AMD MI300-class parts are the FP64-capable options.

### Gaps
- No published study of FP32 vs FP64 on policy-level life liability projections, tail risk measures (CTE, VaR) from nested runs, or ALM with reinvestment.
- No published measurement in an actuarial setting of Kahan or compensated summation, `expm1`/`log1p` forms, or FMA on/off effects.
- No published cross-device bitwise reproducibility test of an actuarial GPU model.

---

## 6. Hardware FP64 capability, memory and cloud cost (late 2026)

### Takeaway
Among currently rentable GPUs, H100/H200 (34 TFLOPS FP64 vector, SXM) and B200 (about 37 TFLOPS per GPU, derived from the HGX spec) are the high-FP64 NVIDIA options. Blackwell Ultra B300 dropped to about 1.25–1.3 TFLOPS FP64. Rubin is listed at 33 TFLOPS FP64, with NVIDIA promoting emulated FP64 for matrix work, and an HPC-oriented Rubin was announced for 2028. Consumer RTX 4090/5090 have about 1.3–1.6 TFLOPS FP64. On-demand H100 prices on 11 December 2026 range from about \$2.89/GPU-h (RunPod PCIe) to \$12.29/GPU-h (Azure ND 8-GPU).

### Cited findings

**Per-GPU throughput and memory.**

| GPU | FP32 TFLOPS | FP64 TFLOPS (vector / tensor) | Memory | Label / source |
|---|---:|---:|---|---|
| RTX 3070 | not verified | FP32:FP64 = 64:1 (CC 8.6) | — | ratio [vendor] [CUDA guide](https://docs.nvidia.com/cuda/cuda-programming-guide/05-appendices/compute-capabilities.html); absolute not verified (TechPowerUp 403) |
| RTX 4090 | 82.58 | 1.29 | — | Milliman Figure 1 from TechPowerUp, retrieved 24 Sep 2025 (local file) |
| RTX 5090 | 104.8 | 1.64 | 32 GB (Milliman Julia paper) | same |
| A100 80GB (PCIe/SXM) | 19.5 | 9.7 / 19.5 | 80 GB | [vendor] [NVIDIA A100](https://www.nvidia.com/en-us/data-center/a100/) |
| H100 SXM / H100 NVL | 67 / 60 | 34 / 67 and 30 / 60 | 80 GB HBM3, 3.35 TB/s (H100) | [vendor] [NVIDIA H100](https://www.nvidia.com/en-us/data-center/h100/); bandwidth from [NVIDIA Blackwell Ultra blog table](https://developer.nvidia.com/blog/inside-nvidia-blackwell-ultra-the-chip-powering-the-ai-factory-era/) |
| H200 SXM / NVL | 67 / 60 | 34 / 67 and 30 / 60 | 141 GB HBM3E, 4.8 TB/s | [vendor] [NVIDIA H200](https://www.nvidia.com/en-us/data-center/h200/); blog table |
| B200 (HGX B200, 8 GPUs) | 600 per 8 GPUs (75 per GPU, derived) | 296 FP64/FP64-TC per 8 GPUs (≈37 per GPU, derived) | 192 GB HBM3E, 8 TB/s (blog); 180 GB as offered by Lambda/RunPod | [vendor] [NVIDIA HGX](https://www.nvidia.com/en-us/data-center/hgx/) |
| B300 / Blackwell Ultra (HGX B300) | 600 per 8 GPUs | 10 per 8 GPUs (≈1.25 per GPU, derived); The Register: "just 1.3 teraFLOPS at FP64" | 288 GB HBM3E, 8 TB/s | [vendor] HGX page; [The Register, 17 Nov 2026](https://theregister.com/hpc/2026/11/17/gpu-giants-throw-hpc-users-some-tasty-crumbs/5310611) |
| Rubin (HGX Rubin row) | 130 | 33 native; "FP64 DGEMM 200 TFLOPS" (emulated, per The Register) | 288 GB HBM4, 22 TB/s | [vendor] HGX page; The Register |
| Rubin HPC variant (SC26, Nov 2026) | — | not disclosed; The Register's own calculation is "at least 86 percent higher vector performance at double precision"; availability 2028 | — | The Register (secondary on NVIDIA's behalf) |
| AMD MI300X | 81.72 | 81.72 | — | Milliman Figure 1 from TechPowerUp |
| AMD MI430X (announced) | — | 288 peak FP64 | 432 GB HBM4, 23 TB/s | AMD claim via The Register [vendor, secondary] |

Notes on the table:
- NVIDIA's FP64 emulation uses an Ozaki-scheme approach on tensor cores for matrix (DGEMM-type) work. NVIDIA says it maintains FP64 accuracy. — [The Register](https://theregister.com/hpc/2026/11/17/gpu-giants-throw-hpc-users-some-tasty-crumbs/5310611) (verified: primary article)
- (Inference) Emulation does not help scalar, branchy recursive projection kernels, which use vector FP64 units.
- The Milliman paper's launch prices: RTX 5090 \$1,999; H200 or MI300X "over \$30,000" [vendor/press]. — local file

**Cloud prices (retrieved 11 December 2026; USD per hour, Linux, on-demand unless stated).**

| Provider | Instance / GPU | Price | Per GPU (derived) | Source |
|---|---|---:|---:|---|
| Azure (East US) | Standard_HB176rs_v4 (176 cores, CPU) | \$7.20 | — | [Azure Retail Prices API](https://prices.azure.com/api/retail/prices) |
| Azure (East US / East US 2 / West US 3) | Standard_NC80adis_H100_v5 (2×H100) | \$13.96 (West Europe \$18.16) | \$6.98 | same |
| Azure (East US) | Standard_NC40ads_H100_v5 (1×H100) | \$6.98 | \$6.98 | same |
| Azure (East US) | Standard_ND96isr_H100_v5 (8×H100) | \$98.32 | \$12.29 | same |
| Azure (East US 2 / West US 3) | Standard_ND96isr_H200_v5 (8×H200) | \$84.80 (Sweden Central \$110.27) | \$10.60 | same |
| Azure (East US) | Standard_NC24ads_A100_v4 (1×A100 80GB) | \$3.673 | \$3.67 | same |
| Azure (East US) | Standard_HB120rs_v3 (120 cores, CPU) | \$3.60 | — | same |
| AWS EC2 **Capacity Blocks** (reserved blocks, dynamic pricing; not on-demand) | p5.48xlarge 8×H100 | \$47.757 | \$5.970 | [AWS Capacity Blocks pricing](https://aws.amazon.com/ec2/capacityblocks/pricing/) |
| same | p5e.48xlarge 8×H200 | \$54.924 | \$6.866 | same |
| same | p6-b200.48xlarge 8×B200 | \$113.666 | \$14.208 | same |
| same | p4d.24xlarge 8×A100 | \$13.57 | \$1.696 | same |
| Lambda | 1× H100 SXM 80GB | — | \$4.89 (8× instance \$4.59; H100 PCIe \$3.79) | [lambda.ai/pricing](https://lambda.ai/pricing) |
| Lambda | 1× B200 SXM6 180GB | — | \$7.99 (8× instance \$7.69) | same |
| Lambda | 1× A100 40GB; GH200 96GB | — | \$1.99; \$2.59 | same |
| Lambda 1-Click Clusters (2 weeks–1 year) | H100; B200 | — | \$6.16–\$5.54; \$9.86–\$8.87 | same |
| RunPod (default displayed tier; page offers Community/Secure) | H100 PCIe / SXM / NVL | — | \$2.89 / \$4.39 / \$3.19 | [runpod.io/pricing](https://www.runpod.io/pricing) |
| RunPod | H200 141GB; B200 180GB; B300 288GB | — | \$5.29; \$8.99; \$9.29 | same |
| RunPod | A100 80GB PCIe / SXM | — | \$2.09 / \$2.19 | same |
| RunPod | RTX 5090 32GB; RTX 4090 24GB; RTX 3090; RTX PRO 6000 96GB; L40S | — | \$1.39; \$0.89; \$0.50; \$2.69; \$1.09 | same |

All rows in this table are [vendor] list prices, verified: primary on the retrieval date.

- Milliman's February 2026 paper used Azure HB176rs_v4 at \$7.20/h and NC80adis_H100_v5 at \$13.96/h. Today's Azure API returns the same values in East US. It also cited RunPod H100 PCIe at \$1.99/h (accessed 12 Dec 2025); RunPod lists \$2.89 today. — local file; Azure API; RunPod page
- Milliman's cost conclusions [measured performance × list price]: on Azure, GPU vs CPU cost-adjusted benefit is "approximately a single order of magnitude". Using computational speed-up alone "may overestimate the monetary savings by an order of magnitude or more". — local file

### Inferences
- (Derived) At today's Lambda single-H100 price (\$4.89/h), the JuliaActuary 0.41 h full run would cost about \$2.0. The post's "roughly a dollar" implies about \$2.4/h at the time. The post states no price, so treat its cost claim as indicative.
- Cost per FP64 TFLOPS-hour on rented hardware (derived, vector FP64): H100 SXM at \$4.39–\$12.29/h is about \$0.13–\$0.36 per TFLOPS-h; RTX 5090 at \$1.39/h with 1.64 TFLOPS is about \$0.85. For FP64-bound work the data-centre card is cheaper per unit despite the higher hourly rate. For FP32-bound work (5090 at 104.8 TFLOPS) the reverse holds. Real actuarial kernels are often memory or latency bound (Milliman's FIA global-memory experiment), so peak FLOPS ratios are an upper bound on the difference.

### Gaps
- Google Cloud GPU prices were not extracted (the pricing page is dynamic). AWS on-demand p5 prices were not extracted; the capacity-block prices above are a different product.
- TechPowerUp figures for RTX 3070 could not be retrieved (HTTP 403).
- No source gives sustained FP64 throughput for actuarial-style kernels on the B200 or Rubin.

---

## 7. Asset-liability interaction on GPUs: per-period aggregation, reinvestment, checkpointing and flexing

### Takeaway
Published GPU ALM evidence is thin. Milliman reports that per-period interaction (dynamic ALM) is the hard part and that flexing makes ALM GPU-friendly. Its checkpoint experiment shows that returning control to the CPU each period with a full copy of the results cost +299% (annual), +486% (quarterly) and +746% (monthly) runtime on one H100, before any asset logic was run. No published design was found that runs reinvestment and rebalancing fully on device with a per-period reduction across policies at production scale.

### Cited findings

**Milliman February 2026 paper** (local file; verified: primary).
- Approaches described:
  - *Full or dynamic ALM*: liabilities and assets are projected period by period, with "aggregation and allocation calculations in each period". These reduce operations "scale less efficiently" than map operations, and the approach is memory-heavy.
  - *Flexing*: project deterministic base liability cash flows first, then scale them per stochastic scenario per period at an aggregate level (for example by product or guaranteed rate). This "requires a sacrifice of some precision" but removes the per-step aggregate-allocate dependency. An analogous asset pre-projection plus scaling is suggested.
- French client prototype supporting flexing and full dynamic, on CPU and GPU [measured]: about 10× vs a multi-CPU run with 8 cores, 2,000 stochastic simulations, a 100k-policy portfolio, 5,000 assets and the flexing model. It was a "very naïve CPU-to-GPU code conversion". Per-stage gains were up to a 95% runtime reduction (ESG data transformations, output generation) vs about 50% (liability cash-flow aggregation, model set-up). GPUDirect Storage gave a 12× faster result-file generation.
- FIA checkpoint experiment (Python/Numba, FP64, one H100 of the NC80adis_H100_v5):
  - Policy state per scenario was moved from local structures to global memory. Runtime rose 612%–1,405% across sizes (81,920 policies: 10.24 s → 114.79 s), attributed to more global-memory calls and non-coalesced layout.
  - A hybrid with local storage plus an explicit update of an expanded global state restored performance.
  - Then, "at the end of each call to the kernel, we copied the entire results data structure back to the CPU". Runtimes: none 14.59 s; annual 58.18 s (+299%); quarterly 85.53 s (+486%); monthly 123.47 s (+746%) [measured].
  - The cause is given as transfers back to the CPU plus reloading global data into local structures. "If the asset strategy were also run on the GPU, there would be no need to move the results to the CPU."
  - The policy count for the checkpoint table is not stated (its "None" time, 14.59 s, does not match any Figure 9 row).

**Milliman 2023 papers.**
- The 2023 paper distinguishes dynamic ALM, where "all liability policies [are] kept in memory" with aggregation per period, from flexing, where model points are independent and can be dropped from memory once computed. It expects lower GPU benefit for dynamic ALM. — [Milliman 2023 PDF](https://edge.sitecorecloud.io/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2023-Articles/3-13-23_Building-In-House-Projection.pdf) (verified: primary)
- The 2023 slides report a flexing ALM PoC at 10–15× vs 8 cores and 80–120× vs a single core. — [slides](https://insurancedatascience.gitlab.io/downloads/London2023/Karol_Maciejewski.pdf) (verified: primary)

**Milliman March 2026 Julia ALM use case** [measured].
- One representative aggregate policy with dynamic lapse tied to asset returns; cash, equities, short and long bonds; rebalancing to a strategic allocation; 1M interest-rate scenarios. CPU only: Julia parallel 2.37 s vs Numba parallel 6.50 s. Because the liability is a single aggregate policy, no per-period reduction across policies is involved. — local file (verified: primary)

**Academic.**
- Fernández et al. (J. Comput. Sci. 2018) GPU ALM with monthly rebalancing to target proportions (secondary, full text not accessed). — [DOI](https://doi.org/10.1016/j.jocs.2017.05.010)

**modelx blog.**
- A post titled "Why dynamic ALM models are slow" exists. — [modelx.io/allposts](https://modelx.io/allposts) (title verified; content not read)

**JuliaActuary nested VA as a pattern.**
- It keeps the outer state on the device (snapshot array of about 1.4 GB for 190K × 121) and reduces on the device per switch point. Only `120 × ngroups` partials return to the host per outer scenario, and results are checkpointed to CSV per outer scenario. There is no asset-liability feedback in that model. — section 1 (verified: primary)

### Inferences
- The Milliman checkpoint figures are an upper bound on the cost of a CPU-side asset strategy, because they copied the *entire* results structure every period and reloaded state. Copying only per-period aggregates (for example `ngroups` partial sums, as in the JuliaActuary reduction pattern) and applying the asset response as a small per-scenario vector on the device would move far less data. That is untested in the published sources.
- Designs supported by the evidence:
  - (a) flexing, so liabilities stay embarrassingly parallel;
  - (b) for dynamic ALM, a per-period on-device reduction across policies (fixed-order block reduce plus a small cross-block sum), followed by an on-device or host asset step on aggregated vectors and a broadcast of crediting or lapse factors back to policies;
  - (c) avoid per-policy state round-trips to the host.
  
  (b) is assembled from the Milliman and JuliaActuary mechanisms, not from a published benchmark.

### Gaps
- No published benchmark of on-device reinvestment, rebalancing or management actions with per-period aggregation across a realistic policy count.
- No published measurement of checkpointing only aggregates (as opposed to full state) to the CPU.
- The policy count and scenario configuration of Milliman's checkpoint table are not stated.
- The content of the modelx "Why dynamic ALM models are slow" post was not read.
