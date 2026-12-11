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
