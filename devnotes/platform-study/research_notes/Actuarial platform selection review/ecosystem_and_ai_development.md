# Ecosystem and AI-assisted development for candidate actuarial/ALM platform languages (C/C++, Rust, Julia, .NET/C#, Codon; Python control plane) — status at 11 December 2026

How these notes were made: version numbers and release dates come from direct queries to the package registries on 11 Dec 2026: PyPI JSON API, crates.io API, NuGet v3 API, and the Julia General registry `Versions.toml` files. The Julia registry does not record dates, so Julia entries give the version only. README, licence and changelog text was read from raw.githubusercontent.com. In a second pass, the primary documents were downloaded with curl and read as text: arXiv abstract and full-text pages, swebench.com, the Rust project goals page, the rustc dev guide, Conning, Modular docs, the Exaloop blog and benchmarkregistry.org.

**Verification tags:**
- **[V]** = verified in the primary source (the registry API, the project's own README/LICENSE/changelog, or the paper or page itself), read in this session.
- **[S]** = secondary only (search-engine extract or aggregator; primary not opened).
- **[U]** = unverified background knowledge, which should be checked before reliance.

Registry-derived versions and dates are all [V], and the tag is omitted on them. Statements labelled "background knowledge" are [U].

Weighting note for Part A, at the owner's direction (11 Dec 2026): A1 (pricing libraries) and A2 (actuarial libraries) are now low-weight. Those libraries are immature, often slow and easy to port, so the mature general-purpose ecosystem around the engine (Part C) counts for much more in the ratings.

## A1. Asset and derivative pricing libraries; reusability for multi-period ALM projection

### Takeaway
QuantLib (C++, BSD-3) is still the only broad, actively maintained open-source fixed-income library. Version 1.44 was released in October 2026 and 1.45 is in development. It is reached natively from C++ and through SWIG bindings from Python, C#, Java, Scala and R. ORE (Modified BSD) extends it with simulation and XVA, and QLNet is an independent C# port with recent preview releases. Rust (RustQuant, last crate release Nov 2024) and Julia (FinanceModels.jl, QuantLib.jl 0.1.1) are much thinner. For ABS/MBS waterfalls, the only real open-source option is AbsBox/Hastructure, written in Haskell and reached over REST. Every candidate other than C++ reaches QuantLib-grade pricing only through another runtime.

### Cited Findings
**QuantLib (C++)**
- QuantLib Python wheel `QuantLib` 1.44 was uploaded on 2026-10-13 under BSD-3-Clause — [PyPI QuantLib](https://pypi.org/project/QuantLib/)
- The master-branch changelog already has a "Changes for QuantLib 1.45" heading. It deprecates `JointStochasticProcess` for removal "probably release 1.50" — [QuantLib News.md](https://raw.githubusercontent.com/lballabio/QuantLib/master/News.md)
- QuantLib 1.44 notes:
  - equity total return swaps gain periodic equity payments;
  - Boost `any`/`optional` can no longer be selected (std only);
  - features deprecated in 1.39 are removed, and new deprecations (MakeOIS, MakeVanillaSwap and MakeCms constructors, `ext::optional` aliases) are targeted for 1.49;
  - "still able to test this release with Visual C++ 2017", which may not hold for future releases.
  
  Source: [QuantLib News.md](https://raw.githubusercontent.com/lballabio/QuantLib/master/News.md). Inference: the deprecation-then-removal cycle runs about 5 releases (roughly 2.5 years at about 4 releases a year), so generated code that targets QuantLib has to track API churn.
- QuantLib-SWIG "provides the means to use QuantLib from a number of languages; currently their list includes Python, C#, Java, Scala and R." Julia and Rust are not on that list — [QuantLib-SWIG README](https://raw.githubusercontent.com/lballabio/QuantLib-SWIG/master/README.md)
- I did not re-verify QuantLib's instrument scope this session. Background knowledge says it covers fixed/floating/amortising/callable bonds, vanilla and OIS swaps, cross-currency basis swap rate helpers, FX forwards, and multi-curve bootstrapping, and has no ABS/MBS cash-flow waterfall engine. The 1.44 notes add no ABS functionality — [QuantLib News.md](https://raw.githubusercontent.com/lballabio/QuantLib/master/News.md)

**ORE (Open Source Risk Engine)**
- ORE provides "contemporary risk analytics and value adjustments (XVAs)", trade and market data interfaces (API and XML), and "simple application launchers in Excel, LibreOffice, Python, Jupyter". It "is based on QuantLib … and it extends QuantLib in terms of simulation models, financial instruments and pricing engines". The licence is Modified BSD and Acadia Inc is the sponsor — [ORE README](https://raw.githubusercontent.com/OpenSourceRisk/Engine/master/README.md)
- The Python package `open-source-risk-engine` 1.8.18.0 was uploaded on 2026-12-02 — [PyPI open-source-risk-engine](https://pypi.org/project/open-source-risk-engine/)

**QLNet (C#)**
- QLNet is "a financial library written in C# derived primarily from its C++ counterpart, Quantlib" and "also contains new developments on the bond market like MBS, Amortized Cost, PSA Curve and others" — [QLNet README](https://raw.githubusercontent.com/amaggiulli/QLNet/develop/README.md)
- NuGet shows 1.13.3-preview.26/.28/.29 published 2026-12-07 to 2026-12-08, targeting net10.0 and .NETStandard2.0. A "17.0.0" entry carries the placeholder date 1900-01-01, which suggests an unlisted or aberrant version (my interpretation) — [NuGet QLNet](https://www.nuget.org/packages/QLNet). Conclusion: actively maintained, but recent builds are previews and the last stable 1.13.x has not been re-verified.

**Rust**
- `RustQuant`: the last crates.io release is 0.3.1, dated 2024-11-19, with about 107k downloads — [crates.io RustQuant](https://crates.io/crates/RustQuant). Its README lists modules for autodiff (AAD), cashflows, data (curves/term structures, Parquet I/O), instruments ("Bonds, Options … Future additions will include swaps, futures, CDSs"), math and models (short-rate, Brownian motion). Dual MIT/Apache-2.0 licence — [RustQuant README](https://raw.githubusercontent.com/avhz/RustQuant/main/README.md). No crate release in more than two years means a dormant release cadence.
- The crate `quantlib` 0.1.0 dates from 2020-03-24 and has about 3.4k downloads, so it is abandoned — [crates.io quantlib](https://crates.io/crates/quantlib)
- There is no official QuantLib Rust binding. QuantLib-SWIG's language list has no Rust — [QuantLib-SWIG README](https://raw.githubusercontent.com/lballabio/QuantLib-SWIG/master/README.md)

**Julia**
- FinanceModels.jl is at 7.6.0 and FinanceCore.jl at 3.2.0 — [General registry FinanceModels](https://raw.githubusercontent.com/JuliaRegistries/General/master/F/FinanceModels/Versions.toml); [FinanceCore](https://raw.githubusercontent.com/JuliaRegistries/General/master/F/FinanceCore/Versions.toml). FinanceModels fits yield models (for example `fit(Spline.Linear(), ZCBYield(...))`), and "the models can be used to project contracts through time: most basically as a series of cashflows" — [FinanceModels README](https://raw.githubusercontent.com/JuliaActuary/FinanceModels.jl/master/README.md)
- QuantLib.jl (pazzo83) is a separate native-Julia partial port at registry version 0.1.1 — [General registry QuantLib](https://raw.githubusercontent.com/JuliaRegistries/General/master/Q/QuantLib/Versions.toml), [Package.toml](https://raw.githubusercontent.com/JuliaRegistries/General/master/Q/QuantLib/Package.toml). A 0.1.x version suggests experimental status. The last commit date could not be checked because the GitHub API was blocked.
- Miletus.jl (JuliaComputing repo) is at registry version 1.2.1 — [General registry Miletus](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/Miletus/Versions.toml), [Package.toml](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/Miletus/Package.toml)

**Structured credit / ABS**
- Hastructure is written in Haskell. It does "cashflow projection for deal/transactions described in either Haskell structure or JSON via RESTful Service", with deal components such as bonds, assets, accounts, waterfall, trigger and fees, plus pool performance and interest-rate assumptions. Its outputs are bond/account/fee cash flows and bond pricing. It ships as a Docker image (`yellowbean/hastructure`), and integration with "Java/C#/C++/JavaScript/Python" is through REST — [Hastructure README](https://raw.githubusercontent.com/yellowbean/Hastructure/master/README.md)
- AbsBox is the Python front end: version 0.52.8 on PyPI, uploaded 2026-10-11, Apache licence — [PyPI absbox](https://pypi.org/project/absbox/). Supported assets include residential mortgages, ARMs, IO/PO and balloon mortgages, auto loans, corporate loans and leases (CMBS), and it describes a "human readable waterfall" — [AbsBox README](https://raw.githubusercontent.com/yellowbean/AbsBox/main/README.md)

### Inferences
- For multi-period ALM, the reusable parts of QuantLib and ORE are mainly cash-flow generation (schedules, coupons, amortisation), curve objects and point-in-time pricing engines. Projecting a portfolio forward through time under stochastic scenarios has to be written by the user. ORE's simulation/XVA framework, which is built for exposure simulation, comes closest. FinanceModels.jl explicitly supports projecting contracts as cash-flow series, which matches ALM use more closely, but its instrument scope is narrow.
- Native access by language: C++ gets QuantLib/ORE natively. Python gets them through SWIG wheels. C# gets them either through the QuantLib-SWIG C# binding or through QLNet, an independent port that also covers MBS/PSA. Julia and Rust have no maintained QuantLib binding, so they would need their own C++ wrapper or a call out to Python. Codon would reach QuantLib only through its Python interop (CPython runtime) or C FFI.
- ABS/MBS: Hastructure is a separate Haskell service. Any candidate would call it over HTTP/JSON, or the waterfall logic would be generated natively. For a bulk ALM run, the per-deal HTTP round-trip makes it most suitable for portfolio-level asset cash-flow generation that is cached per scenario.

### Gaps
- QuantLib 1.44's exact instrument list (cross-currency swap pricing engines, callable-bond engines) was not re-verified from documentation.
- The QLNet GitHub last-commit date and the meaning of the NuGet "17.0.0" entry were not verified (GitHub API blocked).
- A dedicated open-source prepayment/default model library (for example PSA/CPR/SDA curves outside QLNet and AbsBox) was not found in the time available.
- The scope of the ORE 1.8.18 release notes was not read.

## A2. Actuarial libraries, mortality tables and economic scenario generators

### Takeaway
Open-source actuarial modelling sits almost entirely in Python (lifelib/modelx, cashflower, heavylight, pyliferisk) and Julia (JuliaActuary). Both are actively released in 2026. C++, Rust and .NET have no comparable open-source actuarial libraries that I found. The regulatory US ESG (NAIC GOES, prescribed from the 2026 Valuation Manual) is Conning's GEMS calibration delivered as scenario files. It is not an open-source library.

### Cited Findings
- lifelib 0.17.6 was uploaded on 2026-12-05 under the MIT licence and describes itself as "a collection of open-source life actuarial models written in Python" — [PyPI lifelib](https://pypi.org/project/lifelib/); [lifelib README](https://raw.githubusercontent.com/lifelib-dev/lifelib/main/README.rst)
- modelx 0.33.0 was uploaded on 2026-09-05 under LGPLv3 — [PyPI modelx](https://pypi.org/project/modelx/)
- cashflower 0.10.9 ("Framework for actuarial cash flow models") was uploaded on 2026-10-12 — [PyPI cashflower](https://pypi.org/project/cashflower/)
- heavylight 1.0.11 was uploaded on 2026-03-01. It is a "lightweight actuarial modelling framework", a single script that "only depends on pandas and numpy" — [PyPI heavylight](https://pypi.org/project/heavylight/); [heavylight README](https://raw.githubusercontent.com/lewisfogden/heavylight/main/README.md)
- pyliferisk 1.13.0 was uploaded on 2026-11-11 under GPL-3.0-or-later — [PyPI pyliferisk](https://pypi.org/project/pyliferisk/). The GPL licence matters for embedding.
- pymort 2.0.1 dates from 2024-03-23, so it has had no release for about 2.7 years — [PyPI pymort](https://pypi.org/project/pymort/)
- JuliaActuary versions: MortalityTables.jl 3.0.0, LifeContingencies.jl 3.0.0, ActuaryUtilities.jl 6.1.0, EconomicScenarioGenerators.jl 0.7.0 — [General registry MortalityTables](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/MortalityTables/Versions.toml), [LifeContingencies](https://raw.githubusercontent.com/JuliaRegistries/General/master/L/LifeContingencies/Versions.toml), [ActuaryUtilities](https://raw.githubusercontent.com/JuliaRegistries/General/master/A/ActuaryUtilities/Versions.toml), [EconomicScenarioGenerators](https://raw.githubusercontent.com/JuliaRegistries/General/master/E/EconomicScenarioGenerators/Versions.toml)
- EconomicScenarioGenerators.jl is in "Maintenance mode": "prefer FinanceModels.ShortRate.{Vasicek, CoxIngersollRoss, HullWhite} together with FinanceModels.simulate/pv_mc (FinanceModels ≥ 6) … EconomicScenarioGenerators.jl remains the home of Correlated — copula-correlated simulation across multiple models" — [ESG.jl README](https://raw.githubusercontent.com/JuliaActuary/EconomicScenarioGenerators.jl/master/README.md)
- [V] NAIC GOES: "As part of the 2026 Valuation Manual, the NAIC has switched the models it uses for reserve and capital calculations from the Academy Interest Rate Generator (AIRG) to a custom calibration of Conning's GEMS® Economic Scenario Generator". Conning makes "these calibrations available to insurance companies who wish to calculate the reserves and capital for their economically sensitive products" — [Conning NAIC GOES](https://www.conning.com/software-and-services/naic-goes). [S] Conning offers desktop, browser and API versions of GEMS, and the scenario files are posted at [naic.conning.com documentation](https://naic.conning.com/documentation)
- [S] An exposed amendment allows companies to phase in the VM-20 Appendix 1 ESG requirements over 36 months from 1 Jan 2026 — [NAIC APF 2025-04](https://content.naic.org/sites/default/files/inline-files/APF%202025-04%20Economic%20Scenario%20Generator%2004072025.docx). [S] NAIC GOES subgroup materials describe a SharePoint fallback for distributing the scenario files — [NAIC GOES Subgroup](https://content.naic.org/committees/a-e/generator-economic-scenarios-sg)

### Inferences
- Python and Julia are the only candidates that can reuse open-source actuarial building blocks. A C++, Rust, C# or Codon engine would re-implement commutation, decrement and mortality-table logic, which is not hard for generated code, and would load SOA tables (mort.soa.org XTbML) through Python/Julia or through its own parser.
- Codon can compile only pure-Python numeric code. lifelib/modelx models depend on the modelx runtime and pandas, so they are not directly Codon-compilable (background knowledge about Codon's limited pandas support; not verified this session).
- GOES scenarios arrive as files. Every candidate can ingest them, ideally after conversion to Parquet/Arrow once, so the ESG is language-neutral. Open-source ESG choices are JuliaActuary (Julia) or self-written ones.

### Gaps
- The MortalityTables.jl README was fetched, but the mort.soa.org reference was not extracted. Table-source coverage was not re-verified.
- No open-source actuarial library in C++, Rust or .NET was found; the search was limited and not exhaustive.
- The GOES 2026 file format and download URL were not confirmed.

## A3. Optimisation solvers and modelling layers

### Takeaway
HiGHS (MIT; LP, convex QP, MIP) is the default open-source choice and is fully current in December 2026 across Python, C#, Julia and Rust. SCIP is now Apache-2.0. Clarabel (Apache-2.0, conic) is native in Rust and Julia. First-class algebraic modelling layers exist in Julia (JuMP 1.32.1) and Python (CVXPY 1.9.4, Pyomo, OR-Tools). Rust has good_lp, and C++ and C# mostly have solver-specific APIs.

### Cited Findings
- HiGHS solves LP, convex QP ("Q must be positive semi-definite") and MIP. It is written in C++ with some C and has no third-party dependencies. Interfaces exist for C, C#, Fortran and Python, and the licence is MIT. The HiPO interior-point extras (`highspy-extras`) are Apache 2.0 — [HiGHS README](https://raw.githubusercontent.com/ERGO-Code/HiGHS/master/README.md)
- Current HiGHS releases by language:
  - `highspy` 1.16.1, uploaded 2026-12-02 (MIT) — [PyPI highspy](https://pypi.org/project/highspy/);
  - NuGet `Highs.Native` 1.16.1, published 2026-12-02 (MIT) — [NuGet Highs.Native](https://www.nuget.org/packages/Highs.Native);
  - HiGHS.jl 1.29.0 — [General registry HiGHS](https://raw.githubusercontent.com/JuliaRegistries/General/master/H/HiGHS/Versions.toml);
  - Rust crate `highs` 2.4.0, dated 2026-07-09 — [crates.io highs](https://crates.io/crates/highs);
  - Rust modelling crate `good_lp` 1.16.0, dated 2026-12-08 — [crates.io good_lp](https://crates.io/crates/good_lp)
- The SCIP repository LICENSE is Apache License 2.0 — [SCIP LICENSE](https://raw.githubusercontent.com/scipopt/scip/master/LICENSE). PySCIPOpt 6.3.0 was uploaded on 2026-10-11 under MIT — [PyPI pyscipopt](https://pypi.org/project/pyscipopt/). SCIP.jl is at 0.12.8 — [General registry SCIP](https://raw.githubusercontent.com/JuliaRegistries/General/master/S/SCIP/Versions.toml)
- Clarabel solves "LPs, QPs, SOCPs and SDPs … exponential, power cone and generalized power cone". It is native Rust with a Python interface and a separate Julia implementation, under Apache-2.0 — [Clarabel.rs README](https://raw.githubusercontent.com/oxfordcontrol/Clarabel.rs/main/README.md). Version 0.11.1 was released on 2025-06-11 on both PyPI and crates.io, so there has been no release for 18 months — [crates.io clarabel](https://crates.io/crates/clarabel); [PyPI clarabel](https://pypi.org/project/clarabel/). Clarabel.jl is also at 0.11.1 — [registry](https://raw.githubusercontent.com/JuliaRegistries/General/master/C/Clarabel/Versions.toml)
- OSQP: Python 1.1.3, uploaded 2026-06-12 (Apache-2.0) — [PyPI osqp](https://pypi.org/project/osqp/). Rust crate 1.0.1, dated 2025-04-21 — [crates.io osqp](https://crates.io/crates/osqp). OSQP.jl 0.8.1 — [registry](https://raw.githubusercontent.com/JuliaRegistries/General/master/O/OSQP/Versions.toml)
- Ipopt: cyipopt 1.7.0, uploaded 2026-04-20 (EPL-2.0) — [PyPI cyipopt](https://pypi.org/project/cyipopt/). Ipopt.jl 1.17.1 — [registry](https://raw.githubusercontent.com/JuliaRegistries/General/master/I/Ipopt/Versions.toml)
- OR-Tools: the last stable release is 9.15.6755 (2026-01-14), and 10.0.0rc1 was uploaded on 2026-11-25 (Apache 2.0) — [PyPI ortools](https://pypi.org/project/ortools/)
- CVXPY 1.9.4 was uploaded on 2026-11-28 (Apache-2.0) — [PyPI cvxpy](https://pypi.org/project/cvxpy/). JuMP is at 1.32.1 — [General registry JuMP](https://raw.githubusercontent.com/JuliaRegistries/General/master/J/JuMP/Versions.toml)

### Inferences
- First-class modelling layers: Julia (JuMP, solver-agnostic through MathOptInterface) and Python (CVXPY, Pyomo, OR-Tools' linear solver wrapper) are strongest. Rust has `good_lp` (LP/MIP) plus solver crates. C++ and C# mostly program solver APIs directly; OR-Tools provides C++ and C# modelling APIs (background knowledge). Codon would call the Python layers through CPython interop, which gives no speed benefit.
- For ALM uses (asset-allocation LP/QP, liability-matching MIPs, SAA reinvestment rules), HiGHS covers LP, QP and MIP across all candidates. Conic or nonlinear problems need Clarabel or Ipopt. Warm-starting the simplex basis in HiGHS between similar problems (for example consecutive projection periods) is supported in its API (background knowledge, not re-verified).
- Commercial solvers (Gurobi, CPLEX, Xpress, MOSEK) all have C, C++, Python, C# and Julia interfaces (background knowledge). Rust bindings are community-maintained.

### Gaps
- The HiGHS warm-start and MIP feature list (FEATURES.md was downloaded but not parsed in detail) and Pyomo's current version were not checked.
- The Rust highs crate is a community wrapper; its maintainer and coverage of the latest HiGHS were not checked.

## A4. Automatic differentiation

### Takeaway
Enzyme, which works on LLVM IR, gives AD to C/C++, Julia (Enzyme.jl 0.13.221), Rust and Fortran, and its papers cover CUDA/ROCm GPU kernels. In Rust it is now on nightly as `std::autodiff`, but it is still experimental and needs fat LTO and a flag. Julia has the most mature and varied AD stack (ForwardDiff 1.5.1, Enzyme, Mooncake, Zygote, DifferentiationInterface). Python has JAX 0.12.1. For DV01/KRD/CS01 on smooth projections, AD gives exact sensitivities. Discrete management actions (if/thresholds) make the function non-differentiable, so bump-and-revalue or smoothing is still needed there.

### Cited Findings
- Enzyme has "Julia bindings, Rust bindings, and Fortran bindings". Its cited papers include "Reverse-Mode Automatic Differentiation and Optimization of GPU Kernels via Enzyme" (keywords CUDA, ROCm) and work on AD of OpenMP, MPI and Julia tasks — [Enzyme README](https://raw.githubusercontent.com/EnzymeAD/Enzyme/main/Readme.md)
- Enzyme.jl is at registry version 0.13.221. The still-0.x version with a very high patch count shows rapid iteration — [General registry Enzyme](https://raw.githubusercontent.com/JuliaRegistries/General/master/E/Enzyme/Versions.toml)
- [V] Rust project goals 2026: "std::autodiff just got enabled in nightly, and std::offload wil soon follow once we update rustc to LLVM 22". It also plans to demonstrate std::autodiff combined with std::offload and a new MLIR backend — [Rust project goals 2026 high-level ML](https://goals.rust-lang.org/2026/high-level-ml.html)
- [V] rustc dev guide: install with `rustup +nightly component add enzyme`. "Autodiff is still experimental, so if you want to use it in your own projects, you will need to add lto="fat" to your Cargo.toml and use RUSTFLAGS="-Zautodiff=Enable" cargo +enzyme" — [rustc-dev-guide autodiff installation](https://rustc-dev-guide.rust-lang.org/autodiff/installation.html); [core::autodiff nightly docs](https://doc.rust-lang.org/nightly/core/autodiff/index.html)
- The older Rust crates are stale: `enzyme` 0.4.0 dates from 2021-12-26 — [crates.io enzyme](https://crates.io/crates/enzyme) — and `autodiff` 0.7.0 from 2023-03-29 — [crates.io autodiff](https://crates.io/crates/autodiff). RustQuant includes its own AAD module — [RustQuant README](https://raw.githubusercontent.com/avhz/RustQuant/main/README.md)
- Julia AD versions: ForwardDiff 1.5.1, Mooncake 0.5.74, Zygote 0.7.22, DifferentiationInterface 0.7.22 — [ForwardDiff](https://raw.githubusercontent.com/JuliaRegistries/General/master/F/ForwardDiff/Versions.toml), [Mooncake](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/Mooncake/Versions.toml), [Zygote](https://raw.githubusercontent.com/JuliaRegistries/General/master/Z/Zygote/Versions.toml), [DifferentiationInterface](https://raw.githubusercontent.com/JuliaRegistries/General/master/D/DifferentiationInterface/Versions.toml)
- JAX 0.12.1 was uploaded on 2026-11-18 under Apache-2.0 — [PyPI jax](https://pypi.org/project/jax/)

### Inferences
- Maturity ranking for production AD in an ALM engine: Julia (ForwardDiff for few-input sensitivities such as KRD buckets, and Enzyme or Mooncake for reverse mode) > C++ (Enzyme or operator-overloading AAD tools such as CoDiPack, XAD or dco/c++; background knowledge) > Python/JAX (only if the engine is written in JAX) > Rust (nightly-only std::autodiff, or hand-rolled dual numbers) > C# (no mainstream AD; background knowledge) > Codon (no AD tooling found).
- Forward-mode dual numbers are trivial for an AI agent to generate in any language with operator overloading (C++, Rust, C#, Julia) for a small number of sensitivities (about 10 to 20 KRD buckets, one CS01). Reverse mode or Enzyme brings real gains only with many risk factors.
- Discontinuities (crediting-rate floors, dynamic lapse thresholds, rebalancing triggers, MIP-based reinvestment) produce zero or undefined derivatives. Standard practice (background knowledge) is to fall back to finite differences or use smoothed proxies for those components.

### Gaps
- CoDiPack, XAD and other C++ AAD tools were not queried for versions this session.
- Enzyme GPU maturity for production use (versus research papers) is not established beyond the README citations.
- No .NET AD library was assessed.

## A5. Data interchange and storage (Arrow, Parquet, DuckDB, Polars)

### Takeaway
Apache Arrow, Parquet and DuckDB are current in every candidate language, but not at the same pace. Python, Rust, Julia and C++ track releases quickly. .NET lags: Apache.Arrow NuGet is at 23.0.0 (May 2026) against pyarrow 26.0.1, and DuckDB.NET 2.x is still in preview. Polars is Rust-native, but its Rust crate is still 0.x while the Python package is at 2.x. Arrow's C Data Interface is the practical zero-copy handover from any native engine to Python.

### Cited Findings
- pyarrow 26.0.1 was uploaded on 2026-11-03 under Apache-2.0 — [PyPI pyarrow](https://pypi.org/project/pyarrow/)
- Rust `arrow` 60.2.0 was released on 2026-11-21 and has about 111.6M downloads — [crates.io arrow](https://crates.io/crates/arrow)
- .NET `Apache.Arrow` 23.0.0 was published on 2026-05-06 (Apache-2.0), with no release since — [NuGet Apache.Arrow](https://www.nuget.org/packages/Apache.Arrow)
- Julia Arrow.jl is at 2.8.1 — [General registry Arrow](https://raw.githubusercontent.com/JuliaRegistries/General/master/A/Arrow/Versions.toml)
- DuckDB is at 2.0.1 in Python (uploaded 2026-11-20) and in Julia — [PyPI duckdb](https://pypi.org/project/duckdb/); [registry DuckDB.jl](https://raw.githubusercontent.com/JuliaRegistries/General/master/D/DuckDB/Versions.toml). The Rust crate is `duckdb` 1.20001.0, dated 2026-11-20 (a version-encoding scheme for 2.0.1) — [crates.io duckdb](https://crates.io/crates/duckdb). .NET `DuckDB.NET.Data` 1.5.6.1 is the stable release (2026-10-15), with 2.0.1-preview.1 (2026-11-20), under MIT — [NuGet DuckDB.NET.Data](https://www.nuget.org/packages/DuckDB.NET.Data)
- Polars: Python 2.2.0, uploaded 2026-11-24 — [PyPI polars](https://pypi.org/project/polars/). The Rust crate is 0.55.2, dated 2026-08-06 — [crates.io polars](https://crates.io/crates/polars)
- Parquet.Net (pure .NET) is at 6.1.0 stable, with 6.1.1-pre.1 — [NuGet Parquet.Net](https://www.nuget.org/packages/Parquet.Net)
- ndarray 0.17.2 (2026-01-10) and faer 0.24.4 (2026-06-24) are Rust's numeric array and linear-algebra crates — [crates.io ndarray](https://crates.io/crates/ndarray); [crates.io faer](https://crates.io/crates/faer)

### Inferences
- Zero-copy handover pattern: the engine writes results into Arrow arrays and exports them through the Arrow C Data Interface (the ArrowArray/ArrowSchema structs, with PyCapsule `__arrow_c_array__`/`__arrow_c_stream__` on the Python side; background knowledge). Python then wraps them with pyarrow or Polars without copying. This works natively from C++ (Arrow C++ or nanoarrow), Rust (arrow-rs FFI, or pyo3-arrow) and Julia (Arrow.jl through PythonCall, or writing IPC). From .NET, the Arrow C Data Interface exists in Apache.Arrow (background knowledge), but the version lag suggests lower priority.
- For batch ALM runs, the simplest robust pattern for every candidate is to write Parquet or Arrow IPC files and query them with DuckDB or Polars from Python dashboards. The C-ABI zero-copy route is only worth it for interactive or in-process runs.
- Codon: no Arrow implementation was found. It would have to go through CPython interop or write raw buffers.

### Gaps
- Arrow C Data Interface support in .NET and Julia was not verified from current documentation.
- The Arrow C++ library version was not separately queried (pyarrow 26 implies Arrow C++ 26).
- Codon's Arrow/Parquet support was not found.

## A6. Dashboards, application layers and engine-to-Python integration; Excel integration

### Takeaway
Python dashboard frameworks (Dash, Streamlit, Panel, marimo, Shiny) all had releases in Oct–Dec 2026, and they are the natural front end. Each candidate engine connects to them through a mature binding:
- C++: nanobind 3.1 or pybind11 3.1
- Rust: PyO3 0.30 plus maturin 1.16
- Julia: juliacall/PythonCall 0.9.37
- .NET: pythonnet 3.2.1
- Codon: compiled extension, or `codon-jit` 0.5.8

C++ and Rust give the lightest deployment (a single wheel with no extra runtime). Julia and .NET embed a second runtime with startup/JIT and packaging costs. Native dashboard stacks also exist: Julia (Genie/Stipple, Pluto, Makie), Rust (Leptos, Tauri, egui) and .NET (Blazor).

### Cited Findings
- Python dashboards:
  - Dash 4.5.2 (2026-11-27, MIT) — [PyPI dash](https://pypi.org/project/dash/)
  - Streamlit 1.68.0 (2026-12-01, Apache-2.0) — [PyPI streamlit](https://pypi.org/project/streamlit/)
  - Panel 1.11.2 (2026-12-01, BSD) — [PyPI panel](https://pypi.org/project/panel/)
  - marimo 0.26.1 (2026-12-03, Apache-2.0) — [PyPI marimo](https://pypi.org/project/marimo/)
  - Shiny for Python 1.9.0 (2026-10-29, MIT) — [PyPI shiny](https://pypi.org/project/shiny/)
- Julia: Pluto 1.1.0, Genie 6.4.1, Stipple 1.3.2, Makie 0.24.17 — [Pluto](https://raw.githubusercontent.com/JuliaRegistries/General/master/P/Pluto/Versions.toml), [Genie](https://raw.githubusercontent.com/JuliaRegistries/General/master/G/Genie/Versions.toml), [Stipple](https://raw.githubusercontent.com/JuliaRegistries/General/master/S/Stipple/Versions.toml), [Makie](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/Makie/Versions.toml)
- Rust UI: Leptos 0.8.23 (2026-12-04), Tauri 2.13.0 (2026-11-28), egui 0.38.0 (2026-12-01) — [crates.io leptos](https://crates.io/crates/leptos), [tauri](https://crates.io/crates/tauri), [egui](https://crates.io/crates/egui)
- Bindings:
  - nanobind 3.1.0 (2026-09-18) — [PyPI nanobind](https://pypi.org/project/nanobind/)
  - pybind11 3.1.0 (2026-08-06, BSD-3-Clause) — [PyPI pybind11](https://pypi.org/project/pybind11/)
  - PyO3 0.30.1 (2026-10-14; about 333M downloads) — [crates.io pyo3](https://crates.io/crates/pyo3)
  - maturin 1.16.0 (2026-10-29, MIT OR Apache-2.0) — [PyPI maturin](https://pypi.org/project/maturin/)
  - juliacall 0.9.37 (2026-10-19), with matching PythonCall.jl 0.9.37 — [PyPI juliacall](https://pypi.org/project/juliacall/); [registry PythonCall](https://raw.githubusercontent.com/JuliaRegistries/General/master/P/PythonCall/Versions.toml)
  - pythonnet 3.2.1 (2026-10-08, MIT; also on NuGet) — [PyPI pythonnet](https://pypi.org/project/pythonnet/); [NuGet pythonnet](https://www.nuget.org/packages/pythonnet)
- Codon: the repository LICENSE is Apache 2.0 — [Codon LICENSE](https://raw.githubusercontent.com/exaloop/codon/develop/LICENSE). [V] Exaloop's blog says "Codon is now fully open source under the Apache-2.0 license". It adds that Codon "now ships with a new, native NumPy implementation that … works with Codon's multithreading and GPU backends … attains 2.4x average (geo mean) and up to 900x speedups" — [Exaloop "Codon 2025"](https://www.exaloop.io/blog/codon-2025). [S] The previous licence was the Business Source License (secondary coverage). The README claims "Typical speedups over vanilla Python are on the order of 10-100x", "native multithreading … (no GIL!), GPU" and "Full interoperability with Python's ecosystem" — [Codon README](https://raw.githubusercontent.com/exaloop/codon/develop/README.md). `codon-jit` 0.5.8 was uploaded on 2026-11-23 — [PyPI codon-jit](https://pypi.org/project/codon-jit/). Note that the PyPI name `codon` is an unrelated 2016 package — [PyPI codon](https://pypi.org/project/codon/)
- Excel:
  - xlwings 0.37.17 (2026-12-09, BSD 3-clause) — [PyPI xlwings](https://pypi.org/project/xlwings/)
  - PyXLL 5.13.3 (2026-11-30, proprietary) — [PyPI pyxll](https://pypi.org/project/pyxll/)
  - XLSX.jl 0.13.5 for file I/O — [registry XLSX](https://raw.githubusercontent.com/JuliaRegistries/General/master/X/XLSX/Versions.toml)
  - ORE ships Excel and LibreOffice launchers — [ORE README](https://raw.githubusercontent.com/OpenSourceRisk/Engine/master/README.md)
- Mojo (comparison point): PyPI `mojo` 1.2.0 was uploaded on 2026-10-22 under "LicenseRef-MAX-Platform-Software-License", which is not OSI open source — [PyPI mojo](https://pypi.org/project/mojo/)

### Inferences
- What each engine must expose to a Python dashboard:
  - C/C++: an extension module (nanobind/pybind11) or a C ABI shared library (ctypes/cffi), returning Arrow buffers. Ships as one wheel with no extra runtime.
  - Rust: a PyO3/maturin wheel. This is the smoothest packaging story (abi3 wheels, cross-compilation).
  - Julia: juliacall embeds libjulia in the Python process. It pays Julia startup and JIT latency (reduced with PackageCompiler sysimages or Julia 1.12 `juliac`; background knowledge) and needs a managed Julia depot at deploy time.
  - .NET: pythonnet loads the CLR or CoreCLR in-process. Alternatively, a separate ASP.NET service (HTTP/gRPC/Arrow Flight) gives looser coupling.
  - Codon: compile to a Python extension or shared library, or use `@codon.jit` from CPython. Interop back to CPython objects goes through the CPython runtime.
- Out-of-process services (HTTP, or Arrow Flight with Arrow IPC streams) suit every candidate and isolate crashes, which matters for C/C++. The cost is serialisation, which Arrow IPC largely avoids, plus another deployable component.
- Excel for every candidate is most practical through Python (xlwings/PyXLL) calling the engine. .NET is the exception: Excel-DNA gives native C# UDFs and is the strongest direct Excel story (background knowledge; the NuGet query for Excel-DNA failed on a BOM parsing error, so its version was not verified). C++ can build XLLs through the Excel C API.

### Gaps
- The versions and performance of Blazor/.NET 10 and Excel-DNA were not verified.
- Codon GPU support is described only in its README; no independent verification.
- No measured benchmarks of juliacall or pythonnet call overhead were collected.

## B1. Published benchmarks of LLM coding performance by language

### Takeaway
On function-level benchmarks with 2023–2024 models, the gap is driven by training-data volume. Julia trailed Java and Python by 10.9 and 20.8 points on average on MultiPL-E across six models (2025 study).

On repository-level agentic tasks, the original SWE-bench Multilingual baseline (Claude 3.7 Sonnet + SWE-agent) resolved Rust best at 58.1% and C/C++ worst at 28.6%. That suite has no C# and no Julia.

The strongest 2026 evidence for Julia is Longtail-SWE (Nov 2026). On 27 Julia repository tasks, frontier agents score 86.4% (Opus 5.5), 93.8% (GPT 6.1 Sol) and 85.2% (GPT 5.6 Sol). That is at or above their overall averages across 13 underrepresented languages. With 2026 frontier models, Julia is therefore not a material handicap for agentic issue resolution. Weaker or open models still show large drops.

Frontier vendors report only aggregate SWE-bench Multilingual scores, now about 90–94% for Anthropic's Claude 5.5-generation models. No per-language split was found. No benchmark covers Codon.

### Cited Findings
- [V] SWE-bench Multilingual: "300 tasks across 42 repositories and 9 popular programming languages: C, C++, Go, Java, JavaScript, TypeScript, PHP, Ruby and Rust". C# and Julia are not included. The baseline was SWE-agent + Claude 3.7 Sonnet with a $2.50 cost limit, which resolved 42.67% (128/300). Resolution rate by language — [swebench.com Multilingual](https://www.swebench.com/multilingual.html):

  | Language | Resolution rate | Resolved |
  |---|---|---|
  | Rust | 58.14% | 25/43 |
  | Java | 53.49% | 23/43 |
  | PHP | 48.84% | — |
  | Ruby | 43.18% | — |
  | JS/TS | 34.88% | — |
  | Go | 30.95% | — |
  | C/C++ | 28.57% | 12/42 |

  The author notes that Rust tasks modify more lines on average yet had the highest rate, and "it's hard to say what factors are most important … language and difficulty are both relevant".
- [V] (aggregator of self-reported results) 2026 aggregate SWE-bench Multilingual scores, from [Benchmark Registry SWE-bench Multilingual](https://benchmarkregistry.org/benchmarks/swe-bench/multilingual):
  - Claude Opus 5.5 (max): 93.9%, from its system card, reported 22 Sep 2026
  - Claude Sonnet 5.5 (max): 90.3%
  - Claude Opus 5 (max): 89.5%, system card, 24 Jul 2026
  - Claude Fable 5.1 (max): 89.1%
  - Claude Haiku 5.5 (max): 83.7%
  - Grok 4.5 (high): 78.0%
  
  None of these is broken down by language. Treat them as vendor self-reports. No OpenAI or Google entries were extracted.
- [S] The Mercor leaderboard describes 298 issues, a minor discrepancy with 300 — [Mercor SWE-bench Multilingual leaderboard](https://www.mercor.com/apex/oss-benchmarks/oss-swe-bench-multilingual-leaderboard/)
- [V] Longtail-SWE (arXiv 2611.10304, submitted 6 Nov 2026) has 202 issue-resolution tasks across 13 underrepresented languages, Julia included (27 tasks from 22 repositories; 21 hard, 6 medium). Results are pass@1 averaged over three attempts — [arXiv 2611.10304](https://arxiv.org/abs/2611.10304):

  | Configuration | Julia | Overall |
  |---|---|---|
  | Opus 5.5 (high) | 86.4 | 81.5 |
  | GPT 6.1 Sol (high) | 93.8 | 78.4 |
  | GPT 5.6 Sol (high) | 85.2 | 75.7 |
  | GPT 5.6 Luna (xhigh) | 77.8 | 71.5 |
  | Kimi K3 (max) | 76.5 | 63.7 |
  | DeepSeek V4 Flash (high) | 58.0 | 56.1 |
  | GLM-5.3-Flash (max) | 59.3 | 48.2 |
  | Qwen 3.8 27B (xhigh) | 38.3 | 42.7 |
  | Qwen 3.6 27B (thinking) | 16.0 | 16.7 |

  "GPT 6.1 Sol leads on … Julia". F# (the .NET functional language) scores 66.7 for Opus 5.5 and 81.3 for GPT 5.6 Sol.
- [V] Aider polyglot: 225 of the "most difficult" Exercism exercises (from 697) in C++, Go, Java, JavaScript, Python and Rust — [Aider polyglot announcement](https://raw.githubusercontent.com/Aider-AI/aider/main/aider/website/_posts/2024-12-21-polyglot.md). [V] The leaderboard data has 69 entries. The latest is dated 2025-10-03, and the top is gpt-5 (high) at 88.0% (2025-08-23). There are no per-language fields — [Aider polyglot_leaderboard.yml](https://raw.githubusercontent.com/Aider-AI/aider/main/aider/website/_data/polyglot_leaderboard.yml). This benchmark is saturated, has not been updated for 2026, and has no C#, C or Julia.
- [V] Multi-SWE-bench (ByteDance) covers Java, TypeScript, JavaScript, Go, Rust, C and C++, with 1,632 instances annotated by 68 experts — [arXiv 2504.02605](https://arxiv.org/abs/2504.02605). [S] It reports that high-level general-purpose languages outperform systems and low-level languages, using older models (GPT-4o, o1, Claude 3.5/3.7) — [NeurIPS paper](https://proceedings.neurips.cc/paper_files/paper/2025/file/5afa9cb1e917b898ad418216dc726fbd-Paper-Datasets_and_Benchmarks_Track.pdf)
- [V] "Enhancing Code Generation for Low-Resource Languages: No Silver Bullet" (Giagnorio, Martin-Lopez and Bavota, 31 Jan 2025) is the source of the following figures. It used six LLMs (DeepSeek Coder 1B/7B/33B, Code Llama 7B/13B, Copilot) on 157 MultiPL-E problems — [arXiv 2501.19085](https://arxiv.org/abs/2501.19085):
  - "pass@1 for Java and Python ranges between 30.6% and 74.9%".
  - "the average performance gap between Java/Python and each of the low-resource languages is 10.9%/20.8% for Julia, 3.6%/13.5% for Lua, 24.3%/34.2% for R and 28.7%/38.6% for Racket".
  - The Python-vs-Julia odds ratio falls from 19.34 (DeepSeek 1B) to 1.70 (Copilot). So the gap shrinks sharply with model capability.
  
  The improvement experiments used R and Racket only, not Julia. Fine-tuning was best for small models, in-context learning was increasingly effective for larger ones, and fine-tuning very large models can hurt. My earlier wording on this paper (the Julia range of 19.2–61.4% and "inconsistent gains") came from a search extract. The 19.2–61.4% Julia range was not re-located in the full text, so treat it as [S].
- [S] The original MultiPL-E found reliable pass@1 differences between every language and Python, Julia included (Codex-era) — [arXiv 2208.08227](https://arxiv.org/abs/2208.08227). [S] MultiPL-T fine-tuning gave Julia a 67% relative gain for a 15B model — [arXiv 2308.09895](https://arxiv.org/abs/2308.09895)
- [V] McEval (ICLR 2025): "40 programming languages … 16K test samples" covering completion, understanding and generation. It notes "a difficult journey between open-source models and closed-source LLMs … in numerous languages" — [arXiv 2406.07436](https://arxiv.org/abs/2406.07436). [S] Its languages include C#, Julia and Rust. Per-language numbers were not extracted.
- [V] HPC kernels (Godoy et al., ORNL, P2S2 2023) used Copilot/Codex (April 2023) on AXPY, GEMV, GEMM, SpMV, Jacobi and CG, across C++ (OpenMP, OpenACC, Kokkos, SYCL, CUDA, HIP), Fortran, Python (numba, cuPy, pyCUDA) and Julia. Findings: "OpenMP and CUDA score really high, whereas HIP is still lacking", and "Julia prompts perform acceptably well for its mature programming models" — [arXiv 2306.15121](https://arxiv.org/abs/2306.15121). [S] A Llama-2 follow-up covered 144 kernels across C++, Fortran, Python and Julia — [OSTI 2474767](https://www.osti.gov/biblio/2474767)

### Inferences
- The evidence shows a resource gap that closes with model capability. With 2023–2024 models, Julia trailed Python by about 21 points at function level. With 2026 frontier models on hard repository tasks, Julia (Longtail-SWE) scores at or above those models' averages. SWE-bench Multilingual scores now near 90–94% suggest high-resource languages (C, C++, Rust, Java and others) are near ceiling for frontier models.
- The language penalty is now concentrated in weaker or cheaper models: Qwen 27B-class models get 16–38% on Julia. This matters if the platform plans to use small or local models for agents.
- Among the candidates, published repository-level per-language data exists for Rust and C/C++ (SWE-bench Multilingual; old model) and for Julia (Longtail-SWE; 2026 models). None was found for C# (F# appears in Longtail-SWE as a related .NET data point), and none exists for Codon or Mojo. In the 2025 SWE-bench baseline, C/C++ was the weakest language.
- Rough expected proficiency for AI agents on this platform in 2026, with frontier models: Python ≈ Rust ≈ C# ≈ C++ ≈ Julia, all high, with C/C++ showing the most failures on repository tasks in the older baseline. Codon is uncertain: its Python-like syntax helps, but its semantic differences from CPython are not in benchmarks or, likely, in much training data. This is an inference, partly from older-model data.

### Gaps
- No frontier-vendor model card with per-language SWE-bench Multilingual results was found. SWE-bench Multilingual per-language rates exist only for the 2025 Claude 3.7 Sonnet baseline.
- No repository-level C# benchmark results were found. Multi-SWE-bench, SWE-bench Multilingual and Aider polyglot all exclude C#.
- No HumanEval-X, CRUXEval-X or CUDA-specific 2026 results were collected. No benchmark covers Codon.
- Longtail-SWE's Julia subset is small (27 tasks), so the standard error per language is large.

## B2. Agent effectiveness factors (typing and compiler feedback, memory safety, API drift, HPC/GPU)

### Takeaway
Compiler and test feedback loops are the largest lever. In C-to-Rust translation, feedback loops outweigh model choice and shrink the differences between models. On repository-level Rust, post-generation compiler feedback cuts compile-error rates from 65.9% to 20.7%, and on-the-fly feedback cuts them to 13.1%. Rust's strictness makes generation harder, and models do reach for `unsafe` or `Box::leak` to silence the borrow checker, so policy checks are needed. Formal verification finds at least 62% of LLM-written C programs vulnerable, although a 2026 large-scale comparison finds LLM C has fewer high-severity memory-safety findings than human C. Fast-evolving APIs remain a measured failure mode even when updated documentation is supplied.

### Cited Findings
- [V] C-to-Rust translation (Weiss et al., Bosch, Dec 2025): "LLM selection has an influence on performance (up to 9% points difference), but feedback loops have an even bigger effect. Especially the first feedback loop has a high impact". "Without feedback loops LLM selection has a large effect … when the translation system uses feedback loops the differences across models diminish" — [arXiv 2512.02567](https://arxiv.org/abs/2512.02567)
- [V] Generative Compilation (Mündler-Sasahara, Venev, Song, Vechev and He; 15 Jul 2026), on repository-level Rust tasks:
  - "LLM produces non-compilable outputs in up to 90.0% of cases".
  - "Post-generation compiler feedback (PC) reduces the average compiler error rate from 65.9% to 20.7% … adding on-the-fly feedback with GC reduces the error rate further to 13.1%".
  - GC was better than PC in 13 of 14 model-dataset configurations (one tie), significantly so in 9.
  - The abstract: "Languages with rich static semantics, such as Rust, provide stronger guarantees for AI-generated code, but their strictness makes generation more difficult."
  
  Sources: [arXiv 2607.13921](https://arxiv.org/abs/2607.13921); [ICML 2026 listing](https://icml.cc/virtual/2026/82791)
- [V] AdaTrans (30 Jun 2026): "When the borrow checker rejects generated code, LLMs frequently resort to unsafe blocks or raw pointers to suppress compiler errors", and "models resort to wrapping code in unsafe blocks or calling Box::leak … introduce latent memory leaks". With error-adaptive repair, AdaTrans reached a 95.51% compile pass rate, an 81.09% solve rate and a 1.19% unsafe-file rate on 104 problems — [arXiv 2606.31706](https://arxiv.org/abs/2606.31706)
- [V] FormAI-v2 (Tihanyi et al., EMSE): the original FormAI had 112,000 GPT-3.5 C programs, "over 51.24% identified as vulnerable". FormAI-v2 has 331,000 compilable C programs from nine LLMs, checked with the ESBMC bounded model checker: "at least 62.07% of the generated programs are vulnerable … differences between the models are minor" — [arXiv 2404.18353](https://arxiv.org/abs/2404.18353)
- [V] Human vs AI code (Improta, Liguori and Cotroneo; Sep 2026) compared 787,562 function pairs in Python, Java and C. "Security is language-dependent, with LLMs producing more, and more severe, findings in Python and Java but fewer high-severity memory-safety findings than humans in C". Human C: "CWE-120 (Classic Buffer Overflow) accounts for 29,164 of the 58,061 human issues (50.2%)" — [arXiv 2609.12708](https://arxiv.org/abs/2609.12708). [S] The authors also state that the memory-safety reduction does not make C code safer overall.
- [V] WildCode Revisited, on real ChatGPT-generated code: "LLM-generated code is frequently insufficient in terms of security" — [arXiv 2512.04259](https://arxiv.org/abs/2512.04259). [S] 14.85% of C/C++ programs contain at least one violation when counting six risky functions (figure not located in the abstract). [S] Also [LLM-CSEC arXiv 2511.18966](https://arxiv.org/html/2511.18966v1)
- [V] Deprecated APIs (Wang et al., ICSE'25): seven LLMs, 145 API mappings from eight Python libraries, 28,125 completion prompts. Root causes are analysed, and two fixes are proposed (REPLACEAPI, INSERTPROMPT) — [arXiv 2406.09834](https://arxiv.org/abs/2406.09834)
- [V] Evolving APIs (Ashik et al., Apr 2026): 270 real updates from eight Python libraries, 11 models. "Without comprehensive documentation … averaging only 42.55% of generated code examples are executable in the target environment". Structured documentation and larger models "do not fully resolve executability issues with a low 66.36% executable rate", and self-reflection adds about 11% — [arXiv 2604.09515](https://arxiv.org/abs/2604.09515). [S] GitChameleon 2.0 reports 48–51% on version-conditioned generation (cited within that paper).
- [V] Library hallucinations (Twist et al., EMNLP 2026): "one-character misspellings trigger hallucinations in up to 26% of tasks; fabricated library names are accepted in up to 99%; and time-based prompts induce hallucinations in up to 85%" — [arXiv 2509.22202](https://arxiv.org/abs/2509.22202)
- [V] HPC: OpenMP and CUDA were generated well and HIP lagged, consistent with the maturity of each programming model (Codex, 2023) — [arXiv 2306.15121](https://arxiv.org/abs/2306.15121)

### Inferences
- For an AI-written engine, these properties matter most, in order:
  1. A fast, deterministic compile/test loop with actionable diagnostics. Rust, C# and C++ provide this; for C++, sanitizers must be wired into the tests.
  2. Memory safety by default, or mandatory automated detection. Rust and C# have it by construction, with a lint or CI ban on `unsafe` or `Box::leak` in Rust. C/C++ needs ASan, UBSan and static analysis in CI.
  3. API stability, or pinned versions plus documentation in context. Julia packages churn (for example Enzyme.jl 0.13.x at patch 221), QuantLib deprecations cycle every five releases, and Mojo is pre-1.0 or just reaching 1.0. Supplying documentation only partly fixes stale-API use.
  4. Reproducible builds with lockfiles: Cargo.lock, NuGet lock, Julia Manifest.toml, uv.lock. C++ dependency management is fragmented (CMake, Conan, vcpkg) [U].
- Julia's dynamic typing moves many errors to run time (method errors, type instabilities). Agents therefore need strong tests and static checks such as JET.jl [U]. Even so, 2026 frontier agents resolve Julia repository tasks at high rates (B1).
- Making Rust stricter does not hurt frontier agents. Rust had the highest SWE-bench Multilingual resolution in the 2025 baseline, and feedback loops convert strictness into correctness.

### Gaps
- No controlled study isolating static versus dynamic typing for agent success (holding training-data volume constant) was found.
- No study measuring deprecated-API hallucination in Julia, Mojo or Codon specifically was found.
- No 2025–2026 frontier-model study of LLM-generated HPC/GPU kernel correctness comparing Julia and C++ was found. The Godoy et al. results are from the Codex and Llama-2 era.

## B3. Tooling support for agents per language, and the practical implication

### Takeaway
Modular is the only language vendor found publishing official agent skills plus a documentation MCP server, in this case for Mojo. Julia has several community MCP servers that give agents a persistent REPL, which matters because of JIT latency. Rust, C#, C++ and Python rely on standard language servers, formatters, linters and lockfile package managers that general agents already handle. Rust's Enzyme-based AD is distributed as a rustup component. For a platform where a generator emits model code and agents write the runtime, the deciding properties are:
- strict compile-time checking with feedback loops
- memory safety
- pinned, reproducible dependencies
- stable APIs or documentation in context
- cheap Python interop

### Cited Findings
- [V] Modular's official agent skills install with `npx skills add modular/skills`, or a specific skill such as `--skill mojo-syntax`. A Mojo docs MCP server at `https://mojo-mcp.modular.com/mcp/` "indexes both the stable and nightly documentation". The FAQ addresses whether skills are always up to date with the latest Mojo — [Modular AI skills docs](https://docs.modular.com/mojo/tools/skills); [Modular coding assistants](https://docs.modular.com/coding-assistants/). [S] There is a skills repo announcement, and Modular says skills lag language changes — [Modular forum](https://forum.modular.com/t/introducing-the-modular-ai-skills-repo-private-preview/2800). [S] A Modular site banner read "Qualcomm to Acquire Modular"; details are not verified — [Modular blog](https://www.modular.com/blog/how-i-built-a-pure-mojo-app-and-10-libraries-with-ai-agents)
- [S] Julia community MCP servers:
  - julia-mcp (persistent Julia sessions; written in Python) — [Julia Discourse: julia-mcp](https://discourse.julialang.org/t/ann-julia-mcp-persistent-julia-sessions-for-ai-assistants/135386)
  - Kaimon.jl (execution, debugging, profiling, testing for agents) — [Julia Discourse: Kaimon.jl](https://discourse.julialang.org/t/ann-kaimon-jl-opening-the-gate-between-ai-agents-and-julia/135880)
  - MCPRepl.jl — [Julia Discourse: MCPRepl.jl](https://discourse.julialang.org/t/ann-mcprepl-jl-share-your-repl-with-your-ai-agent/130536)
  
  A best-practices thread also exists — [Julia Discourse](https://discourse.julialang.org/t/best-practices-for-using-coding-agents-with-julia/136829)
- [V] Rust: `rustup +nightly component add enzyme` — [rustc-dev-guide](https://rustc-dev-guide.rust-lang.org/autodiff/installation.html). Python/Rust packaging uses maturin 1.16.0 — [PyPI maturin](https://pypi.org/project/maturin/)

### Inferences
- Agent-tooling ranking [U] (standard tools combined with the cited compiler-feedback evidence; not directly measured):
  - **Rust** (cargo, clippy, rustfmt, rust-analyzer, Cargo.lock, Miri; compiler as oracle) ≈ **C#/.NET** (dotnet CLI, Roslyn analyzers, nullable reference types, NuGet lock).
  - Then **Python** (uv, ruff, pyright/mypy, pytest).
  - Then **C++** (clangd, clang-tidy, sanitizers; fragmented builds; undefined behaviour not caught at compile time).
  - Then **Julia** (LanguageServer.jl, JET.jl, Pkg/Manifest; runtime type errors and JIT latency, mitigated by community MCP REPL servers).
  - Then **Codon** (small ecosystem, partial CPython compatibility, no agent guidance or benchmark found).
- Implication: the language whose compiler rejects most generator or agent mistakes gives the most reliable AI-maintained runtime. Rust and C# lead on that axis, C++ is acceptable with mandatory sanitizers, and Julia needs strong test and type-stability gates. Library reach (QuantLib, solvers, AD) can be borrowed through Python or C ABIs, so the quality of the binding layer matters as much as native libraries.

### Gaps
- I found no official MCP servers or agent guidance from the Rust project, Microsoft/.NET, the Julia language organisation or Exaloop/Codon.
- No quantitative study of agent productivity per language with tooling held constant was found.

# Part C. General-purpose platform extensions around the engine (high weight)

Status: this part was written by a research worker that the owner stopped before a final verification round. Versions and dates were read from the package registries; statements marked [U] are background knowledge and were not checked against a source.

Method for Part C (11 Dec 2026):
- **Versions and dates** come from registry APIs: PyPI JSON, crates.io API, and the NuGet v3 registration API (latest stable listed version, with publish date).
- **Julia** versions come from `JuliaRegistries/General` `Versions.toml`. Julia has no dates, so maintenance is judged by version only.
- **C++** versions come from the vcpkg port manifests (`microsoft/vcpkg/ports/<name>/vcpkg.json`) and the conda-forge package API, which does give dates. GitHub release pages were not reachable (the session's GitHub access is limited to repository-scoped API calls), so C++ projects have no release dates except through conda-forge.

All registry-derived facts are [V]. Source URL patterns:
- `https://pypi.org/project/<name>/`
- `https://crates.io/crates/<name>`
- `https://www.nuget.org/packages/<name>`
- `https://raw.githubusercontent.com/JuliaRegistries/General/master/<L>/<Name>/Versions.toml`
- `https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/<name>/vcpkg.json`
- `https://anaconda.org/conda-forge/<name>`

Each table row links its registry page. Unless stated otherwise, the licences in the tables are the licence fields recorded in the registries.

Runtime baselines on 11 Dec 2026, all [V]:
- .NET 11.0.1 (STS) and .NET 10.0.16 (LTS), both released 2026-12-08, both with end of support 2028-11-14. .NET 8 and 9 reached end of life on 2026-11-10 — [.NET releases-index.json](https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/releases-index.json)
- Julia 1.13.5 is the latest stable — [julialang versions.json](https://julialang-s3.julialang.org/bin/versions.json)
- Rust 1.100.1, released 2026-11-25 — [Rust stable channel manifest](https://static.rust-lang.org/dist/channel-rust-stable.toml)
- Python 3.15.3, released 2026-12-08 (3.15.0 came out on 2026-10-09) — [endoflife.date Python API](https://endoflife.date/api/python.json)
- Codon: `codon-jit` 0.5.8, released 2026-11-23, following 0.5.5 to 0.5.7 in Oct–Nov 2026, so it is actively released — [PyPI codon-jit](https://pypi.org/project/codon-jit/)

## C1. Data processing: dataframe and columnar engines, file formats, out-of-core, performance, zero-copy

### Takeaway
Two of the three fastest open single-node analytical engines are written in the candidate languages: DuckDB in C++ and DataFusion and Polars in Rust. Each is first-class from C++ or Rust natively and from Python through bindings.

Julia has a credible native stack (DataFrames.jl 1.8.3, CSV.jl, Arrow.jl, DuckDB.jl 2.0.1). It is slower than DuckDB, DataFusion and Polars on the DuckDB Labs benchmark, and its Parquet support is community-maintained.

.NET's native dataframe (Microsoft.Data.Analysis) is still pre-1.0 and its Apache.Arrow lags. In practice .NET uses DuckDB.NET or ParquetSharp, which wrap native C++.

Codon has no dataframe or Arrow library of its own and reaches pandas or Polars only through an embedded CPython interpreter.

Python has the widest front end (pandas 3.1, Polars 2.2, DuckDB 2.0, pyarrow 26, DataFusion 55), but every fast engine behind it is C++ or Rust.

### Cited Findings
**Python (control plane)** [V]:

| Package | Version | Date | Licence | Notes |
|---|---|---|---|---|
| [pandas](https://pypi.org/project/pandas/) | 3.1.2 | 2026-11-30 | BSD-3-Clause | |
| [polars](https://pypi.org/project/polars/) | 2.2.0 | 2026-11-24 | MIT (crate licence) | |
| [duckdb](https://pypi.org/project/duckdb/) | 2.0.1 | 2026-11-20 | MIT | |
| [pyarrow](https://pypi.org/project/pyarrow/) | 26.0.1 | 2026-11-03 | Apache-2.0 | Includes Arrow compute/Acero |
| [datafusion](https://pypi.org/project/datafusion/) | 55.0.0 | 2026-10-12 | Apache | |
| [dask](https://pypi.org/project/dask/) | 2026.11.0 | 2026-11-23 | BSD-3-Clause | |
| [xlsxwriter](https://pypi.org/project/xlsxwriter/) | 3.3.5 | 2026-11-29 | BSD-2-Clause | |
| [openpyxl](https://pypi.org/project/openpyxl/) | 3.1.5 | **2024-06-28** | MIT | No release for about 2.5 years |
| [fastexcel](https://pypi.org/project/fastexcel/) | 0.22.0 | 2026-12-03 | MIT | "A fast excel file reader for Python, written in Rust" |
| [connectorx](https://pypi.org/project/connectorx/) | 0.4.6 | 2026-09-17 | MIT | |
| [pandera](https://pypi.org/project/pandera/) | 0.36.0 | 2026-11-10 | MIT | Dataframe validation |

**Rust (native)** [V]:

| Crate | Version | Date | Licence | Downloads |
|---|---|---|---|---|
| [datafusion](https://crates.io/crates/datafusion) | 56.0.0 | 2026-11-24 | Apache-2.0 | ~36.4M |
| [polars](https://crates.io/crates/polars) | 0.55.2 | 2026-08-06 | MIT | ~18.9M |
| [arrow](https://crates.io/crates/arrow) | 60.2.0 | 2026-11-21 | Apache-2.0 | ~111.6M |
| [parquet](https://crates.io/crates/parquet) | 60.2.0 | 2026-11-21 | Apache-2.0 | ~105.9M |
| [duckdb](https://crates.io/crates/duckdb) (duckdb-rs) | 1.20001.0 | 2026-11-20 | MIT | |
| [lance](https://crates.io/crates/lance) | 15.0.0 | 2026-11-30 | Apache-2.0 | |
| [calamine](https://crates.io/crates/calamine) (Excel read) | 0.40.0 | 2026-12-07 | MIT | ~22.9M |
| [rust_xlsxwriter](https://crates.io/crates/rust_xlsxwriter) | 0.105.0 | 2026-11-29 | MIT OR Apache-2.0 | |
| [umya-spreadsheet](https://crates.io/crates/umya-spreadsheet) | 3.1.1 | 2026-10-12 | MIT | |
| [rayon](https://crates.io/crates/rayon) | 1.12.0 | 2026-04-14 | MIT OR Apache-2.0 | |

The Polars Rust crate is still 0.x and was last released in Aug 2026, while the Python package is at 2.x. The Rust API is not the project's primary stable surface (inference from the versions).

**C++ (native)** [V]:
- Arrow C++ (compute/Acero, Parquet, CSV): vcpkg `arrow` 26.0.1, Apache-2.0 — [vcpkg arrow](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/arrow/vcpkg.json). conda-forge `libarrow` 26.0.1 uploaded 2026-12-07 — [conda-forge libarrow](https://anaconda.org/conda-forge/libarrow)
- DuckDB C/C++: conda-forge `duckdb` 2.0.1, 2026-11-20, MIT — [conda-forge duckdb](https://anaconda.org/conda-forge/duckdb). vcpkg still has 1.5.6, so it lags — [vcpkg duckdb](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/duckdb/vcpkg.json)
- Excel: OpenXLSX 0.5.1 (BSD-3) and xlnt 1.7.0 (MIT) — [vcpkg openxlsx](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/openxlsx/vcpkg.json); [vcpkg xlnt](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/xlnt/vcpkg.json)
- Parallelism: Taskflow 4.1.0 (MIT) — [vcpkg taskflow](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/taskflow/vcpkg.json)

**Julia (native)** [V]:
- DataFrames 1.8.3, CSV 1.3.0, Arrow 2.8.1 (repository apache/arrow-julia), DuckDB 2.0.1 (repository duckdb/DuckDB.jl), Tables 1.14.0, DataFramesMeta 0.15.7, TidierData 0.17.2, XLSX 0.13.5 — [General registry](https://github.com/JuliaRegistries/General) (e.g. [DataFrames](https://raw.githubusercontent.com/JuliaRegistries/General/master/D/DataFrames/Versions.toml), [DuckDB](https://raw.githubusercontent.com/JuliaRegistries/General/master/D/DuckDB/Versions.toml))
- Parquet: Parquet2.jl 0.2.37 (hosted on GitLab, single maintainer: ExpandingMan) and Parquet.jl 0.8.6 (JuliaIO) — [Parquet2](https://raw.githubusercontent.com/JuliaRegistries/General/master/P/Parquet2/Versions.toml); [Parquet](https://raw.githubusercontent.com/JuliaRegistries/General/master/P/Parquet/Versions.toml). Both are pre-1.0. The practical route is DuckDB.jl's Parquet reader (inference).

**.NET (native or wrapped)** [V]:
- [Microsoft.Data.Analysis](https://www.nuget.org/packages/Microsoft.Data.Analysis) 0.24.0, 2026-11-11, MIT, author Microsoft. Still 0.x.
- [Apache.Arrow](https://www.nuget.org/packages/Apache.Arrow) 23.0.0, 2026-05-06, three major versions behind Arrow C++ 26.
- [ParquetSharp](https://www.nuget.org/packages/ParquetSharp) 26.0.0, 2026-12-04, Apache-2.0. A wrapper over Arrow C++ Parquet [U], tracking Arrow 26.
- [Parquet.Net](https://www.nuget.org/packages/Parquet.Net) 6.1.0, 2026-08-11, MIT. Pure .NET.
- [DuckDB.NET.Data.Full](https://www.nuget.org/packages/DuckDB.NET.Data.Full) 1.5.6.1 stable, 2026-10-15, with 2.0.1-preview.
- [CsvHelper](https://www.nuget.org/packages/CsvHelper) 34.1.0, 2026-11-19.
- [Sylvan.Data.Csv](https://www.nuget.org/packages/Sylvan.Data.Csv) 1.4.4.
- [DocumentFormat.OpenXml](https://www.nuget.org/packages/DocumentFormat.OpenXml) 3.5.1 (MIT), [ClosedXML](https://www.nuget.org/packages/ClosedXML) 0.105.1 (MIT), [MiniExcel](https://www.nuget.org/packages/MiniExcel) 2.0.1 (Apache-2.0), [EPPlus](https://www.nuget.org/packages/EPPlus) 8.7.3 (custom licence URL; commercial-licence model [U]).
- [Microsoft.Spark](https://www.nuget.org/packages/Microsoft.Spark) 2.4.0, 2026-10-13.

**Codon** [V]: "There are two ways to call Python from Codon: `from python import` … and `@python` … These features run code in an embedded CPython interpreter; they do not compile the imported Python library into native Codon code" — [Codon docs: Python from Codon](https://docs.exaloop.io/integrations/python/python-from-codon/). From Python, `@codon.jit` "compiles the annotated function for the types of arguments supplied by the caller, converting supported Python values to native Codon representations". NumPy array modifications are visible in the host — [Codon docs: Codon from Python](https://docs.exaloop.io/integrations/python/codon-from-python/). Native NumPy works with Codon's multithreading and GPU backends — [Exaloop blog](https://www.exaloop.io/blog/codon-2025)

**Published performance: DuckDB Labs db-benchmark** [V] (report generated 2026-11-25 15:57 PST; the run "took around 70.9 hours") — [db-benchmark](https://duckdblabs.github.io/db-benchmark/). From its raw [time.csv](https://duckdblabs.github.io/db-benchmark/time.csv) I computed the sum of first-run times over the 10 basic groupby questions on the 1e9-row dataset (`G1_1e9_1e2_0_0`, about 50 GB) on c6id.metal. This is my own aggregation. It uses the latest recorded result per question, and each solution's version is the one last benchmarked, not necessarily current.

| Solution | Version | Seconds |
|---|---|---|
| DuckDB | 2.0.1 | 30.5 |
| ClickHouse | 26.11 | 47.9 |
| DataFusion | 55.0.0 | 52.9 |
| chDB | 4.4.0 | 59.9 |
| Polars | 2.1.0 | 111.6 |
| Julia DataFrames.jl ("juliadf") | 1.8.2 | 294.1 |
| Julia "juliads" (InMemoryDatasets) | 0.7.24 | 292.1 |
| R data.table | 1.17.99 | 415.2 |
| Spark | 4.0.0 | 1000.1 (9 of 10 questions) |
| Dask | 2024.9.0 | 1369.9 (9 of 10) |
| pandas | 2.2.2 | 3172.5 |

For the join on 1e9 rows with all 5 questions completed: DuckDB 2.0.1 33.3 s, Polars 1.30.0 59.0 s, juliads 0.7.19 122.1 s, ClickHouse 1233.3 s. Other join entries completed only 1 question and are not comparable. On the smaller c6id.4xlarge machine, only DuckDB (348.4 s) and ClickHouse (320.0 s) completed the 50 GB groupby.

The benchmark notes that solutions that run out of memory use NVMe storage (marked with a `*`) — [db-benchmark](https://duckdblabs.github.io/db-benchmark/).

### Inferences
- **Out-of-core and streaming.** DuckDB, DataFusion and Polars (streaming engine) are the practical out-of-core engines. On db-benchmark only DuckDB and ClickHouse finished the 50 GB groupby on the 32-core machine (above). All three engines are C++ or Rust, embeddable natively in C++ or Rust and from Python, Julia (DuckDB.jl) and .NET (DuckDB.NET).
- **Zero-copy to a native engine.** Arrow C Data Interface: DuckDB, Polars, DataFusion and pyarrow all exchange Arrow natively [U for the specific APIs]. Rust and C++ engines can therefore hand results to Python dashboards zero-copy. Julia (Arrow.jl) and .NET (Apache.Arrow 23) can produce Arrow too, but through less-used paths.
- **Owner's point applied.** No candidate needs to write its own data layer. C++ and Rust are home to the engines themselves, Python and Julia have mature wrappers, .NET has adequate wrappers with lag, and Codon has none of its own.

### Gaps
- TPC-H and ClickBench numbers were not extracted. The ClickBench page was downloaded, but its results are rendered client-side.
- Julia's InMemoryDatasets ("juliads") current registry version and maintenance were not checked.

## C2. Database and storage connectivity

### Takeaway
Python and .NET have vendor-maintained drivers for every listed database and cloud warehouse:
- **Python:** Microsoft `mssql-python`, Oracle `oracledb`, Snowflake, Google BigQuery and Databricks connectors.
- **.NET:** Microsoft.Data.SqlClient, Oracle.ManagedDataAccess.Core, Snowflake.Data and Google.Cloud.BigQuery.V2.

Rust has excellent PostgreSQL support and ODBC, official AWS, Azure and GCP SDKs, delta-rs and iceberg-rust, and ADBC. Its SQL Server and Oracle drivers are community-maintained, and Oracle's has not been released since Jan 2025.

C++ relies on vendor C client libraries (libpq, OCI, ODBC), plus ADBC and official AWS, Azure and GCP C++ SDKs.

Julia has LibPQ, ODBC, SQLite, MySQL and DuckDB. Its cloud SDKs are community-maintained (JuliaCloud), and it has no Delta Lake or Iceberg package.

Codon has nothing native and goes through CPython.

### Cited Findings
**Python** [V]:

| Package | Version | Date | Licence | Backing |
|---|---|---|---|---|
| [sqlalchemy](https://pypi.org/project/sqlalchemy/) | 2.1.10 | 2026-12-04 | MIT | |
| [psycopg](https://pypi.org/project/psycopg/) | 3.3.10 | 2026-12-08 | LGPL-3.0-only | |
| [asyncpg](https://pypi.org/project/asyncpg/) | 0.32.0 | 2026-10-06 | | |
| [pyodbc](https://pypi.org/project/pyodbc/) | 5.5.0 | 2026-11-08 | | |
| [mssql-python](https://pypi.org/project/mssql-python/) | 1.19.0 | 2026-11-27 | | Author "Microsoft Corporation" |
| [oracledb](https://pypi.org/project/oracledb/) | 26.2.0 | 2026-11-24 | UPL-1.0 OR Apache-2.0 | Oracle author |
| [snowflake-connector-python](https://pypi.org/project/snowflake-connector-python/) | 5.3.0 | 2026-12-07 | | |
| [google-cloud-bigquery](https://pypi.org/project/google-cloud-bigquery/) | 3.47.2 | 2026-12-10 | | |
| [databricks-sql-connector](https://pypi.org/project/databricks-sql-connector/) | 4.11.0 | 2026-12-09 | | |
| [adbc-driver-manager](https://pypi.org/project/adbc-driver-manager/) / -postgresql | 1.13.0 | 2026-10-26 | | |
| adbc-driver-snowflake / [-bigquery](https://pypi.org/project/adbc-driver-bigquery/) | 1.11.0 | 2026-04-07 | | |
| [boto3](https://pypi.org/project/boto3/) | 1.44.23 | 2026-12-10 | | |
| [azure-storage-blob](https://pypi.org/project/azure-storage-blob/) | 12.31.1 | 2026-10-29 | | |
| [google-cloud-storage](https://pypi.org/project/google-cloud-storage/) | 3.18.1 | 2026-12-10 | | |
| [fsspec](https://pypi.org/project/fsspec/) / s3fs | 2026.9.0 | | | |
| [deltalake](https://pypi.org/project/deltalake/) | 1.7.0 | 2026-11-23 | | "based on delta-rs" (Rust) |
| [pyiceberg](https://pypi.org/project/pyiceberg/) | 0.12.0 | 2026-09-01 | | |
| [dlt](https://pypi.org/project/dlt/) | 1.33.0 | | | |

**Rust** [V]:

| Crate | Version | Date | Licence | Notes |
|---|---|---|---|---|
| [tokio-postgres](https://crates.io/crates/tokio-postgres) | 0.7.19 | 2026-12-03 | | |
| [sqlx](https://crates.io/crates/sqlx) | 0.9.1 | 2026-11-18 | | Async; Postgres, MySQL, SQLite |
| [diesel](https://crates.io/crates/diesel) | 2.4.1 | 2026-12-04 | | |
| [sea-orm](https://crates.io/crates/sea-orm) | 2.0.4 | 2026-09-27 | | |
| [tiberius](https://crates.io/crates/tiberius) (SQL Server) | 0.13.0 | 2026-09-25 | MIT/Apache-2.0 | Repo prisma/tiberius |
| [oracle](https://crates.io/crates/oracle) | 0.6.3 | **2025-01-02** | | Repo kubo/rust-oracle; no release for about 2 years |
| [odbc-api](https://crates.io/crates/odbc-api) | 30.1.0 | 2026-11-10 | | |
| [adbc_core](https://crates.io/crates/adbc_core) / adbc_driver_manager | 0.25.0 | 2026-10-26 | | |
| [connectorx](https://crates.io/crates/connectorx) | 0.4.6 | | | |
| [deadpool-postgres](https://crates.io/crates/deadpool-postgres) | 0.15.0 | 2026-12-02 | | Pooling |
| [bb8](https://crates.io/crates/bb8) | 0.9.1 | 2025-11-24 | | Pooling |
| [object_store](https://crates.io/crates/object_store) | 0.14.2 | 2026-09-15 | | Apache arrow-rs; S3, Azure, GCS |
| [aws-sdk-s3](https://crates.io/crates/aws-sdk-s3) | 1.165.0 | 2026-12-09 | | Repo awslabs/aws-sdk-rust |
| [azure_storage_blob](https://crates.io/crates/azure_storage_blob) | 1.1.0 | 2026-09-08 | | Repo azure/azure-sdk-for-rust; replaces the older `azure_storage_blobs` 0.21.0 of 2024-10-15 |
| [azure_identity](https://crates.io/crates/azure_identity) | 1.0.0 | 2026-05-12 | | |
| [google-cloud-storage](https://crates.io/crates/google-cloud-storage) | 1.22.0 | 2026-11-11 | | Repo googleapis/google-cloud-rust |
| [deltalake](https://crates.io/crates/deltalake) (delta-rs) | 1.1.2 | 2026-10-17 | | |
| [iceberg](https://crates.io/crates/iceberg) | 0.11.0 | 2026-11-03 | | apache/iceberg-rust |

**.NET** [V]:

| Package | Version | Date | Licence | Notes |
|---|---|---|---|---|
| [Npgsql](https://www.nuget.org/packages/Npgsql) | 11.0.0 | 2026-11-20 | PostgreSQL | |
| [Microsoft.Data.SqlClient](https://www.nuget.org/packages/Microsoft.Data.SqlClient) | 8.0.0 | 2026-11-26 | MIT | |
| [Oracle.ManagedDataAccess.Core](https://www.nuget.org/packages/Oracle.ManagedDataAccess.Core) | 23.26.401 | 2026-11-17 | | |
| [Snowflake.Data](https://www.nuget.org/packages/Snowflake.Data) | 6.6.0 | 2026-12-09 | Apache-2.0 | |
| [Google.Cloud.BigQuery.V2](https://www.nuget.org/packages/Google.Cloud.BigQuery.V2) | 3.12.0 | 2026-05-30 | | |
| [System.Data.Odbc](https://www.nuget.org/packages/System.Data.Odbc) | 11.0.1 | 2026-12-08 | | |
| [Apache.Arrow.Adbc](https://www.nuget.org/packages/Apache.Arrow.Adbc) | 1.0.0 | 2026-10-26 | | |
| [Microsoft.EntityFrameworkCore](https://www.nuget.org/packages/Microsoft.EntityFrameworkCore) | 11.0.1 | 2026-12-08 | | |
| [Npgsql.EntityFrameworkCore.PostgreSQL](https://www.nuget.org/packages/Npgsql.EntityFrameworkCore.PostgreSQL) | 11.0.0 | | | |
| [Dapper](https://www.nuget.org/packages/Dapper) | 2.1.100 | 2026-11-20 | | |
| [linq2db](https://www.nuget.org/packages/linq2db) | 6.6.0 | 2026-11-18 | | |
| [AWSSDK.S3](https://www.nuget.org/packages/AWSSDK.S3) | 4.1.4.3 | 2026-12-10 | | |
| [Azure.Storage.Blobs](https://www.nuget.org/packages/Azure.Storage.Blobs) | 12.30.2 | 2026-11-20 | | |
| [Azure.Identity](https://www.nuget.org/packages/Azure.Identity) | 1.21.0 | 2026-04-11 | | |
| [Google.Cloud.Storage.V1](https://www.nuget.org/packages/Google.Cloud.Storage.V1) | 5.1.0 | 2026-12-03 | | |
| [DeltaLake.Net](https://www.nuget.org/packages/DeltaLake.Net) | 0.33.4 | 2026-12-03 | MIT | Single community author "KyJah Keys"; pre-1.0 |

**C++** [V]:
- [libpq](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/libpq/vcpkg.json) 18.4 (PostgreSQL licence).
- libpqxx 8.0.2 (BSD-3; conda-forge upload 2026-11-20) — [conda-forge libpqxx](https://anaconda.org/conda-forge/libpqxx).
- [nanodbc](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/nanodbc/vcpkg.json) 3.0.8 (MIT).
- [SOCI](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/soci/vcpkg.json) 4.1.4 (BSL-1.0).
- [sqlpp11](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/sqlpp11/vcpkg.json) 0.66.
- ADBC driver manager 1.13.0 (conda-forge, 2026-12-07) — [conda-forge libadbc-driver-manager](https://anaconda.org/conda-forge/libadbc-driver-manager).
- aws-sdk-cpp 1.11.931 (conda-forge, 2026-12-10; vcpkg 1.11.940) — [conda-forge](https://anaconda.org/conda-forge/aws-sdk-cpp).
- [azure-storage-blobs-cpp](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/azure-storage-blobs-cpp/vcpkg.json) 12.19.1.
- [azure-identity-cpp](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/azure-identity-cpp/vcpkg.json) 1.13.3.
- google-cloud-cpp 3.14.0 (conda-forge, 2026-11-19; vcpkg lags at 2.37.0) — [conda-forge google-cloud-cpp](https://anaconda.org/conda-forge/google-cloud-cpp).

**Julia** [V]:
- LibPQ 1.18.0, ODBC 1.3.2, SQLite 1.11.0, MySQL 2.4.0, Redis 4.0.0 (JuliaDatabases).
- FunSQL 0.15.1 and SearchLight 2.13.0 (Genie's ORM).
- AWS 1.100.0, AWSS3 0.11.7, GoogleCloud 0.11.0 (all JuliaCloud), and Azure 0.5.0 (JuliaComputing).
- No `DeltaLake`, `Iceberg`, `ADBC` or `Kafka` package is registered in General.

Source: [General registry](https://github.com/JuliaRegistries/General), e.g. [LibPQ](https://raw.githubusercontent.com/JuliaRegistries/General/master/L/LibPQ/Versions.toml), [AWS](https://raw.githubusercontent.com/JuliaRegistries/General/master/A/AWS/Versions.toml).

**Vendor driver lists** [V]:
- Snowflake: drivers exist for Go, JDBC, .NET, Node.js, ODBC, PHP and Python. "Snowflake ODBC Driver 4.x, the Snowflake Connector for Python, and Snowflake JDBC Driver 5.x … are built on the Universal Core, a shared Rust library" — [Snowflake drivers](https://docs.snowflake.com/en/developer-guide/drivers)
- Databricks SDKs are listed for Python, JavaScript, Java, Go and R, plus SQL connectors and the REST API — [Databricks developer tools](https://docs.databricks.com/aws/en/dev-tools/)
- AWS lists tools by language: C++, .NET, Go, Java, JavaScript, Kotlin, Node.js, PHP, Python, Ruby, Rust, SAP ABAP and Swift. Julia is not listed — [AWS developer tools](https://aws.amazon.com/developer/tools/)
- The Azure SDK site (last updated Dec 2026) lists .NET, Java, JavaScript/TypeScript, Python, Go, C++, Rust and Embedded C — [Azure SDK releases](https://azure.github.io/azure-sdk/)
- Google Cloud Storage client libraries are documented for C++, C#, Go, Java, Node.js, PHP, Python, Ruby and Rust (`cargo add google-cloud-storage`) — [GCS client libraries](https://cloud.google.com/storage/docs/reference/libraries)

### Inferences
- **Connectivity ranking:** Python ≈ .NET (vendor-backed everywhere) > Rust (vendor SDKs for clouds; Postgres, ODBC and ADBC strong; SQL Server and Oracle community-maintained) > C++ (vendor C APIs and cloud SDKs, thin ergonomics) > Julia (community-maintained, no lakehouse formats) > Codon (CPython only).
- **ADBC plus Arrow** gives C++, Rust, Python and .NET one columnar path to Snowflake, BigQuery and Postgres. Julia lacks ADBC.
- For a batch ALM engine, connectivity is mostly needed at the edges: loading model points and assumptions, and writing results. A Python or .NET control plane can do this and hand Arrow tables to the engine, so the engine language need not have drivers.

### Gaps
- A native Databricks driver for C++, Rust or .NET (beyond ODBC, JDBC and ADBC) was not verified.
- Async and pooling maturity in Julia and C++ was not assessed beyond package presence.
- Oracle's .NET licence terms were not read; NuGet shows only a licence URL.

## C3. Web and service interfaces, authentication, front ends

### Takeaway
.NET (ASP.NET Core, gRPC, OpenAPI, Microsoft.Identity.Web for Entra ID, Blazor) and Python (FastAPI, Django, gRPC, MSAL, Authlib, Dash, Streamlit, Panel) are production-grade end to end, with vendor-backed authentication.

Rust has production-grade servers (axum about 668M downloads, actix-web), gRPC (tonic, now under the grpc organisation), OpenAPI (utoipa) and OIDC crates, but no vendor-backed Entra ID integration beyond `azure_identity`.

C++ has capable but lower-level servers (Drogon, Crow, Boost.Beast, oatpp, cpp-httplib) and reference gRPC, and is thin on authentication and front ends.

Julia has HTTP.jl, Oxygen and Genie, a client-only gRPC, and JWTs, which are usable for internal tools but thin on enterprise authentication.

Codon has no web stack.

### Cited Findings
- **Python** [V]:
  - [fastapi](https://pypi.org/project/fastapi/) 0.167.0 (2026-12-10, MIT)
  - [uvicorn](https://pypi.org/project/uvicorn/) 0.56.0
  - [django](https://pypi.org/project/django/) 6.1.4 (2026-12-02)
  - [flask](https://pypi.org/project/flask/) 3.1.3 (2026-02-19)
  - [litestar](https://pypi.org/project/litestar/) 2.25.0
  - [grpcio](https://pypi.org/project/grpcio/) 1.86.0 (2026-11-30, Apache-2.0)
  - [pydantic](https://pypi.org/project/pydantic/) 2.14.4
  - [msal](https://pypi.org/project/msal/) 1.40.0 (2026-12-09, MIT)
  - [authlib](https://pypi.org/project/authlib/) 1.9.11
  - [fastapi-azure-auth](https://pypi.org/project/fastapi-azure-auth/) 5.3.0
  - Dashboards: Dash 4.5.2, Streamlit 1.68.0, Panel 1.11.2, marimo 0.26.1, Shiny 1.9.0 (see A6)
- **Rust** [V]:
  - [axum](https://crates.io/crates/axum) 0.8.9 (2026-04-14, MIT, ~667.5M downloads)
  - [actix-web](https://crates.io/crates/actix-web) 4.22.0 (2026-12-08)
  - [tokio](https://crates.io/crates/tokio) 1.54.1
  - [tonic](https://crates.io/crates/tonic) 0.14.10 (2026-12-10; repository github.com/grpc/grpc-rust)
  - [utoipa](https://crates.io/crates/utoipa) 6.0.0 (OpenAPI)
  - [tokio-tungstenite](https://crates.io/crates/tokio-tungstenite) 0.30.0 (WebSockets)
  - [openidconnect](https://crates.io/crates/openidconnect) 4.1.0
  - [oauth2](https://crates.io/crates/oauth2) 5.0.0 (2025-01-21)
  - [jsonwebtoken](https://crates.io/crates/jsonwebtoken) 12.0.0
  - [azure_identity](https://crates.io/crates/azure_identity) 1.0.0
  - UI: Leptos 0.8.23, [Dioxus](https://crates.io/crates/dioxus) 0.7.10, Tauri 2.13.0, egui 0.38.0
- **.NET** [V]:
  - ASP.NET Core ships with .NET 10 LTS and 11 (see runtime baseline)
  - [Microsoft.AspNetCore.OpenApi](https://www.nuget.org/packages/Microsoft.AspNetCore.OpenApi) 11.0.1 (2026-12-08)
  - [Swashbuckle.AspNetCore](https://www.nuget.org/packages/Swashbuckle.AspNetCore) 11.0.1
  - [Grpc.AspNetCore](https://www.nuget.org/packages/Grpc.AspNetCore) 2.85.0 (2026-10-29)
  - [Microsoft.Identity.Web](https://www.nuget.org/packages/Microsoft.Identity.Web) 4.19.0 (2026-12-10, MIT; Entra ID)
  - [Microsoft.AspNetCore.Components.WebAssembly](https://www.nuget.org/packages/Microsoft.AspNetCore.Components.WebAssembly) 11.0.1 (Blazor)
  - [MudBlazor](https://www.nuget.org/packages/MudBlazor) 9.15.0 (2026-12-09)
  - [Plotly.Blazor](https://www.nuget.org/packages/Plotly.Blazor) 8.0.1
  - [ScottPlot](https://www.nuget.org/packages/ScottPlot) 5.1.59
  - [Polly](https://www.nuget.org/packages/Polly) 8.9.1 (resilience)
- **C++** [V], all from vcpkg port manifests:
  - [Drogon](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/drogon/vcpkg.json) 1.9.14 (MIT and BSD-3)
  - [Crow](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/crow/vcpkg.json) 1.3.5
  - [Boost.Beast](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/boost-beast/vcpkg.json) 1.92.0 (BSL-1.0)
  - [oatpp](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/oatpp/vcpkg.json) 1.3.1, with [oatpp-swagger](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/oatpp-swagger/vcpkg.json) 1.3.1
  - [cpp-httplib](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/cpp-httplib/vcpkg.json) 0.70.0
  - [RESTinio](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/restinio/vcpkg.json) 0.7.9.1
  - [Pistache](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/pistache/vcpkg.json) 0.4.26
  - [gRPC](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/grpc/vcpkg.json) 1.86.0 (Apache-2.0; the reference implementation)
  - `cpprestsdk` has no vcpkg port at master
- **Julia** [V]:
  - [HTTP](https://raw.githubusercontent.com/JuliaRegistries/General/master/H/HTTP/Versions.toml) 2.17.1
  - [Oxygen](https://raw.githubusercontent.com/JuliaRegistries/General/master/O/Oxygen/Versions.toml) 1.12.0
  - [Genie](https://raw.githubusercontent.com/JuliaRegistries/General/master/G/Genie/Versions.toml) 6.4.1, Stipple 1.3.2, StippleUI 1.1.0
  - Mux 1.0.2, WebSockets 1.6.0
  - [gRPCClient](https://raw.githubusercontent.com/JuliaRegistries/General/master/G/gRPCClient/Versions.toml) 1.3.1
  - [JWTs](https://raw.githubusercontent.com/JuliaRegistries/General/master/J/JWTs/Versions.toml) 1.2.0
  - Bonito 5.3.1, Dash.jl 1.5.0 (plotly), PlotlyJS 0.18.18
- **Codon:** no HTTP or web packages found. A web layer would be written in Python and call Codon through `@codon.jit` — [Codon docs](https://docs.exaloop.io/integrations/python/codon-from-python/) [V]

### Inferences
- **Production-grade ranking:** .NET (one vendor-supported stack, LTS cadence, Entra ID first-party) ≈ Python (largest choice; vendor MSAL; dashboards) > Rust (strong servers and gRPC; authentication through community crates) > C++ (servers fine, everything else assembled by hand) > Julia (internal tools; Genie and Oxygen are small-team projects [U]) > Codon (none).
- A common enterprise pattern puts OAuth2/OIDC and Entra ID in an API gateway or reverse proxy in front of the service [U]. That reduces the engine language's need for authentication libraries.

### Gaps
- Julia gRPC server support was not verified; the package name suggests client only.
- Genie, Oxygen and Drogon have no published production-hardening evidence (security advisories, adopters).

## C4. Operations: orchestration, messaging, distributed execution, observability, configuration, cloud SDKs, Excel/Office

### Takeaway
Orchestration is a Python and .NET domain: Airflow 3.4.1, Dagster, Prefect and Temporal for Python; Hangfire, Quartz.NET 4.10.0 and Temporal for .NET. Rust has Temporal's SDK and apalis. C++, Julia and Codon have nothing comparable and would be scheduled as containers or CLI jobs.

Kafka clients everywhere ultimately rest on Confluent's librdkafka (C), except in .NET and Python, where Confluent ships its own wrapper packages.

Distributed compute: Python has Ray, Dask and mpi4py; C++ and Julia have MPI (and HPX or Dagger); .NET has Orleans and Akka.NET (actor frameworks rather than HPC batch); Rust has rayon in-node plus rsmpi; Codon has multithreading and GPU only.

OpenTelemetry, per the project's own status table: C++ and .NET are Stable for traces, metrics and logs; Python is Stable for traces and metrics and Development for logs; Rust is Beta for traces and Stable for metrics and logs; Julia is not listed.

Excel add-ins: .NET (Excel-DNA) and Python (xlwings, PyXLL) are first-class.

### Cited Findings
- **Orchestration** [V]:
  - Python: [apache-airflow](https://pypi.org/project/apache-airflow/) 3.4.1 (2026-12-11), [dagster](https://pypi.org/project/dagster/) 1.13.33, [prefect](https://pypi.org/project/prefect/) 3.9.8, [temporalio](https://pypi.org/project/temporalio/) 1.38.0 (MIT), [celery](https://pypi.org/project/celery/) 5.7.0, all Dec 2026 except Celery (Nov)
  - .NET: [Temporalio](https://www.nuget.org/packages/Temporalio) 1.23.0 (2026-12-08; author "Temporal"), [Quartz](https://www.nuget.org/packages/Quartz) 4.10.0 (2026-12-11, Apache-2.0), [Hangfire.Core](https://www.nuget.org/packages/Hangfire.Core) 1.8.25 (2026-08-28; licence by URL; LGPL or commercial [U])
  - Rust: [temporalio-sdk](https://crates.io/crates/temporalio-sdk) 1.4.0 (2026-12-07, repository temporalio/sdk-rust; the crate's licence field is non-standard), [apalis](https://crates.io/crates/apalis) 1.3.0
- **Messaging** [V]:
  - Python: [confluent-kafka](https://pypi.org/project/confluent-kafka/) 2.16.2, [pika](https://pypi.org/project/pika/) 1.5.1, [aio-pika](https://pypi.org/project/aio-pika/) 10.2.3
  - .NET: [Confluent.Kafka](https://www.nuget.org/packages/Confluent.Kafka) 2.16.0 stable (2026-10-07; a 4.4.0-beta.1 prerelease is listed), [RabbitMQ.Client](https://www.nuget.org/packages/RabbitMQ.Client) 7.3.0 (2026-11-23)
  - Rust: [rdkafka](https://crates.io/crates/rdkafka) 0.40.0, [lapin](https://crates.io/crates/lapin) 4.13.0
  - C/C++: librdkafka 2.16.0 (conda-forge, 2026-11-27) — [conda-forge librdkafka](https://anaconda.org/conda-forge/librdkafka); [AMQP-CPP](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/amqpcpp/vcpkg.json) 4.3.27; [cppkafka](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/cppkafka/vcpkg.json) 0.4.1
  - Julia: [RDKafka](https://raw.githubusercontent.com/JuliaRegistries/General/master/R/RDKafka/Versions.toml) 0.2.4, [AMQPClient](https://raw.githubusercontent.com/JuliaRegistries/General/master/A/AMQPClient/Versions.toml) 0.5.1
- **Distributed execution** [V]:
  - Python: [ray](https://pypi.org/project/ray/) 2.61.0 (2026-12-05), [dask](https://pypi.org/project/dask/) and distributed 2026.11.0, [mpi4py](https://pypi.org/project/mpi4py/) 4.1.2
  - .NET: [Microsoft.Orleans.Server](https://www.nuget.org/packages/Microsoft.Orleans.Server) 10.4.2 (MIT, 2026-10-30), [Akka](https://www.nuget.org/packages/Akka) 1.5.76
  - Julia: Distributed is a standard library; [MPI](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/MPI/Versions.toml) 0.20.29, [Dagger](https://raw.githubusercontent.com/JuliaRegistries/General/master/D/Dagger/Versions.toml) 0.22.7, DTables 0.5.0, DistributedNext 1.3.2, ClusterManagers 2.0.0, OhMyThreads 0.8.9
  - C++: [HPX](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/hpx/vcpkg.json) 1.11.0, Taskflow 4.1.0
  - Rust: [rayon](https://crates.io/crates/rayon) 1.12.0, [mpi](https://crates.io/crates/mpi) 0.8.2 (rsmpi)
- **OpenTelemetry** [V]: the status table (Language: Traces / Metrics / Logs) reads:
  - C++: Stable / Stable / Stable
  - C#/.NET: Stable / Stable / Stable
  - Python: Stable / Stable / Development
  - Rust: Beta / Stable / Stable
  - Julia: not listed
  
  Source: [OpenTelemetry languages](https://opentelemetry.io/docs/languages/). Packages: [opentelemetry-sdk](https://pypi.org/project/opentelemetry-sdk/) 1.46.1 (Python, 2026-12-04); [OpenTelemetry](https://www.nuget.org/packages/OpenTelemetry) 1.21.0 (.NET, 2026-11-11); [opentelemetry_sdk](https://crates.io/crates/opentelemetry_sdk) 0.33.1 (Rust, 2026-10-09; still 0.x); [opentelemetry-cpp](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/opentelemetry-cpp/vcpkg.json) 1.30.0; Julia [OpenTelemetrySDK](https://raw.githubusercontent.com/JuliaRegistries/General/master/O/OpenTelemetrySDK/Versions.toml) 0.4.2 (community, oolong-dev). Logging: Rust [tracing](https://crates.io/crates/tracing) 0.1.44; .NET [Serilog](https://www.nuget.org/packages/Serilog) 4.4.2; C++ [spdlog](https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/spdlog/vcpkg.json) 1.17.0; Julia [LoggingExtras](https://raw.githubusercontent.com/JuliaRegistries/General/master/L/LoggingExtras/Versions.toml) 1.3.0.
- **Configuration and hosting** [V]: .NET [Microsoft.Extensions.Hosting](https://www.nuget.org/packages/Microsoft.Extensions.Hosting) 11.0.1. Secrets: Azure Key Vault, AWS and GCP secret managers have official SDKs wherever the cloud SDKs exist (C2 lists) [U for each secrets package].
- **Cloud SDKs** [V]: official AWS, Azure and GCP SDKs exist for C++, .NET, Python and Rust. Julia has community packages only (AWS.jl 1.100.0, Azure.jl 0.5.0, GoogleCloud.jl 0.11.0). Codon has none (C2 sources).
- **Excel and Office** [V]:
  - .NET: [ExcelDna.AddIn](https://www.nuget.org/packages/ExcelDna.AddIn) 1.9.0 (2025-09-18, Zlib; 1.10.0-preview6 in progress), [Microsoft.Office.Interop.Excel](https://www.nuget.org/packages/Microsoft.Office.Interop.Excel) 16.0.18925.20022, [Microsoft.Graph](https://www.nuget.org/packages/Microsoft.Graph) 6.12.0
  - Python: [xlwings](https://pypi.org/project/xlwings/) 0.37.17 (2026-12-09), [pyxll](https://pypi.org/project/pyxll/) 5.13.3 (proprietary)
  - C++: the Excel C API / XLL SDK [U]
  - Rust and Julia: no add-in frameworks found

### Inferences
- An engine in C++, Rust, Julia or Codon would normally run as a container or CLI task triggered by a Python (Airflow, Dagster, Prefect) or .NET (Hangfire, Quartz) orchestrator. No orchestration library is needed in the engine language.
- Observability inside the engine matters for long batch runs. C++ and .NET have Stable OTel signals, Rust is close, and Julia would emit logs or metrics to files or stdout for a collector to scrape.
- Distributed scenario fan-out (for example 1,000 to 10,000 economic scenarios) is embarrassingly parallel. It can be done by Ray or Dask (Python) calling a native engine per shard, by MPI (C++/Julia), or by Kubernetes jobs. Only Python offers a high-level cluster framework that is language-agnostic about the worker payload [U].

### Gaps
- The Temporal C++ and Julia SDK situation was not checked; no SDK is listed for either in registries.
- The Hangfire and EPPlus licence texts were not read.
- Python in Excel (Microsoft) status was not verified this session.

## C5. Packaging and supply chain

### Takeaway
Rust (Cargo and Cargo.lock; cargo-audit, cargo-deny, cargo-cyclonedx), .NET (NuGet; CycloneDX .NET tool; Dependabot) and Python (uv 0.13.14 with uv.lock; pip-audit; cyclonedx-bom; pip-licenses) have complete lockfile, vulnerability, SBOM and licence toolchains, all covered by OSV and Dependabot.

Julia has Project.toml and Manifest.toml, and is now covered by OSV and Dependabot (community-maintained, Julia 1.10 and later). It has fewer dedicated SBOM and licence tools.

C++ has vcpkg (manifest plus baseline) and Conan 2.35.0. Neither is an OSV ecosystem, and Dependabot only bumps the vcpkg baseline.

Codon has no package manager of its own.

### Cited Findings
- [V] OSV ecosystems include crates.io, NuGet, PyPI and Julia (also Hackage and others). vcpkg and Conan are absent — [OSV ecosystems.txt](https://osv-vulnerabilities.storage.googleapis.com/ecosystems.txt)
- [V] Dependabot supports Cargo, NuGet, pip and uv, Julia ("Maintained by the Julia community"; Project.toml/Manifest.toml; julia >= v1.10) and vcpkg ("updating the builtin-baseline commit SHA") — [GitHub Dependabot supported ecosystems](https://docs.github.com/en/code-security/dependabot/ecosystems-supported-by-dependabot/supported-ecosystems-and-repositories)
- [V] Rust tooling: [cargo-audit](https://crates.io/crates/cargo-audit) 0.23.0 (2026-11-10; RustSec), [cargo-deny](https://crates.io/crates/cargo-deny) 0.22.3 (2026-12-03; licences, advisories, bans), [cargo-cyclonedx](https://crates.io/crates/cargo-cyclonedx) 0.5.10. Python packaging: [maturin](https://pypi.org/project/maturin/) 1.16.0.
- [V] .NET: [CycloneDX](https://www.nuget.org/packages/CycloneDX) 6.3.2 (2026-11-20)
- [V] Python: [uv](https://pypi.org/project/uv/) 0.13.14 (2026-12-10, MIT OR Apache-2.0), [pip-audit](https://pypi.org/project/pip-audit/) 2.10.1, [cyclonedx-bom](https://pypi.org/project/cyclonedx-bom/) 9.0.2, [pip-licenses](https://pypi.org/project/pip-licenses/) 6.0.1
- [V] C++: [conan](https://pypi.org/project/conan/) 2.35.0 (2026-11-30, MIT). vcpkg port versions can lag upstream: DuckDB 1.5.6 against 2.0.1, google-cloud-cpp 2.37.0 against 3.14.0 on conda-forge (C1/C2 sources).
- [V] Julia: [PackageCompiler](https://raw.githubusercontent.com/JuliaRegistries/General/master/P/PackageCompiler/Versions.toml) 2.4.5 for system images and apps. Some key data packages live outside GitHub or are single-maintainer, e.g. Parquet2.jl on GitLab (C1).

### Inferences
- **Private registries:** Cargo alternative registries, NuGet feeds (Azure Artifacts, GitHub Packages), and PyPI mirrors or indexes (Artifactory, devpi, uv indexes) are all standard [U]. Julia supports private registries through LocalRegistry.jl [U]. vcpkg supports custom registries [U].
- **Reproducible builds:** Rust, .NET, Python with uv, and Julia with Manifest give deterministic dependency resolution. C++ reproducibility depends on pinning the vcpkg baseline or Conan lockfiles plus the toolchain [U].
- **Supply-chain ranking:** Rust ≈ .NET ≈ Python > Julia > C++ > Codon.

### Gaps
- Julia-specific SBOM and licence tooling was not found.
- I did not test whether GitHub's dependency graph and SBOM export covers Julia, vcpkg and Conan.

## C6. Synthesis: capability coverage per language, and architecture consequences

### Takeaway
If a Python (or .NET) control plane is assumed, the engine language needs almost none of the C2–C5 extensions. It needs only:
- a fast numeric core;
- Arrow/Parquet I/O;
- one binding to the control plane (PyO3, nanobind, juliacall, pythonnet, codon-jit) or a C ABI;
- optionally, OpenTelemetry and logging.

On that view, Rust and C++ are strongest. They host the best data engines (DuckDB, DataFusion, Polars), have Arrow natively and offer the lightest bindings.

.NET is the only candidate that could serve as both engine and full control plane (database, web, authentication, orchestration, Excel) without Python.

Julia covers data and numerics natively but delegates connectivity, web, authentication, orchestration and observability. Its cost is a second managed runtime in production.

Codon delegates everything except the numeric kernels, through CPython.

The cost of assuming a control plane: two languages and toolchains, a process or FFI boundary, a larger deployment, and agents that must work across both.

### Cited Findings
Legend: **F** = first-class, vendor-backed or widely used native option. **T** = usable but thin (community, pre-1.0, or lagging). **X** = must go through another runtime. Each cell is supported by the cited registry and vendor sources in C1–C5. The ratings themselves are my judgement from those sources.

| Capability | C/C++ | Rust | Julia | .NET/C# | Codon | Python (control plane) |
|---|---|---|---|---|---|---|
| Columnar/dataframe engine | F (Arrow C++ 26 / Acero, DuckDB 2.0 C++ API; no ergonomic dataframe) | F (DataFusion 56, Polars 0.55, arrow 60) | F (DataFrames 1.8.3, DuckDB.jl 2.0.1; slower on db-benchmark) | T (Microsoft.Data.Analysis 0.24; DuckDB.NET 1.5.6 stable) | X (pandas or Polars via embedded CPython; native NumPy only) | F (pandas 3.1, Polars 2.2, DuckDB 2.0, pyarrow 26) |
| Arrow / Parquet I/O | F | F | T (Arrow.jl F; Parquet2/Parquet.jl pre-1.0) | T/F (ParquetSharp 26 F; Apache.Arrow 23 lagging) | X | F |
| Excel file read/write | T (OpenXLSX 0.5, xlnt 1.7) | F (calamine 0.40, rust_xlsxwriter 0.105) | T (XLSX.jl 0.13) | F (OpenXml SDK 3.5, ClosedXML, MiniExcel) | X | F (xlsxwriter, fastexcel; openpyxl stale since 2024-06) |
| Postgres / SQL Server / Oracle | F/T/T (libpq, libpqxx; ODBC/OCI) | F/T/T (sqlx, tokio-postgres; tiberius; oracle 0.6.3 stale) | T/T/X (LibPQ; ODBC) | F/F/F (Npgsql 11, SqlClient 8, ODP.NET) | X | F/F/F (psycopg, mssql-python, oracledb) |
| Snowflake / BigQuery / Databricks | T (ODBC/ADBC; google-cloud-cpp) | T (ADBC 0.25, ODBC; GCP crate) | X/T (ODBC only) | F/F/T (Snowflake.Data, BigQuery.V2; Databricks via ODBC/ADBC) | X | F/F/F (vendor connectors) |
| Object storage S3/Azure/GCS | F (official C++ SDKs) | F (official Rust SDKs; object_store) | T (community JuliaCloud) | F | X | F |
| Delta Lake / Iceberg | T (via DuckDB extensions [U]) | F (delta-rs 1.1.2, iceberg-rust 0.11) | X (none registered) | T (DeltaLake.Net 0.33, single author) | X | F (deltalake 1.7 on delta-rs, pyiceberg 0.12) |
| ORM / query builder, pooling, async | T (sqlpp11, SOCI) | F (sqlx, diesel, sea-orm, deadpool) | T (FunSQL, SearchLight) | F (EF Core 11, Dapper, linq2db) | X | F (SQLAlchemy 2.1, asyncpg) |
| HTTP / REST server | T/F (Drogon, Crow, Beast, oatpp, cpp-httplib) | F (axum, actix-web) | T (HTTP.jl, Oxygen, Genie) | F (ASP.NET Core, .NET 10 LTS) | X | F (FastAPI, Django, Litestar) |
| gRPC | F (reference grpc 1.86) | F (tonic 0.14) | T (gRPCClient) | F (Grpc.AspNetCore 2.85) | X | F (grpcio 1.86) |
| OpenAPI generation | T (oatpp-swagger) | F/T (utoipa 6) | T | F (Microsoft.AspNetCore.OpenApi, Swashbuckle) | X | F (FastAPI) |
| OAuth2/OIDC/Entra ID | T (azure-identity-cpp) | T (openidconnect, oauth2, azure_identity 1.0) | T/X (JWTs only) | F (Microsoft.Identity.Web 4.19) | X | F (msal 1.40, authlib) |
| Dashboards / front end | X (desktop GUI only [U]) | T (Leptos, Dioxus, Tauri, egui) | T (Genie/Stipple, Pluto, Bonito, Dash.jl) | F (Blazor, MudBlazor) | X | F (Dash, Streamlit, Panel, marimo, Shiny) |
| Orchestration / scheduling | X | T (temporalio-sdk 1.4, apalis) | X | F (Quartz 4.10, Hangfire, Temporalio 1.23) | X | F (Airflow 3.4, Dagster, Prefect, Temporal) |
| Kafka / RabbitMQ | F (librdkafka, AMQP-CPP) | F/T (rdkafka wraps librdkafka; lapin) | T (RDKafka 0.2, AMQPClient 0.5) | F (Confluent.Kafka, RabbitMQ.Client) | X | F (confluent-kafka, pika) |
| Distributed execution | F (MPI, HPX) | T (rayon in-node; rsmpi) | F (Distributed, MPI.jl, Dagger) | T/F (Orleans, Akka.NET; not HPC-batch oriented) | T (threads and GPU only) | F (Ray 2.61, Dask, mpi4py) |
| OpenTelemetry (traces/metrics/logs) | F (Stable ×3) | F/T (Beta/Stable/Stable; SDK 0.33) | T (community 0.4.x, not listed by OTel) | F (Stable ×3) | X | F (Stable/Stable/Development) |
| Official AWS/Azure/GCP SDKs | F | F | T | F | X | F |
| Excel add-in / Office | T (XLL C API [U]) | X | X | F (Excel-DNA 1.9, Interop, Graph) | X | F (xlwings, PyXLL) |
| Package manager + lockfile | T (vcpkg baseline, Conan 2.35 lockfiles) | F (Cargo) | F (Pkg Manifest) | F (NuGet) | X/T (pip for codon-jit; no own manager [U]) | F (uv.lock) |
| Vulnerability scanning / SBOM / licence | T (not in OSV; Dependabot baseline only) | F (cargo-audit, cargo-deny, cargo-cyclonedx; OSV) | T (OSV + Dependabot community; thin SBOM) | F (OSV, Dependabot, CycloneDX) | X | F (pip-audit, cyclonedx-bom, pip-licenses, OSV) |

What delegating costs:
- **Delegating to Python from C++, Rust or Codon:** an in-process extension module (nanobind, PyO3, codon-jit) adds no second runtime beyond CPython, which the control plane already has. Data crosses zero-copy as Arrow.
- **Delegating from Julia:** juliacall embeds libjulia, the depot and JIT warm-up, or PackageCompiler system images [U], so the deployment carries a second managed runtime and a larger image.
- **Delegating from .NET:** pythonnet loads the CoreCLR in-process, or the alternative is an ASP.NET service with HTTP/gRPC/Arrow Flight serialisation and a separate container.
- **An out-of-process engine (any language):** pays Arrow IPC or Parquet serialisation and runs one more service, but gains crash isolation (A6).

### Inferences
Architecture consequence per candidate engine language:
- **C/C++.** Native: the numeric core, Arrow C++ and DuckDB in-process, Parquet, MPI or threads, OTel (Stable), cloud SDKs if needed. Delegate to Python: everything in C2–C5 that is not data I/O, meaning database ingestion (or use ADBC/libpq natively), web and dashboards, authentication, orchestration, Excel, and supply-chain tooling (weak in C++ itself). The boundary is a nanobind extension or C ABI returning Arrow. The cost is low at run time, but C++ build and dependency management stays the weakest link (vcpkg lag, no OSV).
- **Rust.** Native: numeric core, Arrow, DataFusion, Polars, DuckDB, Parquet, Delta and Iceberg, S3/Azure/GCS, Postgres, ODBC/ADBC, OTel, and a production HTTP/gRPC service if wanted. It is the only engine language that could also stand alone as a service. Delegate to Python: dashboards, orchestration, Excel, Snowflake/Databricks vendor connectors and Entra ID authentication. The boundary is a PyO3/maturin wheel with Arrow (pyo3-arrow [U]). Cost is the lowest of the candidates, and supply-chain tooling is the best.
- **Julia.** Native: numerics, DataFrames, DuckDB.jl, Arrow, Distributed and MPI. Delegate to Python: cloud warehouses, Delta and Iceberg, enterprise authentication, orchestration, OTel, Excel and production web. The boundary is juliacall/PythonCall (in-process, second runtime) or a Julia HTTP service. Costs: JIT warm-up, depot management, image size, and Julia data packages that are slower than DuckDB and Polars on db-benchmark. Julia needs the control plane for more capabilities than C++ or Rust do, and pays more per boundary.
- **.NET/C#.** Native: nearly everything in C1–C5 (dataframe ergonomics are thin, and Arrow lags). .NET is the one candidate where the control plane can be .NET itself: ASP.NET Core with Blazor dashboards, Entra ID, Quartz or Hangfire, Excel-DNA, vendor database drivers. Delegate: Python-only analytics or dashboards if the users want them, via pythonnet or HTTP. Cost if Python remains the control plane: a second managed runtime (CoreCLR) in-process, or a service boundary.
- **Codon.** Native: compiled numeric kernels with multithreading and GPU. Everything else is delegated to Python, and that is Codon's intended model: `@codon.jit` from Python, or `from python import` calling into embedded CPython. Cost: Codon code calling Python libraries runs at CPython speed, the ecosystem and agent evidence are the thinnest, and no lockfile or supply-chain tooling exists beyond pip.
- **Honest caveat on the control-plane assumption.** Under it, the engine language's own extension ecosystem matters mainly for (a) data I/O at the boundary, (b) observability, and (c) whether the engine can be deployed as a service if Python becomes a bottleneck. Its costs:
  1. Two toolchains and two dependency and supply-chain regimes.
  2. A boundary that must be designed, tested and versioned (an Arrow schema contract).
  3. AI agents working across two languages and their interop layer, where errors are harder to diagnose.
  4. A larger deployment surface: a native wheel per platform, or a second runtime for Julia and .NET.
  
  .NET is the only candidate that removes the assumption entirely. Rust comes close for service and data work but not for dashboards, Excel or orchestration.

### Gaps
- This session produced no quantitative measurements of FFI or serialisation overhead per binding (PyO3, nanobind, juliacall, pythonnet, codon-jit).
- The cell ratings are judgement-based syntheses of registry and vendor evidence, not a published scoring scheme.
