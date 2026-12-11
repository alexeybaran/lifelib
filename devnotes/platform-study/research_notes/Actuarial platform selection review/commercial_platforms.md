# Commercial life actuarial modelling platforms: architecture, CPU/GPU execution and reported performance (status at 11 December 2026), with a check of the claims in handover section 4

**Labels used throughout.** **[P]** means the passage was read in the primary document, downloaded during this session (December 2026). **[S]** means secondary only: the primary was blocked or unreachable, so the finding comes from search-engine extracts or a news re-publication. Treat [S] as unconfirmed wording. **[U]** means unverified. Every figure published by a vendor is a **vendor claim**, not an independent benchmark, unless this file says otherwise.

**Sources that could not be opened from this environment** (re-open them manually before quoting):
- fisglobal.com returned HTTP 403 "Access Denied" (Akamai) for the case-study PDF and for the Insurance Risk Suite page.
- wtwco.com returned a Vercel "Security Checkpoint" page (HTTP 429) for the brochure PDF, the November 2025 article and the product pages.
- globenewswire.com returned HTTP 403 for the June 2026 WTW release.
- dslfin.org reset the connection for the 2013 PathWise deck.
- green13solutions.com reset the connection.
- insurancenewsnet.com and aon.mediaroom.com returned HTTP 403.
- insidehpc.com failed the TLS handshake.

None of these URLs is known to be dead. The search index still lists all of them, with the titles given below. A route through archive mirrors was not used.

---

## 1. Aon PathWise: authoring front end, code generation, GPU execution (nested, ALM, hedging), precision, the 2013 and July 2025 presentations, clients

### Takeaway
PathWise is Aon's current GPU-native platform for life and annuity actuarial modelling and operations. It has a spreadsheet- or Excel-like Modelling Studio, Python-based analytics and ETL, and a proprietary GPU calculation engine. The July 2025 IAA Life Section deck confirms the four reported optimisation ranges word for word. It gives no baselines, hardware or definitions for any of them.

The handover says PathWise generates C++/CUDA code. No public source opened here confirms that wording; the 2013 deck as indexed says "compile and deploy to GPUs". No public source states FP32 versus FP64 policy for PathWise. The one precision statement in the Aon deck ("double precision") belongs to a generic CPU-versus-GPU example that is not labelled as PathWise.

### Cited findings

**Current product, December 2026**
- **[P]** Aon calls PathWise "an Enterprise Actuarial Modeling and Operations Platform for life and annuity balance sheet reporting and analytics… Underpinned by GPU-native performance". The same page says "The GPU-native model architecture has been refined and optimized for over a decade" and that it is "Powered by a proprietary GPU-based calculation engine and amplified with AI-native workflows". The page names IFRS 17, US GAAP and STAT, Bermuda and "pricing, hedging, asset liability management (ALM), and capital optimization" — [Aon PathWise page](https://www.aon.com/en/capabilities/strategy-and-technology-group/pathwise-actuarial-software-life-risk-modeling-suite). The URL from the handover is live; the page is ©2026.
- The current page gives no technical detail on the authoring language, compilation, precision or nested-run mechanics — same source.

**Authoring and components**
- **[P]** A City AM article dated 18 September 2025 quotes Aon staff. It reads like vendor-sourced material. It describes "a Modelling Studio with a spreadsheet-like interface and GPU muscle, an Analytics Studio for Python-based ETL and data management, an optimized internal data store, visual tools for drag-and-drop workflow orchestration, and a full slate of tools for production execution and management". It also says PathWise was "Developed over 15 years ago to be a solution for hedging risks related to embedded guarantees" — [City AM](https://www.cityam.com/aons-tech-startup-approach-is-redefining-life-insurance/).
- **[P]** The July 2025 deck lists "✓ NVIDIA GPUs ✓ Python IDE", with vendor claims of "1000x faster, 100x cheaper", "Instantaneous refresh of results during model development" and "Fully transparent / flexible / automated / governed" — [IAA Life Section, July 31, 2025, slide 21](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf).
- **[S]** Aon's Life Risk Modeling Suite page, as extracted by search, describes "an Excel-like modelling interface with the calculation processed under GPU" — [Aon Life Risk Modeling Suite](https://www.aon.com/en/capabilities/strategy-and-technology-group/life-risk-modeling-suite).

**2013 "PathWise Technology Overview" deck (DSLFin)**
- **[S]** The deck could not be opened (connection reset). Search extracts give the Modeling Studio steps as:
  1. define input data structures;
  2. configure random number generation;
  3. import model libraries;
  4. define simulation columns and formulas;
  5. compile and deploy the model to GPUs;
  6. add GPU grid workers from the cloud;
  7. generate a sample Python script.

  The extracts also name "PathWise Analytics Studio" and claim 50–100x throughput over conventional techniques. The deck is undated in the index. The DSLFin listing describes PathWise as letting quants "quickly and easily express financial application kernels such as Monte Carlo simulations" — [PathWise Technology Overview (dslfin.org)](https://dslfin.org/slides/mohammad-dslfin-actuarial.pdf).
- "GPU Coordinator" and "generated C++" do not appear in any extract found. Page 20 could not be checked.

**July 2025 IAA Life Section deck: the four optimisation ranges**
- **[P]** Slide 23 reads:
  - "INFORCE VARIATION — 3x to 20x speed up of nested stochastic calculations"
  - "ENHANCED MONTE CARLO CALCULATION MODE — 3x to 80x speed up of most Monte Carlo simulations. Enable parallelization by policy in addition to paths and shocks"
  - "MULTIPLE PROJECTION & CALCULATION RESULTS REDESIGN — 2x to 5x speed up of certain Monte Carlo simulations and allowing any number and type/combination of results to be calculated as part of a single session"
  - "PATHWISE 'MULTI-SESSION' (AVAILABLE 2025) — Up to 5x speed up through ground-breaking optimizations to GPU runs"

  — [IAA deck, slide 23](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf).
- **[P]** No baseline, workload, hardware or precision is given for any of the four ranges.
- **[P]** Slide 22, "PathWise Computational throughput per GPU (1.0 in 2011)", is a log-scale chart with "Upper" and "Typical" series. On its timeline the features fall at roughly 2017 (Inforce Variation), roughly 2019 (Enhanced MC), roughly 2020–21 (Multiple Projection & Calculation Result Redesign) and 2025 (Multi-Session). The GPU generations run from Tesla 2050/2070 through Kepler, V100, A100 and H100 to B100. The labels 100, 200, 1,000 and 5,000 sit near the later points; these are approximate readings of a chart in a text extract. The baseline is "1.0 in 2011", meaning throughput per GPU in 2011, and the gains combine hardware and software — same source.
- **[P]** Slide 23 attributes hardware gains to each GPU generation: Kepler about 2x over Tesla, V100 "average 6x" over Kepler, A100 "+50%", H100 "30%" — same source.
- **[P]** Slide 24 says "Smart Middleware is required to take advantage of GPUs without memory bottlenecks – not a simple hardware issue" — same source.
- **[P]** Slide 18 says limitations include an A10 with "9,216 cores and 24GB of RAM… Only 2.6MB of memory per thread". It adds "Low occupancy results from unbalanced workload" and "Large investment to convert software from CPUs to GPUs" — same source.

**Precision**
- **[P]** Slide 10, "CPU vs GPU Comparison, Real-world example", reads: "Universal Life model with 53,000 policies and 1,000 scenarios in double precision". It reports:

  | Hardware | Runtime | Cost |
  |---|---|---|
  | Consumer i5 | about 5 days | not given |
  | 2× Xeon Platinum 8488C | 8 hours | $80 |
  | One NVIDIA A10G | 1 hour | $1.20 |
  | 8× A10G | 7 min 30 s | $1.20 |

  The slide does not say the GPU runs used PathWise, though the deck is an Aon PathWise presentation — same source.
- **[U]** No public statement of PathWise FP32/FP64 policy was found.

**Nested stochastic, hedging and ALM (vendor claims, City AM, Sept 2025) [P]**
- A VA "full nested stochastic job with 1000 outer loop scenarios and 1000 dynamically generated inner loop scenarios at each of 100 time-steps took four days on CPUs. PathWise completed this run in just 10 minutes with 4 GPUs."
- Whole life, 350,000 policies × 1,000 scenarios × 100 years: 7 min 48 s on four GPUs, against "over two hours" on 100 CPUs.
- IUL, 50,000 policies × 1,000 scenarios: 7.5 min against 7.3 h on 100 CPUs, a "98 per cent cost saving".
- BPA capital model, 1.5m model points × 1m scenarios, on 16 GPUs: 2.5 h "for under $60".

Source: [City AM](https://www.cityam.com/aons-tech-startup-approach-is-redefining-life-insurance/). The article gives no GPU model, CPU type or precision.

**Hedging and ALM case studies**
- **[P]** The IAA deck describes a US life insurer using a simulation-based search over hedge portfolios (options, IRS) for NAIC C3 Phase II TAR. It also describes a global reinsurer running "hundreds of sensitivity analysis… at the same time". Neither case gives numbers — [IAA deck, slides 15–16](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf).

**Clients**
- **[P]** ICICI Prudential Life (India), 3 February 2026: it will "implement PathWise… a high-performance, GPU-enabled modelling platform", with an initial focus on IRBCF and IFRS 17 (Ind-AS) — [Reinsurance News](https://www.reinsurancene.ws/leading-indian-life-insurer-to-implement-aons-modelling-platform-pathwise/).
- **[S]** Kyobo Life (Korea): first licensee of the PathWise IFRS 17 platform (2017 release), reported as implemented in February 2020 — [Aon mediaroom](https://aon.mediaroom.com/news-releases?item=137588); [InsuranceNewsNet](https://insurancenewsnet.com/oarticle/aons-pathwise-platform-becomes-all-in-one-financial-risk-management-system-for-kyobo-life).
- **[S]** Standard Life Canada adopted PathWise in April 2011 for VA hedging. A 2011 interview described GPU acceleration of "10x to 100x" — [Aon mediaroom](https://aon.mediaroom.com/news-releases?item=64210); [insideHPC 2011](https://insidehpc.com/2011/04/aon-benfields-pathwise-leverages-gpus-for-risk-management-at-standard-life-canada/).
- **[S]** An AWS solution page says PathWise can be deployed on AWS — [AWS Solution Space](https://aws.amazon.com/solutionspace/financial-services/solutions/aon-pathwise/).

### Inferences
- The architecture pattern is well supported across 2013–2025 sources: a domain modelling studio with columns and formulas, a compile/deploy step to GPU, a GPU grid of workers, Python scripting and analytics. The exact intermediate language (C++, CUDA C or PTX) is not public.
- "Enhanced MC… parallelization by policy in addition to paths and shocks" implies earlier versions parallelised mainly over scenario paths and shocks. That fits PathWise's VA-hedging origin, where many paths share one policy.
- "Inforce variation", which speeds up nested stochastic runs, is plausibly reuse of outer-path or inforce state across inner runs. Aon does not describe the mechanism, so this stays a hypothesis.
- The A10G double-precision example is notable. The A10G is an Ampere graphics-class part with low FP64 throughput relative to FP32 (inference; device specs not checked here). Any FP64 GPU claim needs the hardware stated.

### Gaps
- The 2013 deck could not be opened, so page 20, the date, the venue and any "C++" or "GPU Coordinator" wording are unchecked.
- Nothing public was found on the IR or compiler, recursion handling, branch divergence across products, memory planning, custom GPU functions or solvers, or whether compiled models are portable.
- No independent benchmark of PathWise was found.

---

## 2. FIS Prophet / Insurance Risk Suite: the "GPU/CPU looped modules" case study

### Takeaway
The case study exists: "Unlocking the optimal choice with CPUs, GPUs and looped modules". Its PDF URL is unchanged, but the site blocks automated access, so only search extracts were read. Those extracts confirm several of the handover's numbers:
- critical illness: 85% runtime and 95% compute-cost reduction from CPU/AVX optimisation, and a hybrid CPU/GPU run that was still slower overall;
- annuity: 232,000 model points, 2,500 scenarios, five products, and a "60–75%" GPU result whose metric is truncated;
- unit-linked guarantees: 140,000 model points, a 10,000-point cut-down A100 run with 16,000 simulations, and the T4's memory limit versus the A100.

"60 products", "900k model points", "32k simulations" and "97%" could not be confirmed.

"Looped modules" restructure model data into vectors, with a loop over policies or simulations, so one instruction stream runs across many records on AVX CPUs or GPUs.

### Cited findings
- **[S]** The PDF is titled "Unlocking the optimal choice with CPUs, GPUs and looped modules" and labelled "Insurance Risk Suite – Prophet" — [FIS case study PDF](https://www.fisglobal.com/-/media/fisglobal/files/pdf/case-study/insurance-risk-suite-prophet--gpu-cpu-looped-modules-case-study.pdf). It returned HTTP 403 from this environment.

**Case 1, critical illness [S]**
- "CPU optimization with AVX: Reduced runtime by 85%", with compute cost "by 95%".
- Looped modules were implemented for both the liability and the cohort-level models.
- "a hybrid CPU/GPU approach improved runtime, but overall, it was still slower" — the snippet does not say slower than what, presumably the optimised AVX CPU run.
- "60 products / 900k model points" was not found in any extract.

Sources: search extracts of the same PDF.

**Case 2, annuities (Solvency II / large annuity book) [S]**
- "tests across five products containing 232,000 model points and 2,500 scenarios", with simulation as the loop.
- "GPUs achieved 60–75%…", truncated, so it is unknown whether this is runtime, cost or both.

**Case 3, unit-linked with guarantees [S]**
- "a stochastic unit-linked product with guarantees, which needed 140,000 model points".
- "Looped modules were implemented using simulation as the loop dimension to leverage GPU efficiency".
- "The A100 was benchmarked on a cut-down run: 10,000 points, 16,000 simulations".
- "GPU benefit was high, given high simulation count".
- "T4 GPUs were cost-effective for smaller runs but hit memory limits on full dataset, whereas A100 handled the full dataset".
- "the liability model grouped policies to maximise GPU utilisation".
- The full-run figures and any "97%" were not visible.

**Recommendation and product description**
- **[S]** The document appears to recommend rolling out looped modules broadly, with hybrid CPU/GPU use where it fits — search extracts.
- **[S]** The FIS product page says: "Run modeling workloads efficiently on GPUs and CPUs with AVX support, paired with our looped modules solution to restructure data into vectors for parallelized, high-performance computing", and "Model data is reorganized into vectors, enabling highly parallel computing instructions" — [FIS Insurance Risk Suite](https://www.fisglobal.com/products/fis-insurance-risk-suite) (403 here).
- **[S]** Naming: Prophet Professional is now marketed as "FIS Model Developer". FIS said in older material that it would be offered as SaaS in 2025. "Looped Modules" appears as a topic in FIS Prophet training listings — search extracts of the FIS product page, [Scribd training listing](https://www.scribd.com/document/592006354/FIS-Remote-Prophet-Training-Subscription).
- **[S]** "Calculation looping" (scenarios as loops within one run) is an older, different Prophet feature, not "looped modules" — [ActBuilder](https://actbuilder.com.my/prophet-techq-03-calc-loop/).

### Inferences
- **What a modeller has to change.** This is inferred from "restructure data into vectors" and "simulation as the loop dimension". Variables written for a single policy and single scenario must be re-expressed inside a module that loops over a chosen dimension (policies, simulations), so state is held as arrays across that dimension. Policies may need grouping to keep GPU utilisation up.
- This supports the handover's lesson that scalar models need restructuring, not just recompilation. FIS has not published exact syntax or restrictions.
- On the critical illness case, the CPU/AVX vectorisation alone captured most of the gain, and GPU set-up costs erased the rest. That matches the Milliman 2018 and 2026 findings in sections 5 and 7.

### Gaps
- The full PDF was blocked, so the hardware instance types, precision, baselines (original scalar Prophet, multi-core?), exact metrics, the "60 products / 900k" and "32k simulations / 97%" figures, and the date of publication remain unverified.
- No public FIS documentation defining the looped-module language constructs was found.

---

## 3. WTW RiskAgility FM: Gen-2 engine, GPU support (June 2026), vGrid, the November 2025 GPU-versus-CPU cost article, GPU restrictions

### Takeaway
On 30 June 2026 WTW announced GPU execution on RiskAgility FM's existing Gen-2 engine across FM and vGrid, with the choice of GPU or CPU made per model. It also said "early testing has implied up to 100x cost savings in some situations"; no model types were disclosed.

The November 2025 analysis exists: "Demystifying life actuarial technology: what you need to know about GPU computing". It says GPU work can be anywhere from 10x cheaper to 10x more expensive than a CPU grid "for a well-built model", so the handover's 0.1x–10x range is consistent with it.

No published list of restrictions on which models can run on GPU was found.

### Cited findings

**June 2026 release [S]** (GlobeNewswire 403; re-publications read via search)
- "WTW has enhanced RiskAgility FM's proven Gen-2 engine with GPU execution across RiskAgility FM and vGrid, its fully scalable on-demand computing resource."
- Insurers "now have the choice between GPU and CPU execution depending on what each individual model needs".
- "early testing has implied up to 100x cost savings in some situations".
- One re-publication notes the company "did not specify exactly which model types produced those results".

Sources: [GlobeNewswire, 30 June 2026](https://www.globenewswire.com/news-release/2026/06/30/3319423/0/en/WTW-speeds-strategic-life-insurer-decisions-with-addition-of-GPU-support-in-RiskAgility-Financial-Modeller.html); [IIReporter](https://iireporter.com/wtw-adds-gpu-support-to-riskagility-fm/); [Insurance Edge, 1 July 2026](https://insurance-edge.net/2026/07/01/wtw-launches-latest-version-of-risk-agility-fm-platform/). The handover's URL on the en-gh WTW site is indexed but blocked here.

**November 2025 article [S]** (wtwco.com Vercel checkpoint; search extracts)
- "calculations performed on GPU cards can be anywhere between 10x cheaper and 10x more expensive than a CPU grid for a well-built model".
- Rule of thumb: "one CPU core can do the work of 10 GPU-cores for specific algorithms, and costs the same as 50 GPU-cores".
- GPU use adds "marginal costs relating to GPU hardware and potentially software licensing", plus possible transition-project cost.
- The platform "should allow a single set of model code to run on both architectures". Because "not all models are better on GPU", users need access to a range of hardware, "which necessitates cloud computing".
- GPU benefit is clear "where the architecture fits the model, such as variable annuity business"; outside such domains "the case is not proven".
- "the real question is… whether use of GPU gives you a cost benefit".

Source: [WTW Insights, Nov 2025 (en-au)](https://www.wtwco.com/en-au/insights/2025/11/demystifying-life-actuarial-technology-what-you-need-to-know-about-gpu-computing), also indexed under en-kw, en-vn, en-gh and others. Exact day not visible.

**Product structure**
- **[S]** The product page shows Code, Input, Run and Output Manager as the core components. It describes reusable objects, an "open modelling language and APIs", data and assumptions kept separate from models, a Team edition for multi-user control, and deployment as self-managed software or SaaS compute through vGrid with hosting via vPlace — [WTW RiskAgility FM product page](https://www.wtwco.com/en-us/solutions/products/riskagility-financial-modeler).
- **[S]** WTW co-hosted an InsuranceERM webinar on GPU deployment, cost-benefit and suitability — [InsuranceERM webinar](https://www.insuranceerm.com/content/webinars/gpu-computing-in-actuarial-modelling.html).
- **[U]** The handover's "native C++ code, embedded projections, external libraries" was not visible in any extract. The brochure PDF was blocked: [RiskAgility FM brochure](https://www.wtwco.com/-/media/wtw/solutions/products/riskagility-financial-modeler-us.pdf).

### Inferences
- WTW's public position is the most cost-sceptical among the vendors: per-model choice, a cost range in both directions, and VA as the clear GPU case. Its "single set of model code on both architectures" statement suggests the Gen-2 engine compiles one model source for both back ends. How restrictions are handled is undisclosed.
- **Reading the rule of thumb.** One CPU core is said to equal 10 GPU cores in work, and to cost the same as 50 GPU cores. A perfectly parallel model would therefore be about 5x cheaper on GPU; poor fit pushes the ratio the other way. This is derived arithmetic, not a WTW statement.

### Gaps
- The full text of both WTW documents, the June 2026 release's hardware and supported GPUs, precision, model restrictions, licensing, and the Gen-2 engine's internals (compiled C++?) are not verified.

---

## 4. Other vendors: authoring model, engine, GPU status, nested/ALM, openness, extensibility, cloud and grid, governance

### Takeaway
Apart from PathWise, FIS (looped modules) and WTW (June 2026), public evidence of GPU execution of actuarial cash-flow projections is limited to:
- Green13 Iris: a vendor claim of a "GPU mode" [S];
- KIDI ARK: CPU/GPU parallel programming, 9 Korean insurers in January 2024 [P];
- Milliman Booster-FMS: launched in 2017 as GPU-accelerated [P]; its current page mentions only VBA/SQL to C++ transpilation and distribution across nodes [P].

Moody's AXIS had only a 2022 GPU research prototype [P]. No GPU disclosure was found for Integrate, R3S, Akur8 Life/Slope, Montoux, Actura, Data Symphony, Addactis, Conning, Ortec, PolySystems or Numerix.

### Cited findings

**Moody's AXIS / AXIS Cloud / Enterprise GridLink**
- **[P]** The October 2022 AXIS technology update reads: "GPGPU — Research project with NVIDIA completed in 2022 — Prototype built in AXIS code (450x speed up for pricing simple equity annuity option) — Potential applications for VA / Hedging — Plan to re-visit in 2023 (pending AXIS 64-bit conversion)". The 64-bit engine is listed with "Potential for differences in results vs. 32-bit version" — [Moody's AXIS Technology, Architecture, Services, Oct 2022](https://ma.moodys.com/rs/961-KCJ-308/images/PPT_Orlando_Tech%20Update.pdf).
- **[P]** FormulaLink provides "Advanced scripting & programmability for AXIS Formula Tables; Referencing .NET DLLs; 3rd party DLLs & data files embedding". The same deck lists the ELinkTask DLL, GlaaS APIs, Super Dataset and Basis Reference (assumptions externalised from cells), plus policy and scenario compression and ML proxies — same source.
- **[P]** Enterprise GridLink (EGL), 22 April 2026: a Moody's-managed execution layer in the client's own cloud subscription. It "separates control from compute", supports Linux execution and spot capacity, and is "available now". GPUs are not mentioned — [Moody's insight, 22 Apr 2026](https://www.moodys.com/web/en/us/insights/insurance/accelerating-actuarial-modeling-by-modernizing-axis-execution-performance-egl.html).
- **[P]** AXIS Cloud:
  - "powered by the core AXIS modeling engine used by more than 200 insurers. Our vendor-maintained core model chassis… supporting configurability and custom coding through formula tables";
  - "Your models don't need to change to move to AXIS Cloud";
  - "existing DataLink jobs convert without reengineering";
  - REST APIs;
  - vendor claim: "users can potentially save up to 80% or more".

  GPUs are not mentioned — [AXIS Cloud](https://www.moodys.com/web/en/us/solutions/capital-management/actuarial-modeling/axis-cloud.html).

**Milliman Integrate (MG-ALFA lineage) and Milliman Mind**
- **[P]** The Integrate brochure (undated) describes:
  - "Integrate Base… actuarial calculation engine";
  - tiers Integrate One (cloud, reports and dashboards), Two (governed change management, visual conflict resolution) and Three (end-to-end automation from data extraction to reporting);
  - cloud-native scaling "from a few hundred cores to several" thousand;
  - "an open platform with strong governance".

  It does not mention GPUs — [Integrate brochure](https://edge.sitecorecloud.io/millimaninc5660-milliman6442-prod27d5-0001/media/Integrate/PDFs/Integrate-Brochure.pdf).
- **[P]** Historical: MG-ALFA "enables users to build complex stochastic and nested-stochastic models" and ran on Windows HPC Server 2008 clusters — [IBM/Milliman white paper, Dec 2008](https://www.ciosummits.com/media/pdf/productive_actuarial_modeling.pdf).
- **[U]** Milliman Mind: the guessed URL milliman.com/en/products/mind returned 404, and nothing was verified.

**RNA Analytics R3S**
- **[P]** The product family is:
  - R3S Modeler, for building models;
  - R3S Standard Code: "building blocks… fitted together to form assets, liabilities, products and calculation routines";
  - Workflow Manager: web-based orchestration, "operated through external API calls", security, audit and governance;
  - Toolkit: build interfaces and embed model runs in other applications;
  - Development Manager: "source control system… central repository with a version history";
  - RiskPlatform;
  - Browser Modeler: runs "on a centralized, scalable compute architecture" across Windows and Linux.

  GPUs are not mentioned — [RNA Analytics software](https://www.rnaanalytics.com/software).

**Akur8 Life / Slope**
- **[S]** Akur8 announced the acquisition of Slope Software on 17 March 2026. SLOPE is "a cloud-native, all-in-one actuarial modeling platform for life insurers and pension firms", founded in 2015 in Atlanta, and "will be integrated as Akur8 Life" — [AAP/GlobeNewswire release](https://www.aap.com.au/aapreleases/globenewswire9672853/); [fintech.global, 17 Mar 2026](https://fintech.global/2026/03/17/akur8-buys-slope-software-to-broaden-actuarial-platform/).
- **[S]** Slope is a Snowflake "Powered by" partner, with APIs and integration for querying outputs alongside company data — [Snowflake](https://www.snowflake.com/powered-by/slope-software/).
- No engine or GPU disclosure was found.

**Montoux**
- **[P]** Montoux describes "actuarial AI and modeling tools… artificial intelligence, cloud and automation", Model Copilot, model replication and migration, and automated experience studies — [Montoux](https://www.montoux.com/).
- **[S]** AWS lists Montoux as an actuarial automation platform on AWS — [AWS Solution Space](https://aws.amazon.com/solutionspace/financial-services/solutions/aon-pathwise/).
- No engine or GPU disclosure was found.

**Green13 Solutions Iris** (site unreachable here; [S])
- "end-to-end, low-code… AI-native and modern actuarial projection platform that uses AI, AVX, GPU and grid computing".
- "over 70 clients… in 26 countries". Earlier summit pages say over 60 sites in 24 countries.
- The software page claims it "clocked thousands of times faster on GPU mode".

Sources: [Green13](https://green13solutions.com/); [Green13 software](https://green13solutions.com/software); [AI Actuary Summit sponsor page](https://aiactuary.proactuary.com/sponsors/green-13-solutions/). Whether the same model runs unchanged on CPU and GPU, and any precision restrictions, are unknown.

**StrinGaze**
- **[P]** Core technology:
  - "Dynamic Compilation — Analyses each model before execution and maps the optimal computation path automatically";
  - "OmniGraph Technology — Builds a full dependency map to eliminate redundant calculations";
  - "Core-Affinity Architecture — Restructures data to match CPU cache hierarchies";
  - engine: "Purpose-built compiler · OmniGraph Scheduler · Hardware-optimised".
- **[P]** Benchmarks are "Validated at four life insurers between 2025–2026. All speedups normalised to compute-equivalent cores vs the legacy actuarial platform":
  - "Typical 6×–11×… Up to 21× on IFRS 17";
  - Insurer C: 6× at 35K MPs rising to 11.8× at 200K MPs;
  - Insurer D: same close on 37% fewer cores;
  - "Methodology… available under NDA".
- **[P]** "Speed gains are algorithmic, not hardware-dependent" (CTO). "bit-exact, deterministic". "Contract-group aggregation (CSM, LC, LRC, LIC) handled by separate upper-layer modules — not in scope of the valuation engine". "Every intermediate measurement step is persisted and queryable". Multi-tenant.

  Source: [StrinGaze Actuarial Intelligence](https://www.stringaze.com/platform/actuarial-intelligence).
- The incumbent platform is not named.

**Milliman Booster-FMS**
- **[P]** Current page (December 2026): "You can model in VBA and SQL… proprietary transpiler technology translates and compiles your inputs into high-performing C++ code"; "Spread calculations across computing nodes by scenario and model point"; "the same inputs work across pricing, valuation, and ALM"; direct database integration. The page **does not mention GPUs** — [Milliman Korea Booster-FMS](https://kr.milliman.com/en/products/booster-fms).
- **[P]** Launch release, Seoul, 1 June 2017: "a GPU-accelerated software program… contains patented technology that allows a user to translate and compile Microsoft Excel VBA codes to either CPU or GPU computational codes" — [PR Newswire Asia, 1 Jun 2017](https://en.prnasia.com/releases/apac/Milliman_launches_innovative_GPU_accelerated_computing_software_for_actuarial_modeling-179048.shtml).
- **[P]** Milliman Korea's July 2018 talk sets out the design: "provide users (actuaries) with a simple language (like VBA) for model development but should be translated into CUDA C when code is executed". A "Code Organizer" generates an "Independent Set of Complete Codes by Logic Types" to cut down branching. GMxB reserving went from 260 h on 24 cores to 4.5 h on the same 24 CPU cores (x58) to 3.5 h with GPU (2,496 cores, x74), and finally to 2 h (x130).

  The talk adds: "most of them are realized by improving the efficiency of the model logic itself". The slide layout puts the x58 and x74 labels ambiguously; the ratios match 260/4.5 and 260/3.5 — [Chihong An, Application of GPU in Actuarial Modeling, Actuarial Society of Hong Kong, July 2018](https://www.actuaries.org.hk/storage/event_doc/2018/TP_AnChihong.pdf).

**KIDI ARK**
- **[P]** "The ARK system is composed of two main parts: ARK Package and ARK Portal. ARK Package allows to calculate the future cash flow as like commercial actuarial software and ARK Portal enables to make inquiries regarding the result of accounting settlement, to calculate and manage assumption, and to use pricing system… ARK system shows a remarkably high-speed computation using CPU/GPU-based parallel programming, and as of January 2024, 9 Korean insurance companies are using the system" — [KIDI Brochure 2024, p.14](https://kidi.or.kr/data/UPLOAD/eng/research/KIDI_BROCHURE_2024.pdf).
- **[S]** Search extracts say ARK was built "In collaboration with 9 insurance companies" as an integrated IFRS 17 system — same document.
- **[P]** Context: the 2018 Milliman Korea talk shows "5 mid-small companies — Industry Consortium — GPU" in its table of Korean IFRS 17 system choices — [An 2018](https://www.actuaries.org.hk/storage/event_doc/2018/TP_AnChihong.pdf).

**Actura (Actura Lab)**
- **[P]** "Express the actuarial logic as formulas, one per variable". "Compute modules extend Actura's formula language with custom logic written in Python, R, C++ or JavaScript… Each module becomes a function your formulas call". "Every edit to a formula is logged with its author, time and before-and-after values, and every run keeps a snapshot of the exact model version". Available online or as an isolated installation. GPUs are not mentioned — [Actura](https://acturalab.com/).

**Data Symphony**
- **[P]** "Configurable cashflow projection for life, health, general and reinsurance products". "Available inside Excel, on the web, and via the API". It "Sits alongside the actuarial engines… you already operate", with lineage, role-based access and observability. No engine or GPU detail — [Data Symphony](https://datasymphony.com/software/projection-modelling-platform/).

**Ortec Finance GLASS**
- **[P]** "Global asset & liability simulation software supported by real-world & risk-neutral economic scenario generator… ALM analyses… multi-period SAA optimizations". No GPU or engine detail — [Ortec GLASS Insurance](https://ortecfinance.com/insights/product/glass-insurance).

**Conning**
- **[S]** GEMS is an economic scenario generator. FIRM Portfolio Analyzer is stochastic ALM using GEMS. The ADVISE engine is for financial optimisation. No GPU disclosure — [Conning ESG](https://www.conning.com/software-and-services/economic-scenario-generator); [Risk.net award](https://www.risk.net/awards/7959802/life-and-pensions-alm-system-of-the-year-conning).

**Addactis, Numerix, PolySystems**
- **[U]** No technical disclosure was found in the time available.
- No source linking PolySystems and Numerix was found; treat "Numerix / PolySystems" as two separate firms.

**Aurisk** (newly found)
- **[P]** Marketing page: "Next-generation actuarial calculation engine… complex nested stochastic simulations… Massive hardware acceleration"; "legacy setups (FIS Prophet, MoSes, in-house C/C++)"; "Penny-for-Penny Model Validation". There is no technical detail, and the fetched page names no GPU — [Aurisk](https://aurisk.net/).
- **[S]** Search snippets described it as .NET/C# with CPU/GPU parallelism; this was not on the fetched page.

**Summary grid** (vendor claims; "—" means not disclosed)

| Platform | Authoring | Engine | GPU projection status | Nested/ALM | Extensibility | Cloud/grid | Governance |
|---|---|---|---|---|---|---|---|
| Aon PathWise | Spreadsheet-like Modelling Studio; Python IDE/Analytics Studio [P] | Proprietary GPU engine; compile/deploy to GPU [P/S] | Production, GPU-native [P] | Nested VA, hedging, ALM claimed [P] | — | GPU grid, AWS [S] | "Fully governed" claim [P] |
| FIS Prophet / Model Developer | Prophet variables/modules; looped modules [S] | Compiled (details not public) | Production option with looped modules [S] | ALM in Prophet (not checked) | — | — | Enterprise Manager (not checked) |
| WTW RiskAgility FM | "Open modelling language" [S] | Gen-2 engine [S] | Announced/released 30 Jun 2026 [S] | — | APIs [S] | vGrid, vPlace [S] | Team edition [S] |
| Moody's AXIS | Formula tables; FormulaLink [P] | AXIS engine (64-bit) [P] | Research prototype 2022 only [P] | — | .NET DLLs, third-party DLLs [P] | GridLink/GLaaS, EGL, AXIS Cloud [P] | Version control and permissions [P] |
| Milliman Integrate | — | Integrate Base engine [P] | None disclosed | Nested stochastic (MG-ALFA, 2008) [P] | "Open platform" [P] | Azure cloud-native [P/S] | Integrate Two/Three [P] |
| Booster-FMS | VBA + SQL [P] | Transpiled to C++ [P] | Launched with GPU in 2017 [P]; current page silent [P] | Pricing/valuation/ALM same inputs [P] | — | Nodes by scenario/MP [P] | Audit trail, version control [P] |
| KIDI ARK | — | — | CPU/GPU parallel [P] | — | — | — | — |
| Green13 Iris | Low-code [S] | — | GPU mode claimed [S] | Seriatim and ALM [S] | — | Grid [S] | — |
| StrinGaze | — | Purpose-built compiler, dependency graph, cache-aware CPU [P] | None (CPU) [P] | ALM listed [P] | — | Cloud-native, multi-tenant [P] | Persisted intermediates, bit-exact [P] |
| RNA R3S | R3S Modeler + Standard Code [P] | — | None disclosed | ALM/ORSA [P] | Toolkit, API [P] | Central compute [P] | Development Manager source control [P] |
| Actura | Formula per variable [P] | — | None disclosed | — | Python/R/C++/JS compute modules [P] | Online or own installation [P] | Edit log, run snapshots [P] |
| Akur8 Life (Slope) | — | — | None disclosed | — | API, Snowflake [S] | Cloud-native [S] | Traceability [S] |

### Inferences
- The recurring commercial pattern is a domain front end compiled or transpiled to native code:
  - VBA/SQL to C++ (Booster);
  - VBA to CUDA C, as the 2018 design goal;
  - spreadsheet-like columns to GPU (PathWise);
  - a "purpose-built compiler" with a dependency graph (StrinGaze).

  Extensibility through external native code appears as .NET or third-party DLLs (AXIS) and Python/R/C++/JS modules (Actura). Open code is absent across all of these vendors; Data Symphony documents its source and environment for clients, but is not open source.

### Gaps
- The vendor sites for Green13, FIS and WTW were blocked.
- Milliman Mind, Addactis, PolySystems and Numerix were not examined.
- Slope's engine design is undocumented publicly.
- KIDI ARK's current status after January 2024 is unknown.

---

## 5. How GPU engines handle what makes GPUs hard (time recursion, product branching, portfolio interaction, nested inner runs, outputs and memory, precision)

### Takeaway
Vendors disclose very little. The best public technical detail comes from Milliman, a consultancy that also sells platforms:
- Milliman's 2026 white paper;
- the Milliman Korea 2018 talk;
- the AAE European Actuary article (September 2025, Milliman authors);
- the 2016 Actulus/NVIDIA post.

The techniques that recur are:
- parallelise over independent paths and policies, and keep time sequential inside each thread;
- generate specialised code per product or logic type to avoid divergence;
- use "flexing" or staged ALM, or split CPU and GPU work, for portfolio interactions;
- keep state resident on the GPU and limit host round-trips;
- choose the outer or inner loop for parallelism according to memory.

One explicit FP32 use was found: Milliman's bond-valuation test. Explicit FP64 use was found in Milliman's FIA benchmark, the Actulus work and Aon's UL example.

### Cited findings

**Time recursion**
- **[P]** "there is an interdependency within the projection along the time dimension (i.e., values at t are based on values at t-1), which, to some extent, limits the principle of independence" — [Milliman, GPU: Exploring use cases in actuarial modeling, 4 Feb 2026](https://media.milliman.com/v1/media/edge/images/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2026-Articles/2-4-26_GPU-Exploring-Use-Cases-in-Actuarial-Modelling.pdf).
- **[P]** Actulus: Runge–Kutta "computations… have to be performed sequentially for each contract… However, it is easily parallelized over a portfolio of contracts" — [NVIDIA blog, 15 Mar 2016](https://developer.nvidia.com/blog/gpus-dsls-life-insurance-modeling/).

**Branching across heterogeneous products**
- **[P]** Milliman Korea's solution was "advanced modular code management features which can populate many sets of simple/efficient code (with less conditions) instead of a single set of complex code", i.e. separate generated code per logic type. Its illustration counts 7 serialised steps on GPU against 3 on CPU for a nested IF example — [An 2018, slides 18–19](https://www.actuaries.org.hk/storage/event_doc/2018/TP_AnChihong.pdf).
- **[P]** "If the calculation contains many 'if-elseif-else' statements… execution performance will deteriorate" — [Milliman 2026](https://media.milliman.com/v1/media/edge/images/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2026-Articles/2-4-26_GPU-Exploring-Use-Cases-in-Actuarial-Modelling.pdf).
- **[P]** Features that may defeat GPUs include "with-profits products or other asset-liability linkages", "complex policy state tracking for long-term care or management of stateful random number generators" and "branching logic (trigger-based policy features, transition-based behavioral models)". These "may require modifications to actuarial model logic" — [The European Actuary No 43, Sept 2025](https://actuary.eu/wp-content/uploads/2025/08/TEA-43-Driving-computing-efficiency-in-actuarial-valuation-and-analysis.pdf).
- **[S]** FIS groups policies "to maximise GPU utilisation" (section 2).

**Portfolio-level asset–liability interaction**
- **[P]** Full dynamic ALM "is also typically very memory-intensive, as it requires all liability and asset information to be kept in memory during all calculations". With "Flexing", base deterministic liability cash flows are projected first and then scaled period by period per scenario. Flexing "requires a sacrifice of some precision… but is less memory- and computation-intensive… notably more suitable for GPU" — [Milliman 2026](https://media.milliman.com/v1/media/edge/images/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2026-Articles/2-4-26_GPU-Exploring-Use-Cases-in-Actuarial-Modelling.pdf).
- **[P]** The paper's options are: run the complete flow on GPU; move only the compute-heavy parts while "keeping the higher-level flow on CPU"; or reformulate ALM — same source.
- **[P]** For a French client prototype supporting both flexing and full dynamic ALM: "around 10x performance increase over a comparable multi-CPU run (based on eight cores, 2,000 stochastic simulations, 100k policy portfolio, and 5,000 asset portfolio and flexing model)". This came from a "very naïve CPU-to-GPU code conversion". Some steps ran about 95% faster (ESG transformations, output generation), others only about 50% faster (liability cash-flow aggregation, model set-up) — same source.
- **[P]** FIA policy interdependence was emulated by returning control to the CPU at checkpoints (Python/Numba, H100, FP64). Annual checkpoints added 299% to runtime, quarterly 486%, monthly 746%. A naive switch to global-memory state was about 11x slower until the code was restructured — same source, Figures 10–11.
- **[P]** Milliman Korea showed that dynamic ALM's period-by-period projection "requires all model points' interim variables to be held in memory… will incur even bigger problem with GPU" — [An 2018, slide 17](https://www.actuaries.org.hk/storage/event_doc/2018/TP_AnChihong.pdf).

**Nested inner projections**
- **[P]** "GPU is most efficient to process one model point's multi-(inner) scenarios in parallel… the information for all or more model-points (for ALM's) would have to be held in memory… exceed the size of GPU's memory". The inner scenario loop has "limited parallelization but requires only small memory"; the outer loop has "a higher level of parallelization but requires much more memory" — [An 2018, slide 16](https://www.actuaries.org.hk/storage/event_doc/2018/TP_AnChihong.pdf).
- **[P]** Aon lists "inforce variation" as the nested-stochastic speed-up (3–20x); the mechanism is undisclosed — [IAA 2025](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf).

**Outputs and memory**
- **[P]** Aon's "Multiple projection & calculation results redesign" allows "any number and type/combination of results… as part of a single session". Aon also states that "Smart Middleware is required… without memory bottlenecks" — [IAA 2025](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf).
- **[P]** Map operations suit GPUs better than reduce or group-by operations, which "might have to be reformulated" — [Milliman 2026](https://media.milliman.com/v1/media/edge/images/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2026-Articles/2-4-26_GPU-Exploring-Use-Cases-in-Actuarial-Modelling.pdf).

**Precision**
- **[P]** Milliman's FIA benchmark: "All runs are double precision (float64)". Its bond valuation used "single precision (float32)" — same source.
- **[P]** Milliman explains that FP64 core counts are far lower on consumer GPUs. Its Figure 1 lists FP32 and FP64 TFLOPS: RTX 5090 104.8 and 1.64; H100 51.22 and 25.61; A100 19.49 and 9.75 — same source.
- **[P]** Actulus used "double-precision (64-bit) floating-point arithmetic" — [NVIDIA blog 2016](https://developer.nvidia.com/blog/gpus-dsls-life-insurance-modeling/).
- **[P]** Aon's slide 10 UL example is "in double precision" — [IAA 2025](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf).
- **[P]** Moody's notes possible result differences between the 32-bit and 64-bit AXIS versions. This concerns the address-space build, not floating-point precision — [Moody's 2022](https://ma.moodys.com/rs/961-KCJ-308/images/PPT_Orlando_Tech%20Update.pdf).

### Inferences
- No vendor publicly states that it uses FP32 for production liability projections. The only FP32 example is a consultancy's simple bond-valuation benchmark.
- Under the conditions described, the cost of time-step host synchronisation (+299% to +746%) means ALM rebalancing on the GPU, or rebalancing infrequently, matters more than raw kernel speed.

### Gaps
- No vendor documents divergence handling, register and memory planning, or output-selection internals.
- No patent disclosing PathWise or Booster internals was located. The Booster 2017 release refers to "patented technology", but the patent was not found.

---

## 6. Reported cost of GPU versus CPU, and the conditions attached

### Takeaway
Cost claims range from WTW's "10x cheaper to 10x more expensive" to Aon's "100x cheaper" and WTW's "up to 100x in some situations". The most transparent analysis is Milliman's 2026 paper. After Azure pricing, the GPU advantage shrinks to "approximately a single order of magnitude". Using raw compute speed-ups alone "may overestimate the monetary savings by an order of magnitude or more".

### Cited findings
- **[P]** Azure instances: Standard_HB176rs_v4 (176 cores) at $7.20/h against Standard_NC80adis_H100_v5 (2× H100) at $13.96/h. "after accounting for cost differences, the benefit of GPUs over CPUs is more muted, though still substantial, approximately a single order of magnitude". A RunPod H100 PCIe at $1.99/h was compared with the $7.20/h Azure 176-core VM — [Milliman 2026](https://media.milliman.com/v1/media/edge/images/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2026-Articles/2-4-26_GPU-Exploring-Use-Cases-in-Actuarial-Modelling.pdf).
- **[P]** FIA pricing (FP64, one H100 against the 172/176-core CPU VM): about 6x faster at 20k–82k policies. This excludes I/O and compile time and includes transfers — same source, Figure 9. The table says "172 cores" while the text names a 176-core VM.
- **[P]** Bond valuation (FP32, Numba), against a 16-core CPU run:
  - about 40x on a P100 and about 50x on an H100 for total time, once samples exceed 10–100 million;
  - 65x on a P100 and 240x on an H100 for compute only;
  - about 80x for 4× P100.

  Overheads dominate small samples — same source.
- **[P]** Milliman lists factors that inflate "N times" claims: the type of problem, the reference CPU core count, the quality of the reference CPU code, the GPU generation, and "Sample bias — Use cases with higher performance gains are more likely to be published" — same source, Figure 2.
- **[S]** WTW: anywhere from 10x cheaper to 10x more expensive; 1 CPU core equals 10 GPU cores in work and costs the same as 50 GPU cores; extra hardware and licence costs; transition project cost — [WTW Nov 2025](https://www.wtwco.com/en-au/insights/2025/11/demystifying-life-actuarial-technology-what-you-need-to-know-about-gpu-computing).
- **[S]** WTW, June 2026: "up to 100x cost savings in some situations" from early testing, model types not disclosed — [GlobeNewswire](https://www.globenewswire.com/news-release/2026/06/30/3319423/0/en/WTW-speeds-strategic-life-insurer-decisions-with-addition-of-GPU-support-in-RiskAgility-Financial-Modeller.html).
- **[P]** Aon vendor claims: "100x cheaper" (IAA slide 21); UL $80 CPU against $1.20 GPU (slide 10); IUL "98 per cent cost saving"; BPA "under $60" on 16 GPUs — [IAA 2025](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf); [City AM](https://www.cityam.com/aons-tech-startup-approach-is-redefining-life-insurance/).
- **[S]** FIS critical illness: 95% compute-cost reduction from CPU/AVX, not GPU (section 2).
- **[P]** Moody's AXIS Cloud claims savings of "up to 80% or more"; EGL cites Linux licensing and spot capacity — [AXIS Cloud](https://www.moodys.com/web/en/us/solutions/capital-management/actuarial-modeling/axis-cloud.html); [EGL](https://www.moodys.com/web/en/us/insights/insurance/accelerating-actuarial-modeling-by-modernizing-axis-execution-performance-egl.html).
- **[P]** StrinGaze claims ">50% lower TCO" and "Same close on up to 37% fewer cores" on CPU — [StrinGaze](https://www.stringaze.com/platform/actuarial-intelligence).

### Inferences
- The cost results depend on several things:
  - the CPU baseline (single core, 16 cores, a 176-core VM, or optimised AVX);
  - the price source (Azure against a specialist GPU cloud);
  - whether start-up, transfer and VM boot time are counted;
  - the model's fit (VA and independent paths fit well; ALM and with-profits fit poorly).

  Vendor figures that do not state these conditions cannot be compared.

### Gaps
- No vendor publishes a reproducible cost-per-run methodology.
- WTW's 100x and Aon's 100x figures have no published workload definitions.

---

## 7. Independent or non-vendor evaluations, conference material, regulator or client statements

### Takeaway
There is no truly independent benchmark of any commercial platform. The closest material is:
- conference presentations by consultancies that are also vendors (Milliman, Aon);
- an AAE journal synopsis (Milliman authors);
- an academic GPU-ALM paper (2017, not opened);
- client quotes in vendor press releases (ICICI Prudential).

No regulator statements on platform performance or transparency were found.

### Cited findings
- **[P]** The European Actuary No 43 (Sept 2025), by Grigg, Schuster and Brackett of Milliman, includes a VA benchmark table (mean ms): C# 4,491; C++ 1,775; Julia 1,910; Python 45,637; Rust 14,301. It calls GPUs useful for "simulation of simple equity-linked products", while products with linkages, large state or branching "may not deliver meaningful performance improvements". The synopsis says a longer article will appear in *The Actuary* — [TEA 43](https://actuary.eu/wp-content/uploads/2025/08/TEA-43-Driving-computing-efficiency-in-actuarial-valuation-and-analysis.pdf).
- **[P]** An IAA presentation by Aon LatAm (June 2025) is a generic GPU primer for actuaries: it claims tasks run "100x faster than CPUs" and names Numba, RAPIDS, CUDA and ROCm. There is no platform benchmark — [IACA/IAA, Campa 2025](https://actuaries.org/app/uploads/2025/06/IACA_PPT_Campa_Actuarial_Use_GPU_Technology.pdf).
- **[P]** Actulus (academic and industrial, Danish ATF-funded): 30–65x on a K40 against "single-threaded CPU… production code, running on a single core at 3.4 GHz" (0.75–1.03 products/s against 30–50 products/s), FP64. Kernels were "written, or in some experiments automatically generated, in… F#", with full generation from AML product descriptions as a goal — [NVIDIA blog, 15 Mar 2016](https://developer.nvidia.com/blog/gpus-dsls-life-insurance-modeling/).
- **[S]** An academic paper, "GPU parallel implementation for asset-liability management in insurance companies", Journal of Computational Science (2017), was found in search but not opened (ScienceDirect 403) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S1877750317305495); [ResearchGate](https://www.researchgate.net/publication/316939601_GPU_parallel_implementation_for_Asset-Liability_Management_in_insurance_companies).
- **[P]** ICICI Prudential Life's chief actuary is quoted in the Aon release saying PathWise "will help us to increase our speed and efficiency". Run times "have been demonstrated to be significantly faster", per Aon — [Reinsurance News, 3 Feb 2026](https://www.reinsurancene.ws/leading-indian-life-insurer-to-implement-aons-modelling-platform-pathwise/).
- **[P]** StrinGaze says its benchmarks were "Validated at four life insurers" with anonymised clients and methodology under NDA. This is not independently verifiable — [StrinGaze](https://www.stringaze.com/platform/actuarial-intelligence).

### Inferences
- Any selection should treat all platform speed and cost figures as vendor-reported, and should plan proof-of-concept runs on its own workloads.

### Gaps
- No regulator, rating-agency or audit commentary on these engines was found.
- SOA meeting sessions and Financial Reporter articles on GPU platforms were not located in the time available.
- The SOA 2018 Asia-Pacific session 5b PDF returned 404.

---

## 8. Lessons for building or choosing a programmable platform: patterns that recur across vendors

### Takeaway
Five patterns recur in sources from different vendors:
1. A domain front end plus generated or compiled native code, with no hand-written CUDA in the modeller's workflow.
2. Separation of code, inputs and assumptions, run settings and outputs, with run snapshots and versioning.
3. Execution of compiled models on a separable compute grid or cloud layer.
4. Vectorisation, data restructuring and model-logic efficiency first; GPU only where the workload fits.
5. Code specialised per product or logic type, and data layout and memory management treated as first-class concerns.

### Cited findings

**Front end compiled or transpiled to native code**
- PathWise: formulas, then compile and deploy to GPU [P/S] ([IAA 2025](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf); [DSLFin deck](https://dslfin.org/slides/mohammad-dslfin-actuarial.pdf)).
- Booster: VBA/SQL to C++, and in 2017 to CPU or GPU code [P] ([Booster-FMS](https://kr.milliman.com/en/products/booster-fms); [2017 release](https://en.prnasia.com/releases/apac/Milliman_launches_innovative_GPU_accelerated_computing_software_for_actuarial_modeling-179048.shtml)).
- StrinGaze: "Purpose-built compiler · OmniGraph Scheduler" [P] ([StrinGaze](https://www.stringaze.com/platform/actuarial-intelligence)).
- Actulus: DSL to generated F# GPU kernels [P] ([NVIDIA 2016](https://developer.nvidia.com/blog/gpus-dsls-life-insurance-modeling/)).

**Separation and governance**
- WTW: Code, Input, Run and Output Managers [S].
- AXIS: Basis Reference "Externalize assumptions… Fast switching of the assumptions basis without rebuilding the model" [P] ([Moody's 2022](https://ma.moodys.com/rs/961-KCJ-308/images/PPT_Orlando_Tech%20Update.pdf)).
- Actura: run snapshots of model versions [P] ([Actura](https://acturalab.com/)).
- R3S: Development Manager source control and Workflow Manager API [P] ([RNA](https://www.rnaanalytics.com/software)).
- Integrate: tiered governance [P] ([Integrate brochure](https://edge.sitecorecloud.io/millimaninc5660-milliman6442-prod27d5-0001/media/Integrate/PDFs/Integrate-Brochure.pdf)).

**Control separated from compute**
- Moody's EGL "separates control from compute" in the client's cloud [P] ([EGL](https://www.moodys.com/web/en/us/insights/insurance/accelerating-actuarial-modeling-by-modernizing-axis-execution-performance-egl.html)).
- WTW vGrid [S].
- PathWise GPU grid workers [S].

**CPU efficiency first**
- FIS critical illness: AVX gave 85% runtime and 95% cost reduction, and the hybrid GPU run was slower [S].
- Milliman Korea: 260 h fell to 4.5 h on the same 24 CPU cores before the GPU brought it to 3.5 h. "most… realized by improving the efficiency of the model logic itself" [P] ([An 2018](https://www.actuaries.org.hk/storage/event_doc/2018/TP_AnChihong.pdf)).
- Milliman 2026: "significant performance gains could be achieved just by refactoring the original CPU code" [P].
- StrinGaze: "Speed gains are algorithmic, not hardware-dependent" [P].

**Specialised code per product or logic type**
- Milliman Korea's code organiser [P].
- FIS policy grouping [S].
- Aon's "middleware" claim [P].

**Results and session design**
- Aon computes many result types in one session [P].
- StrinGaze persists intermediate steps for traceability [P].
- StrinGaze keeps IFRS 17 contract-group aggregation in an upper layer separate from the projection engine [P].

### Inferences
- **Saved outer states for nested runs.** No vendor source opened here documents this directly; Aon's "inforce variation" is the closest hint. It should be treated as a design hypothesis supported by the Milliman Korea discussion of outer and inner loops, not as a documented vendor feature.
- For a programmable platform, the evidence favours three things:
  - a typed model representation that can be specialised per product into branch-free kernels;
  - explicit choice of the parallel dimension (policy against simulation) per workload;
  - GPU-resident state, with infrequent or GPU-side portfolio actions.

  Strong CPU SIMD should remain the default back end.

### Gaps
- Commercial internals (IR, caching and memory planning) remain proprietary. All the "lessons" are inferred from marketing-level and conference-level disclosures.

---

## 9. Claim-by-claim check of handover section 4

### Takeaway
Most of the handover's section 4 claims are confirmed or broadly consistent. The material corrections are:
- the 2025 Aon ranges come with no baselines, and "saved outer projection states" is not in the deck;
- PathWise's C++/CUDA generation, "GPU Coordinator" and page 20 are unverified;
- four FIS figures could not be found;
- WTW's "0.1x–10x" is correct as "10x cheaper to 10x more expensive", but the source could only be read as extracts;
- Booster's current page no longer mentions GPU;
- Iris's client figures are confirmed only through secondary sources;
- Numerix/PolySystems pairing has no support.

### Cited findings (status: C = confirmed, X = corrected or qualified, N = could not be verified)

**Aon PathWise**

| Handover claim | Status | Evidence |
|---|---|---|
| GPU-first life platform covering liabilities, assets, nested stochastic, ESG, ALM, dynamic hedging, automation, analytics; large insurer clients | C (vendor) | [Aon page](https://www.aon.com/en/capabilities/strategy-and-technology-group/pathwise-actuarial-software-life-risk-modeling-suite) "GPU-native… pricing, hedging, asset liability management (ALM)"; [City AM](https://www.cityam.com/aons-tech-startup-approach-is-redefining-life-insurance/) "economic scenario generation, capital modeling"; clients ICICI Prudential [P], Kyobo [S], Standard Life Canada [S] |
| 2013 deck: Modeling Studio, C++ GPU code generation, compiled model libraries, GPU Coordinator/grid, Python scripting, Analytics Studio | X / N | Extracts confirm Modeling Studio, "compile and deploy to GPUs", "import model libraries", "add GPU grid workers from the cloud", "generate a sample Python script", Analytics Studio [S]. **"C++ GPU code generation" and "GPU Coordinator" not found**; date and page 20 not checked (dslfin.org unreachable) |
| July 2025: inforce variation 3–20x, enhanced MC 3–80x, projection/results redesign 2–5x, multi-session up to 5x | C, with additions | Slide 23 verbatim [P]. Additions: inforce variation applies to "nested stochastic calculations"; enhanced MC adds "parallelization by policy in addition to paths and shocks"; redesign applies to "certain Monte Carlo simulations"; multi-session "AVAILABLE 2025". **No baselines given**; slide 22 baseline is "throughput per GPU (1.0 in 2011)" |
| Parallel dimensions scenarios/policies/shocks; multiple results in one session; saved outer projection states | C / N | Dimensions and single-session results confirmed [P]. **Saved outer states not stated** in any opened source |
| Unknowns: IR/compiler, recursion, FP32/FP64, cache/memory, custom functions, portability | C (still unknown) | Only precision evidence: "double precision" in slide 10's UL example, not labelled as PathWise |

**FIS Prophet / Insurance Risk Suite**

| Handover claim | Status | Evidence |
|---|---|---|
| CPU/AVX and GPU via looped modules, vectorisation, batches, memory management; restructuring needed | C (S) | "restructure data into vectors" (product page) [S]; "simulation as the loop"; policy grouping [S] |
| Critical illness: 60 products, 900k MPs; 85% runtime, 95% cost from CPU/AVX; GPU overhead made hybrid slower | X | 85% and 95% confirmed [S]; "hybrid… improved runtime, but overall… still slower" [S]. **60 products / 900k not found**; "preparation overhead" wording not seen |
| Annuity SII: 232k MPs, 2,500 scenarios, about 60–75% | C / N | 232,000 MPs, 2,500 scenarios, five products, "GPUs achieved 60–75%" [S]; **metric truncated** |
| UL guarantees: 140k MPs × 32k simulations target; 10k × 16k test; about 97%; T4 constrained against A100 | X / N | 140,000 MPs; A100 on a cut-down 10,000 points × 16,000 simulations; T4 hit memory limits on the full dataset while the A100 handled it [S]. **"32k simulations" and "97%" not found** |
| Component names: Model Developer, libraries, Enterprise Manager | X | Prophet Professional is now "FIS Model Developer" [S]; others not checked |

**WTW RiskAgility FM**

| Handover claim | Status | Evidence |
|---|---|---|
| Code, Input, Run and Output Manager; native C++, embedded projections, external libraries | C / N | The four managers confirmed [S]; **C++, embedded projections and external libraries not verified** (brochure blocked) |
| GPU support for Gen-2 engine announced 30 June 2026; vGrid | C (S) | GlobeNewswire 30 Jun 2026 and re-publications |
| Up to 100x cost saving in initial tests | C (S) | "early testing has implied up to 100x cost savings in some situations"; model types undisclosed |
| November 2025 analysis, GPU 0.1x–10x CPU grid cost | C (S) | Located: "Demystifying life actuarial technology: what you need to know about GPU computing" (wtwco.com, Nov 2025): "between 10x cheaper and 10x more expensive than a CPU grid for a well-built model". Blocked, so extracts only |
| Restrictions on GPU models | N | Not found; WTW says "not all models are better on GPU" [S] |

**StrinGaze**

| Handover claim | Status | Evidence |
|---|---|---|
| CPU-focused; Dynamic Compilation, OmniGraph, Core Affinity; up to 21x | C (vendor) [P] | Baseline is "legacy actuarial platform", "normalised to compute-equivalent cores", four insurers 2025–2026, methodology under NDA |
| Separates modelling and computation from storage; upper-level IFRS 17 aggregation | C / X | Upper-layer CSM/LC/LRC/LIC modules confirmed [P]. "Separation from storage" not explicit on the page read; it does say "Every intermediate measurement step is persisted and queryable" |

**Green13 Iris**

| Handover claim | Status | Evidence |
|---|---|---|
| Low-code; AVX, GPU, grid; 70+ clients in 26 countries | C (S only) | Site unreachable; extracts confirm low-code, AI, AVX, GPU, grid, "over 70 clients… 26 countries" and "thousands of times faster on GPU mode" |
| Same model unchanged across devices | N | Not found |

**Milliman Booster-FMS**

| Handover claim | Status | Evidence |
|---|---|---|
| Separate product from Integrate; 2017 Korea launch with GPU; VBA/SQL to C++ transpilation; parallel over MPs and scenarios | C [P] | 2017 release: "translate and compile Microsoft Excel VBA codes to either CPU or GPU". Current page: VBA/SQL to C++, nodes "by scenario and model point" |
| Current GPU capability | X | **Current page does not mention GPU**; current GPU status unverified |

**KIDI ARK**

| Handover claim | Status | Evidence |
|---|---|---|
| CPU/GPU parallel; ARK Package and ARK Portal; 9 insurers as of January 2024 | C [P] | KIDI Brochure 2024 p.14, verbatim in section 4 |

**Other vendors table**

| Handover claim | Status | Evidence |
|---|---|---|
| AXIS: FormulaLink, DataLink, EnterpriseLink, GridLink; GPU unverified | C; GPU = 2022 prototype only | Moody's 2022 deck; AXIS Cloud; EGL 2026 [P] |
| Integrate: base engine plus cloud and governance layers | C [P] | Brochure; no GPU disclosed |
| R3S: Modeler, reusable calculations, central execution, toolkit, dashboards, workflow | C [P] | RNA page |
| Akur8/Slope acquisition, March 2026 | C (S) | 17 March 2026; to become Akur8 Life |
| Montoux: cloud modelling and automation | C [P] | No GPU disclosed |
| Actura: formulas plus Python/R/C++/JS modules, versioned execution | C [P] | Actura page; "dependency visualisation" seen as "lineage" for reviewers |
| Milliman Opensource Platform System | N | Not opened |
| Data Symphony: Excel, web, API | C [P] | |
| Addactis | N | Not opened |

### Inferences
- The handover's caution about vendor figures is justified. Several of its specific numbers (FIS "60 products / 900k", "32k simulations", "97%") cannot be traced to visible text. They may sit in the blocked PDF and must be re-read there before use.

### Gaps
- Re-open these blocked primaries manually:
  - the [FIS case study PDF](https://www.fisglobal.com/-/media/fisglobal/files/pdf/case-study/insurance-risk-suite-prophet--gpu-cpu-looped-modules-case-study.pdf);
  - the [WTW Nov 2025 article](https://www.wtwco.com/en-au/insights/2025/11/demystifying-life-actuarial-technology-what-you-need-to-know-about-gpu-computing);
  - the [WTW FM brochure](https://www.wtwco.com/-/media/wtw/solutions/products/riskagility-financial-modeler-us.pdf);
  - the [WTW June 2026 release](https://www.globenewswire.com/news-release/2026/06/30/3319423/0/en/WTW-speeds-strategic-life-insurer-decisions-with-addition-of-GPU-support-in-RiskAgility-Financial-Modeller.html);
  - the [DSLFin PathWise deck](https://dslfin.org/slides/mohammad-dslfin-actuarial.pdf);
  - [Green13](https://green13solutions.com/).
