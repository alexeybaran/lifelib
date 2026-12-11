# Requirements a life and reinsurance actuarial modelling platform must meet (regulatory, professional, industry practice), status at 11 December 2026

Method, verification status and limits (read first):
- **Round 1** used web-search snippets only, because the WebFetch tool could not reach bma.bm or naic.org. **Round 2 (verification)** downloaded primary documents with curl into a scratch folder, converted them with pdftotext, and read the relevant sections. Every finding now carries one of these tags:
  - **[VERIFIED – primary]**: wording or section read in the primary document this session.
  - **[SECONDARY]**: from a consultancy, vendor, law-firm or press source, or from a search snippet of a primary source that could not be opened.
  - **[UNVERIFIED]**: from background knowledge, or a snippet that could not be corroborated.
- Primary documents opened in round 2:
  - BMA *Insurance (Prudential Standards) (Class C, Class D and Class E Solvency Requirement) Amendment Rules 2024* (BR 18/2024, 358 pp).
  - BMA *Lapse, Liquidity and Scenario-Based Approach Return – 2024 Completion Instructions*.
  - BMA *Instructions on Asset and Scenario Based Approach-related Approvals* (10 Oct 2024).
  - BMA *2025 Year-End Stress and Scenario Instructions* (12 Dec 2025).
  - BMA *Insights and Reflections on Asset Intensive Reinsurance in Bermuda* (21 Mar 2025).
  - BMA Consultation Paper (Jul 2023).
  - ASOP No. 56 (Doc. No. 195).
  - Federal Reserve SR 26-2 letter and its attachment.
  - PRA SS1/23 (PDF).
  - NAIC "Amendments for the 2026 Valuation Manual" (Attachment Three, 8/13/25, Indiana DOI copy).
- Could **not** be opened in round 2:
  - All content.naic.org documents (Cloudflare challenge, HTTP 403), so the 2026 Valuation Manual text of VM-20, VM-21, VM-22, VM-31, VM-G and GOES is not verified.
  - actuary.org PDFs (bot challenge).
  - EUR-Lex (HTTP 202 challenge), so Directive (EU) 2025/2 dates are not primary-verified.

  Late in round 2, a slow background download completed for IFRS 17 (ifrs.org 2026 HTML edition) and Solvency II Directive 2009/138/EC Arts 121–125 (legislation.gov.uk copy, which is the UK-retained version of the EU text as revised to 2019/2020). Those items are verified below. Art 115, Art 120 and the Delegated Regulation were not obtained. The NAIC detail remains secondary or unverified.
- Classification used: **M** = mandatory (law, regulation, accounting standard or binding professional standard); **P** = common practice or supervisory expectation that is not law; **Pref** = preference or selection criterion.

## 1. Model governance and model risk: what ASOP 56, SR 11-7/SR 26-2, PRA SS1/23, Solvency II internal models, BMA and NAIC PBR require of the modelling system

### Takeaway
None of the binding texts prescribes a technology. They require outcomes that a platform must make provable: fitness for intended purpose, testing and reconciliation to prior runs, output validation, independent challenge, governance and controls, documentation sufficient for a qualified third party, and controlled, logged change.

The most prescriptive text found is the BMA's 2024 SBA rules (in force 31 March 2024). They explicitly require:
- code and system change control ("only edited by authorised parties and changes shall be recorded and auditable");
- a model inventory;
- a model change policy with minor and major changes, where major changes need BMA approval;
- independent validation before first use and at least every three years;
- an annual model review with a change log;
- reporting of results with and without model adjustments;
- vendor-model challenger benchmarking where code is closed;
- a prohibition on outsourcing the running of the SBA model.

Two status changes as of December 2026:
- SR 11-7 was superseded by SR 26-2 on 17 April 2026 [VERIFIED].
- PRA SS1/23 expressly excludes insurers and reinsurers [VERIFIED].

### Cited Findings
**ASOP No. 56, Modeling (US actuaries; M) — [VERIFIED – primary]** [ASB, ASOP No. 56, Doc. No. 195 (PDF)](https://www.actuarialstandardsboard.org/wp-content/uploads/2020/01/asop056_195-1.pdf)
- Adopted by the ASB in December 2019. §1.4: "effective for work performed on or after October 1, 2020."
- §1.2 scope: applies "when, in the actuary's professional judgment, reliance by the intended user on the model output has a material effect". It names "reserving models" and "insurance company financial planning models" as examples. Materiality is assessed per ASOP No. 1 §2.6.
- §3.1.1: when designing, developing or modifying a model, the actuary should confirm its capability is consistent with the intended purpose, considering "the level of detail built into a model", "the dependencies recognized", and "the model's ability to identify possible volatility of output".
- §3.4 (reliance on models developed by others, "such as a vendor"): if the actuary has "a limited ability either to obtain information about the model or to understand the underlying workings", the actuary should disclose the extent of reliance. The actuary should also attempt a basic understanding of intended purpose, general operation, "major sensitivities and dependencies", and "key strengths and limitations".
- §3.6: evaluate and, if appropriate, mitigate model risk. The type and degree of mitigation depends on, among other things, "whether there have been changes to the model or its operating environment" and "the balance between the cost of the mitigation efforts and the reduction in potential model risk".
- §3.6.1 Model Testing. For "a model run or set of model runs generated at one time or over time", testing may include:
  - (a) reconciling input values to source systems and documenting material differences;
  - (b) "checking formulas, logic, and table references";
  - (c) sensitivity testing;
  - (d) "reconciling the output of a model run to prior model runs, given changes in data, assumptions, formulas, or other aspects of the model since the prior model run."
- §3.6.2 Output validation may include back-testing against historical actuals, hold-out data, statistical tests, sensitivity tests, and "comparing model output to those of an alternative model(s)".
- §3.6.3: review by another qualified professional ("may consider").
- §3.6.4: the actuary "should use, or … may rely on others to use, reasonable governance and controls to mitigate model risk."
- §3.7: documentation "in a form such that another actuary qualified in the same practice area could assess the reasonableness of the actuary's work."
- **Verified absence:** the words "reproducibility", "version" and "change control" do not occur in ASOP 56. Reproducibility and version control are implied by §3.6.1(d) (reconciliation to prior runs) and §3.7, not stated.

**SR 11-7 → SR 26-2 (US banks; P for insurers by analogy) — [VERIFIED – primary]** [Federal Reserve SR 26-2 letter, 17 Apr 2026](https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm); [Attachment: Revised Guidance on Model Risk Management](https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf)
- Issued jointly by the Federal Reserve, OCC and FDIC. It "supersedes and replaces SR letter 11-7 … (issued April 4, 2011) and SR letter 21-8". It is "expected to be most relevant to banking organizations with over $30 billion in total assets".
- The attachment says the guidance "does not set forth enforceable standards or prescriptive requirements; accordingly, non-compliance with this guidance will not result in supervisory criticism".
- Generative and agentic AI models are "not within the scope". The principles apply to "traditional statistical and quantitative models and non-generative, non-agentic AI models".
- "Model purpose, together with model exposure, determines model materiality." It retains "effective challenge", a model inventory ("common industry practice"), documentation (including continuity of operations and tracking of recommendations and exceptions) and a section on vendor and third-party products.
- No effective date later than issue was found in the letter. Secondary claims of an effective date in 2027 are **not supported** by the primary text read.
- Original SR 11-7 for reference: [Fed SR 11-7](https://www.federalreserve.gov/supervisionreg/srletters/sr1107.htm).

**PRA SS1/23 (UK banks; P for insurers) — [VERIFIED – primary]** [PRA SS1/23 PDF](https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2023/ss123.pdf); [BoE page](https://www.bankofengland.co.uk/prudential-regulation/publication/2023/may/model-risk-management-principles-for-banks-ss)
- In force from 17 May 2024. §1.2 applies to UK banks, building societies and PRA-designated investment firms with internal model approval, and says "Credit unions, insurers, and reinsurers are not in scope of the MRM expectations in this supervisory statement".
- Footnote 1: the word "banks" is in the title "to make it clear that the expectations do not apply to insurers or reinsurers". Vendors "may find this supervisory statement useful".
- PRA MRM roundtable on AI/ML in the SS1/23 context, November 2025 [SECONDARY]: [BoE](https://www.bankofengland.co.uk/prudential-regulation/publication/2025/november/pra-holds-model-risk-management-roundtable-on-ai).

**Bermuda SBA governance (M for Bermuda long-term insurers using the SBA) — [VERIFIED – primary]**

[BMA, Insurance (Prudential Standards) (Class C, Class D and Class E Solvency Requirement) Amendment Rules 2024, BR 18/2024](https://cdn.bma.bm/documents/2025-07-10-15-35-38-2024-03-28-13-20-55-Insurance-Prudential-Standards-Class-C-Class-D-Class-E-Solvency-Requirement-Amendment-Rules-2024.pdf). Rule 16: "These Rules come into operation on 31 March 2024." The SBA provisions are in the Schedule of Economic Balance Sheet Valuation Principles (headed "Part XXVI" in the PDF), Part 1, paragraphs 28–33, PDF pp. 277–296. Note: these are the Class C/D/E (long-term) rules. Parallel group and other-class rules exist but were not read.

- Para 28(38) documentation: a knowledgeable third party must be able "to understand the design and details of the model". It must include "detail of all key software, external models (including their customisation), data and the reasons for their use", an inventory of model documents, limitations and simplifications, and how the model "interacts with other models (upstream and downstream models) and the end-to-end calculation process".
- Para 28(39): a data policy covering completeness, accuracy (data "free from material errors", consistent over time) and appropriateness, plus conditions on external data.
- Para 28(40) governance and model change:
  - (a) board approval of initial use and major changes;
  - (c) committees that "effectively challenge … model and assumption change approval";
  - (d) at a minimum a model risk management policy, a model change policy and a data quality policy;
  - (e) material changes classified as minor or major. Major changes need "the Authority's prior written approval". Extending scope from standard approach to SBA, even if minor, needs a BMA "no objection";
  - (h) systems, infrastructure and resources must be adequate;
  - (i) "adequate and effective controls … regarding the scenario-based approach model's operation and maintenance";
  - (j) third-party actuarial and investment software may be used, but "outsourcing of the process for running, maintaining and managing the scenario-based approach model and its feeder models is not allowed".
- Para 28(41) model risk management policy:
  - (a) an SBA-specific materiality definition;
  - (c) CRO and CEO attestation, and a model inventory covering SBA models "implemented for use, under development or recently retired" and upstream and downstream feeder models;
  - (d)(ii): "software, computer code, algorithms, mathematical formulas and other information technology systems used to implement the model shall undergo rigorous quality control and change control procedures. Such systems shall only be edited by authorised parties and changes shall be recorded and auditable";
  - (d)(iii)–(iv): testing of "accuracy, … stability and robustness … and analysing how the model responds to various inputs and scenarios", with documented test plans and results;
  - (e): quantify limitations and uncertainties, avoiding "spurious accuracy (e.g., using ranges instead of single-point estimates)";
  - (f): pre-model, in-model and post-model adjustments are documented, monitored and back-tested, and "model results shall be reported … with and without adjustments";
  - (g)(i): independent validation "from those who develop, change, update, run and use the model";
  - (g)(ii): "all scenario-based approach models shall be validated before being used for regulatory reporting and at fixed intervals of at least three years thereafter";
  - (h): model review "no less frequently than annually"; "A log shall be kept listing all model and control updates and changes. Updates considered material shall be subject to testing, and the testing results also captured in the log". Mechanisms must monitor "the aggregate impact of a combination of individually immaterial changes". The model review log is reviewed annually by the Approved Actuary;
  - (i): model risk reporting with tolerance levels and metrics, e.g. models "in use without validation" or "used outside of approved purpose";
  - (j) vendor models: the insurer must obtain developmental evidence, testing results and limitations. "Where third-party/vendor models do not provide complete access to development codes, an insurer shall be able to demonstrate how they obtain confidence … (e.g., through using in-house models for benchmarking and or building challenger models)". It must also have contingency plans if a vendor model "is no longer available or cannot be supported";
  - (k): internal audit review of SBA use and model risk management.
- Para 30 SBA application: approval is needed for insurers registered on or after 1 January 2024, for earlier insurers not yet using the SBA, and for existing users before "material changes … classified as 'major'".
- Correction to round 1: the BMA AIR paper (21 Mar 2025) mentions "prior approval for the use of the scenario-based approach and enhancements to our lapse and expense capital charges" [VERIFIED – primary, [BMA AIR paper](https://cdn.bma.bm/documents/2025-03-21-15-17-21-Insights-and-Reflections-on-Asset-Intensive-Reinsurance-in-Bermuda-21-March-2025.pdf)]. The three-year validation cycle is from para 28(41)(g)(ii), not from the AIR paper.

**Solvency II internal models (EU; M for internal model users) — [SECONDARY]/[UNVERIFIED]**
- Delegated Reg (EU) 2015/35 structure: use test Arts 223–227; statistical quality Arts 228–237; validation Arts 241–242; documentation Arts 243–246; data quality for technical provisions Arts 19–21 [SECONDARY index]: [lawplayer](https://lawplayer.com/eu/act/32015R0035); [EIOPA rulebook, Art 241](https://www.eiopa.europa.eu/rulebook/solvency-ii-single-rulebook/article-5900_fr).
- [VERIFIED – primary, UK-retained copy of the EU text on legislation.gov.uk] Directive 2009/138/EC:
  - Art 121 Statistical quality standards: methods "based on adequate, applicable and relevant actuarial and statistical techniques and … consistent with the methods used to calculate technical provisions"; "Data used for the internal model shall be accurate, complete and appropriate" — [Art 121](https://www.legislation.gov.uk/eudr/2009/138/article/121).
  - Art 122 Calibration: derive the SCR directly from the probability distribution forecast using the Art 101(3) VaR "where practicable" — [Art 122](https://www.legislation.gov.uk/eudr/2009/138/article/122).
  - Art 123 Profit and loss attribution: "review, at least annually, the causes and sources of profits and losses for each major business unit" — [Art 123](https://www.legislation.gov.uk/eudr/2009/138/article/123).
  - Art 124 Validation: "a regular cycle of model validation which includes monitoring the performance of the internal model, reviewing the ongoing appropriateness of its specification, and testing its results against experience", including "an analysis of the stability of the internal model" — [Art 124](https://www.legislation.gov.uk/eudr/2009/138/article/124).
  - Art 125 Documentation: "document the design and operational details of their internal model … the theory, assumptions, and mathematical and empirical bases … any circumstances under which the internal model does not work effectively … document all major changes to their internal model, as set out in Article 115" — [Art 125](https://www.legislation.gov.uk/eudr/2009/138/article/125).
  - Caveat: the EU text may have been amended by Directive (EU) 2025/2 from 30 Jan 2027, which was not checked.
- [UNVERIFIED] Art 115 (model change policy) and Art 120 (use test): pages not obtained.

**NAIC PBR governance (US statutory; M) — mostly [SECONDARY]**
- VM-G applies to point-in-time valuations, not to future PBR projections [SECONDARY]: [AAA PBA Projections Practice Note, Dec 2019](https://actuary.org/wp-content/uploads/2019/12/PBA_Projections_Practice_Note.pdf).
- 2026 VM amendments [VERIFIED – primary list]: APF 2025-11 introduces VM-22 and touches VM-01, VM-22, VM-31, VM-G and VM-V. APF 2025-14 adds VM-31 §3.F.3.f(iii) reporting on waiver of surrender charges. APF 2025-07 removes CSMP for the VM-21 ASPA "as of January 1, 2025" — [NAIC, Amendments for the 2026 Valuation Manual (Attachment Three, 8/13/25), Indiana DOI copy](https://www.in.gov/idoi/files/Changes-for-2026-Valuation-Manual.pdf).
- [UNVERIFIED] VM-G content (board, senior management and qualified actuary responsibilities; internal controls) and VM-31 §3 documentation content. content.naic.org was blocked.

**Professional literature (P) — [SECONDARY]**
- IFoA Model Risk Working Party, "Model Risk: Daring to Open the Black Box" (2015) and "Model risk – illuminating the black box" (BAJ 2017) — [IFoA](https://actuaries.org.uk/document-library/about-us/prizes-and-awards/best-paper-prizes/peter-clark-prize-for-best-paper/model-risk-working-party-paper); [BAJ 2017](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/FD2FD9F9DD86CCB611B4ECEF1421A7AA/S1357321717000150a.pdf/model-risk-illuminating-the-black-box.pdf).
- SOA modelling-controls research: in a Deloitte-run SOA survey, "System Access and Change Control" was the weakest of six governance themes — [SOA 2015](https://www.soa.org/49349b/globalassets/assets/library/newsletters/the-modeling-platform/2015/july/modeling-platform-2015-vol-1-iss-1-perras.pdf); [SOA 2017 report](https://www.soa.org/Files/Research/Projects/2017-01-actuarial-modeling-controls-research-report.pdf).
- SOA Feb 2026 opinion piece on Git-based version control for audit trail and reproducibility — [SOA](https://www.soa.org/communities/emerging-topics/newsletter-articles/2026/february/2026-02-et-cody/).

### Inferences
- The BMA 2024 rules are the strongest explicit legal basis found for platform features: auditable code change by authorised users, a change log, model inventory, minor and major change classification, results with and without overlays, and challenger-model capability when vendor code is closed. Because outsourcing the running of the model is prohibited, a fully managed vendor "black box" service cannot be the operating model for Bermuda SBA. The insurer must run and control it.
- ASOP 56 §3.6.1(d), reconciliation to prior runs, makes analysis-of-change tooling and the ability to re-run prior configurations effectively necessary for US actuaries. Reproducibility itself is an inference, not a word in the standard.
- SR 26-2 moves US bank practice to a non-prescriptive, materiality-based approach. Insurers that copied SR 11-7 frameworks will probably follow, but nothing obliges them.

### Gaps
- The VM-G and VM-31 texts and Solvency II Directive articles could not be opened (content.naic.org, EUR-Lex and legislation.gov.uk were blocked or timed out).
- The BMA group-level and Class 4/3B equivalents of para 28 were not read.

## 2. Bermuda EBS best-estimate liability under the scenario-based approach: prescribed calculations and engine implications

### Takeaway
[VERIFIED – primary] Under para 28 of the EBS Valuation Principles (2024 Amendment Rules, in force 31 March 2024), the SBA BEL is the highest amount of starting assets needed to cover liability cash flows across nine prescribed deterministic interest-rate scenarios: a base scenario plus eight stresses (parallel, peak-and-revert and twists). The projection requires:
- at-least-annual netting of asset and liability cash flows;
- buying and selling at scenario yields, with reinvestment rules by rating and tenor (at least three tenor buckets) and prudent spread grading;
- explicit default and downgrade costs (BMA tables by BSCR rating for tenors of 1–20 years);
- transaction costs and full price impact;
- restrictions on unsellable assets, borrowing and rolling negative cash forward;
- modelling of all optionality and rate-sensitive assumptions in every scenario.

Eligibility needs a Lapse Cost (LapC), a 100% ECR under BSCR lapse up and down stresses, and a liquidity coverage ratio of at least 105%. An annual LLSBA return requires a step-by-step analysis of change on the biting scenario, performed mostly with model runs. The engine needs period-by-period asset–liability interaction, a root-finding solver on starting assets for each of nine scenarios, per-sub-portfolio fungibility handling, and many repeated full runs for the analysis of change, lapse and BSCR stresses, and the year-end stress tests.

### Cited Findings
All findings in this list are from [BMA Amendment Rules 2024 (BR 18/2024)](https://cdn.bma.bm/documents/2025-07-10-15-35-38-2024-03-28-13-20-55-Insurance-Prudential-Standards-Class-C-Class-D-Class-E-Solvency-Requirement-Amendment-Rules-2024.pdf), EBS Valuation Principles para 28 unless stated otherwise. [VERIFIED – primary]
- **28(1)–(6) Eligibility and matching:** insurers may elect the SBA or the standard approach. The BMA may impose either, considering matching, liability optionality and the nature, scale and complexity of the business. Contracts may not be split to achieve eligibility. Portfolios must be "well-matched". Assets must be in the liability currency, or the currency mismatch "hedged and effectively managed".
- **28(7) The nine scenarios:**
  - (a) base (no adjustment);
  - (b) all rates decrease annually to a total decrease of 1.5% in the tenth year, unchanged thereafter;
  - (c) the same as (b) but increasing;
  - (d) decrease to −1.5% in the fifth year, "then back up again by tenth year";
  - (e) increase to +1.5% in the fifth year, then back down by the tenth year;
  - (f) decrease with positive twist: net change after ten years of 1y −1.5%, 10y −1.0%, 30y −0.5% (interpolated);
  - (g) decrease with negative twist: −0.5% / −1.0% / −1.5%;
  - (h) increase with positive twist: +0.5% / +1.0% / +1.5%;
  - (i) increase with negative twist: +1.5% / +1.0% / +0.5%.
- **28(8) Curve construction:** convert initial spot rates to forwards, build future spot curves for years 1, 2, 3 and so on from the forwards, then apply the scenario adjustments.
- **28(9) Projection mechanics:**
  - (a) scenario spot curves plus the assumed spreads per asset class give "yields and prices of each asset at the moment it is purchased or sold";
  - (b) "for each scenario, at least annually within the projections, liability cash-flows shall be compared to asset cash-flows to establish net cash-flows";
  - (c) on a shortfall, "insurers shall sell assets, at the yields prevailing in the scenario at the applicable timestep";
  - (d) on an excess, buy assets at prevailing yields "in accordance with its investment and reinvestment guidelines".
- **28(10) BEL definition:** use the current asset portfolio and reinvestment requirements to find the held assets required under the base scenario, then the revised amount under each stress, and "set the best estimate liabilities to be equal to the highest asset requirement across all scenarios".
- **28(11) Biting scenario and fungibility:** where full fungibility exists, the scenario giving the highest requirement in aggregate (the "biting scenario") may be applied. Blocks cannot be assumed fungible without demonstration and prior written approval.
- **28(12)–(16) Eligible assets:**
  - Acceptable without approval: investment-grade government, municipal and public corporate bonds, and cash.
  - Prior approval: other investment-grade fixed income, including private assets, structured securities (MBS, ABS, CLO), residential and commercial mortgage loans, and IG preferred stock.
  - "Limited basis" assets need approval: below-investment-grade assets, commercial real estate and credit funds. They are capped at 10% of the SBA portfolio "at the time of the calculation, and at each time step within the projections", with any one asset at most 0.5%. They are reviewed annually by the approved actuary and "shall not be sold to meet cashflow shortfalls".
- **28(17)–(19) Long-term investment credit (LTIC):** for liabilities beyond 30 years, non-acceptable assets (e.g. equities) may give a capital adjustment, with BMA approval. The calculation is a second BEL run in which "each year, an annual cohort" of such assets is converted into acceptable assets to cover cash flows 30 years beyond that year. Yields are reduced by about one standard deviation of cumulative return.
- **28(20)–(21) Optionality:** "Optionality and all other rate-sensitive assumptions in both assets and liabilities, shall be modelled under all of the scenario-based approach scenarios". Asset optionality (calls, MBS prepayments) must produce asset cash flows that "appropriately differ between the … scenarios". Prudent assumptions apply where data are insufficient.
- **28(22)–(29) Default and downgrade (D&D) costs:**
  - Projected asset cash flows "shall be reduced by default and downgrade costs".
  - The costs are prescribed by the BMA for assets with public data. Otherwise the baseline is "realised average default losses from past data" plus an uncertainty margin as the downgrade cost.
  - Non-prescribed costs need prior written approval and must be no less than BMA tables for comparable credit quality, with benchmarking.
  - For limited-basis assets the uncertainty adjustment is "no less than one standard deviation of default costs".
  - 28(27): the insurer may need to show that the net investment spread "can be earned over the tenor of the asset".
  - 28(29): the chief actuary and CIO confirm the assumptions.
- **28(30)–(32) Transaction costs and price impact:** best-estimate transaction costs apply to all assets bought and sold in the projection, with prudent adjustments and review by the approved actuary. "For all assets, the full expected price impact of selling or buying the asset shall be reflected". Bid-ask and price-impact calibration is back-tested regularly.
- **28(33) Reinvestment:**
  - purchases must be in line with current asset allocation, ALM and investment policy, and board-approved targets;
  - no bucketing of alternative assets unless shown to be more prudent;
  - assumptions "vary by rating and tenor within each asset class";
  - tenor buckets allowed but "not less than three buckets";
  - prices "in line with the market values as projected under each scenario at a given time step";
  - the grade-in from short-term to long-term spreads is longer when short-term spreads are below long-term spreads;
  - no continuation of current-portfolio outperformance;
  - purchases only from BMA-approved asset categories;
  - the insurer must show its reinvestment strategy gives a more prudent BEL than reinvesting in the existing allocation;
  - material changes to reinvestment strategy need written approval.
- **28(34)–(36) Disinvestment:**
  - sell only to meet liability cash flows not covered by maturities and coupons, but sell where required "to maintain the existing asset allocation within existing duration limits";
  - cumulative D&D costs are reflected in sale proceeds;
  - "negative net cashflows shall not be rolled forward";
  - "use of borrowing is not allowed";
  - "No unsellable assets can be sold": non-public assets and approval-category assets, unless approved as sellable with haircuts, and encumbered assets;
  - simplifications are allowed if assessed as prudent by the CIO and approved actuary;
  - the CIO attests to the reinvestment and disinvestment strategies.
- **28(37) Asset assignment:** assets backing SBA liabilities must be separately identifiable and not pledged elsewhere. No cash-flow fungibility between blocks unless demonstrated (including under severe scenarios such as counterparty default), and never between legal entities.
- **Para 29 Eligibility where policyholder options exist** (the round-1 snippet is corrected here). The insurer must:
  - (i) hold a Lapse Cost (LapC) in the SBA BEL for business written after the Rules came into force: LapC = (Lapse Rate Sigma ÷ BSCR lapse up/down shock) × lapse up/down capital requirement, where the sigma is one standard deviation of historical actual-versus-expected lapse differences, rounded up to the nearest 1%;
  - (ii) pass a 100% ECR under the BSCR lapse up and lapse down stresses (para 44A);
  - (iii) pass a liquidity stress test with a minimum 105% Liquidity Coverage Ratio, defined as Eligible Liquidity Sources ÷ Liability Outflows, with sources and shocks prescribed by the BMA;
  - (v) demonstrate robust ALM, lapse and liquidity management through the CISSA;
  - (vi) file the LLSBA return.

  The 2023 consultation's "binding scenario with base lapse" recalculation ([BMA CP Jul 2023](https://www.bma.bm/viewPDF/documents/2023-07-28-16-11-59-Consultation-Paper---Proposed-Enhancements-to-the-Regulatory-Regime-and-Fees-for-Commercial-Insurers.pdf)) is **not** the final rule.
- **Para 31 Liquidity risk management programme** (SBA users, and standard-approach users with lapse or liquidity exposure): board-approved. It includes a cash needs and sources register, a liquidity buffer, stress scenarios over several horizons (fast-moving and sustained), liquidity reverse stress tests, a contingency plan tested by dry runs, and "appropriate infrastructure and systems to access relevant data".
- **Para 32:** the LLSBA return is filed at least annually. **Para 33:** prior approval is needed for all assets with affiliate, related-party or connected-party exposure, under either the SBA or the standard approach.
- **LLSBA 2024 Completion Instructions** [VERIFIED – primary] [BMA LLSBA 2024 Completion Instructions (Mar 2025)](https://cdn.bma.bm/documents/2025-03-19-11-24-30-Lapse-Liquidity-and-Scenario-Based-Approach-Return---2024-Completion-Instructions.pdf):
  - The final template was published October 2024. It is used for SBA model approval, asset approvals and year-end filings (paras 4–8).
  - Asset reporting is line by line, by class (bonds, alternatives, structured, real estate, infrastructure, CML, RML, derivatives aggregates and open positions, disposed, affiliated and modified assets, and investment and hedging costs) (§B).
  - C.1.1: the SBA risk-free curve is the BMA-published curve or the unadjusted market risk-free curve. All reference curves are required, including inflation and LPI curves.
  - C.1.3: BMA D&D tables cover first-lien bank loans, other bank loans, secured, senior unsecured and subordinated bonds. They give "the expected loss from default and cost of downgrade for different BSCR ratings … for tenors between one and 20 years. For tenors beyond 20 years, the 20-year value should be used."
  - C.1.4: the reinvestment strategy is assumed static per sub-portfolio, with commentary if it varies. Fields include reinvestment split %, BSCR rating, duration, short-term and long-term gross spreads and the transition period.
  - C.1.5: liability inflow and outflow "for each scenario and each sub-portfolio … for each time period".
  - C.1.6 Analysis of change:
    - The analysis of change covers the biting-scenario BEL and the implied SBA spread.
    - It is done per material sub-portfolio, up to ten, with steps in this order: prior period; model changes; unwind (roll curves and asset values forward and show the asset IRR is unchanged before and after the roll-forward); updated risk-free rate; update starting-portfolio asset spreads; update asset portfolio; update target asset allocation; update reinvestment spreads; in-force liability variation; new business; change in biting scenario; other material items (more than 5% of start BEL); closing BEL.
    - Para 47: "The Authority expects most of the analysis to be performed using model runs rather than estimates".
    - Para 48: "An insurer's processes are expected to automatically produce an analysis of change for each sub-portfolio".
    - It is typically annual, and best-endeavours for year-end 2024.
  - C.1.7: mass-lapse breakdown per BSCR Schedule VIIA.
  - C.1.8: liquidity projections (actual, baseline and stressed cash flows) consistent with CISSA/GSSA, with a separate memo on management actions.
- **BMA Instructions on Asset and SBA-related Approvals, 10 Oct 2024** [VERIFIED – primary] [BMA](https://www.bma.bm/viewPDF/documents/2024-10-14-11-21-24-Asset-and-SBA-related-Approvals11-October-2024-FINAL.pdf):
  - Approval is required for non-publicly traded, below-IG, residential and commercial mortgage, structured, alternative, LTIC and affiliated assets, and for their D&D costs "subject to a BMA-prescribed floor".
  - Applications need a memo plus a completed LLSBA. A fee of $20,000 applies per aggregate application.
  - For structured assets in the SBA, insurers must cover callability and prepayments, liquidity and cash-flow modelling, spreads and reinvestment, D&D and fees. Stress testing must include BEL and BSCR impact of downgrades and the risk of SBA ineligibility post-downgrade.
  - "Asset approval applications without an accompanying assessment and application for default and downgrade costs are considered incomplete".
- **BMA 2025 Year-End Stress and Scenario Instructions, 12 Dec 2025** [VERIFIED – primary] [BMA](https://www.bma.bm/viewPDF/documents/2025-12-18-15-00-32-2025-Year-End-Stress-and-Scenario-Instructions-for-Class-4-3B-and-Insurance-Groups.pdf):
  - "Scenario Based Approach liabilities should be revalued reflecting the stressed asset values."
  - Spread stresses (R4, R5) are instantaneous in year 1 and revert to base after the first projection year.
  - Where stresses leave too few SBA-eligible assets, the standard approach is used for the rest without splitting at contract or block level.
  - Risk margin and BSCR are recalculated, and simplifications documented.
- Skadden reports a BMA scenario template for spot curves under the nine scenarios ("May 2026", date unverified) [SECONDARY]: [Skadden](https://www.skadden.com/insights/publications/2025/03/chapter-2-the-bermuda-prudential-solvency-regime).
- Prudent Person Principle consultation, 4 Dec 2024 [SECONDARY, final status unverified]: [BMA CP](https://www.bma.bm/viewPDF/documents/2024-12-11-11-27-51-Consultation-Paper---Proposed-Instructions-and-Guidanceon-the-Application-of-the-Prudent-Person-Principle.pdf).

### Inferences
- Engine implications (interpretation):
  1. Assets and liabilities must be projected together in one loop with at least annual netting, scenario-dependent buy and sell prices, and dynamic liability behaviour.
  2. The BEL needs a solver (e.g. bisection or secant on a starting-asset scaling factor or a cash top-up) for each of nine scenarios and each non-fungible sub-portfolio. It is repeated for the LTIC second calculation, for each analysis-of-change step (about 12 steps on the biting scenario), for BSCR lapse up and down (ECR tests and LapC), and for each year-end stress scenario (R1–R5 and others).
  3. Asset modelling must be at holding level, with rating- and tenor-specific D&D curves to 20 years, call and prepayment behaviour, sellable or unsellable flags, haircuts, limits at every time step (the 10% and 0.5% caps), and encumbrance.
  4. Reinvestment must be by asset class × rating × tenor bucket, with spread grading.
  5. Audit outputs are needed: per-scenario, per-period liability cash flows by sub-portfolio, IRR checks and implied SBA spread.
- The SBA is deterministic, so per-run cost is moderate, but run counts per filing are in the hundreds once sub-portfolios × scenarios × solver iterations × analysis-of-change steps × stresses are combined. That figure is an estimate; no source gives a count.

### Gaps
- The parallel Class 4/3B and Group rules, the 2024/2025 Instructions Handbook (Sections E6, E7, E9), and the BMA D&D table values were not read.
- No 2025–2026 consultation specifically amending para 28 was found. Absence is not confirmed.

## 3. IFRS 17 and US GAAP LDTI computational demands

### Takeaway
Both standards are mandatory where they apply. They need cohort-level grouping, locked-in and current discount curves side by side, roll-forwards (CSM under IFRS 17, net premium ratio under LDTI) with catch-up, analysis-of-change reconciliations, and stochastic fair value for LDTI market risk benefits and IFRS 17 VFA time value. The IFRS 17 paragraphs below are now verified in the 2026 ifrs.org HTML edition. LDTI remains secondary (FASB codification not opened).

### Cited Findings
- [VERIFIED – primary] [IFRS 17, 2026 issued HTML edition (ifrs.org)](https://www.ifrs.org/content/dam/ifrs/publications/html-standards/english/2026/issued/ifrs17.html):
  - **Para 22:** "An entity shall not include contracts issued more than one year apart in the same group."
  - **Para 36:** discount rates reflect "the time value of money, the characteristics of the cash flows and the liquidity characteristics of the insurance contracts" and are "consistent with observable current market prices".
  - **Para 44:** the CSM carrying amount at the end of the period equals the opening amount adjusted for new contracts, "(b) interest accreted … measured at the discount rates specified in paragraph B72(b)", and changes in fulfilment cash flows relating to future service, among other items.
  - **B72:** fulfilment cash flows use current rates (para 36). CSM interest accretion uses "discount rates determined at the date of initial recognition of a group of contracts". CSM adjustments under B96(a), (b) and (d) use rates determined on initial recognition.
  - **B39:** where cash flows "reflect a series of interrelated options that are implicit or explicit … more sophisticated stochastic modelling is likely to be necessary to satisfy the measurement objective".
  - **B48:** stochastic modelling may be more robust than replicating portfolios where cash flows interdepend with asset returns.
  - **B77:** if cash flows are not split by dependence on underlying items, use discount rates appropriate for the whole, "for example, using stochastic modelling techniques or risk-neutral measurement techniques".
  - **Para 104:** the reconciliations in para 101 must separately show changes relating to future service (changes in estimates that adjust the CSM, onerous losses and reversals, and new contracts) and to current service (CSM release, risk adjustment change and experience adjustments).
  - **Para 119:** "An entity shall disclose the confidence level used to determine the risk adjustment for non-financial risk", or, for another technique, "the confidence level corresponding to the results of that technique".
- [SECONDARY] EU carve-out from IFRS 17 para 22 annual cohorts for intergenerationally mutualised and cash-flow-matched contracts. The Commission is to review it "by 31 December 2027" — [EUR-Lex Reg (EU) 2021/2036](https://eur-lex.europa.eu/eli/reg/2021/2036/oj/eng).
- [SECONDARY] Practice on deriving the para 119 confidence level — [Milliman](https://ch.milliman.com/en/insight/ifrs-17-deriving-the-confidence-level-for-the-risk-adjustment-a-case-study-for-life-reinsurers); [KPMG 2023](https://assets.kpmg.com/content/dam/kpmg/xx/pdf/2023/09/isg-real-time-ifrs-17-half-year-reporting-talkbook.pdf).
- [UNVERIFIED] VFA paras 45 and B101–B118, and risk adjustment para 37 and B86–B92: present in the downloaded text but not read this session.
- [SECONDARY] LDTI: the discount rate is an upper-medium-grade yield updated each period through OCI, while interest accretion is locked in at issue. Assumptions are reviewed at least annually, with the net premium ratio recalculated and a catch-up — [KPMG Handbook 2026](https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/long-duration-contracts-targeted-improvement.pdf); [EY Jan 2024](https://ey.com/content/dam/ey-unified-site/ey-com/en-us/technical/accountinglink/documents/ey-tl05073-181us-01-17-2024.pdf); [PwC Viewpoint](https://viewpoint.pwc.com/dt/us/en/fasb_financial_accou/asus_fulltext/2018/asu_201812financial_/asu_201812financial__US/asu_201812financial__US.html).
- [SECONDARY] Market risk benefits (MRBs) are measured at fair value with risk-neutral stochastic scenarios, with own-credit changes in OCI — [SOA eNews Oct 2025](https://www.soa.org/publications/e-newsletters/articles/2025/enews-2025-10-pruthi/). Convergence of the fair value must be checked — [SOA 2019](https://www.soa.org/globalassets/assets/library/newsletters/the-modeling-platform/2019/april/mp-2019-iss9-abate.pdf). Nested cost example: about 2.97 CPU-years for 38,000 VA policies with 1,000 × 1,000 paths — [Gan & Valdez 2018](https://www.mdpi.com/2306-5729/3/3/31).

### Inferences
- Needs: cohort-level cash-flow storage, multiple discount-curve sets per run, a roll-forward subledger, automated analysis-of-change step runs, and stochastic risk-neutral MRB and VFA runs with a convergence check.

### Gaps
- LDTI (ASC 944) primary text not opened. The EU endorsement text (EUR-Lex) was not opened.

## 4. US statutory stochastic requirements: VM-20, VM-21, VM-22, C3 Phase 1/2, GOES

### Takeaway
[VERIFIED – primary list of adopted amendments] The 2026 Valuation Manual includes:
- APF 2025-04, which updates VM-20 §6, §7 and Appendix 1, VM-21 §8 and VM-31 §3 "for the adoption of the Conning-maintained prescribed economic scenario generator" (GOES);
- APF 2025-11, which introduces VM-22 PBR for non-variable annuities;
- APF 2025-10, which changes the VM-20 and VM-21 reinvestment guardrail to "a minimum quality rather than a prescribed quality";
- APF 2025-07, which removes the CSMP option for the VM-21 ASPA as of 1 January 2025.

VM-22 dates (optional 1 Jan 2026, mandatory 1 Jan 2029), GOES scenario counts and the C3 Phase 1/2 changes remain [SECONDARY] because content.naic.org was blocked.

### Cited Findings
- [VERIFIED – primary] The amendment list above, adopted by the Life Insurance and Annuities (A) Committee on 14 July 2025, pending Executive (EX) Committee and Plenary on 13 Aug 2025 — [NAIC Attachment Three via Indiana DOI](https://www.in.gov/idoi/files/Changes-for-2026-Valuation-Manual.pdf).
- [SECONDARY] GOES was adopted in August 2025, effective 1 Jan 2026 for VM-20, VM-21 and VM-22. Non-prescribed generators are allowed within VM conditions — [Moody's (vendor)](https://www.moodys.com/web/en/us/insights/insurance/moodys-axis-support-for-naic-goes.html). GOES is a custom calibration of Conning GEMS, with monthly prescribed files — [Conning](https://www.conning.com/software-and-services/naic-goes); [NAIC scenario files](https://naic.conning.com/scenariofiles).
- [SECONDARY, proposal] APF 2025-14 GOES implementation: "the 200 scenarios (12 or 50) subset selected from the 10,000 scenarios". C3 Phase I and II move to GOES for year-end 2026. C3 Phase II proposed to drop reliance on CTE(98) — [NAIC APF 2025-14](https://content.naic.org/sites/default/files/inline-files/2025-14-L%20GOES%20implementation%20proposal%20combined%20(1).pdf). Note: the verified 2026 VM list numbers a different item 2025-14 (VM-31 waiver of surrender charges). The GOES file's "2025-14-L" label may be a separate (C3/RBC) numbering series. **Check this.**
- [SECONDARY] VM-22: optional 1 Jan 2026, mandatory 1 Jan 2029. Stochastic reserve is a CTE 70 of the greatest PV of accumulated deficiencies, with a deterministic option, and the SERT and demonstration tests — [Milliman](https://www.milliman.com/en/insight/vm-22-readiness-key-consideration); [Milliman](https://www.milliman.com/en/insight/principle-based-reserves-and-capital-for-non-variable-annuities-where-are-we); [EY](https://www.ey.com/en_us/insights/insurance/navigating-vm-22-key-considerations-in-data-technology-and-processes). The AAA practice note on VM-22 (Sep 2026, reflecting the 2026 VM) exists but could not be opened — [AAA](https://actuary.org/wp-content/uploads/2026/09/Life-Practice-Annuity-Principle-Based-Reserves-Under-VM-22.pdf).
- [SECONDARY] VM-21 CDHS: E-factor of 5%–100%, and a hedge strategy in place for at least three months before it can reduce the CTE — [AAA Oct 2025](https://actuary.org/wp-content/uploads/2025/10/Life-Webinar-VM31Update.pdf); [NAIC IP 159](https://content.naic.org/sites/default/files/inline-files/159_a.pdf).
- [SECONDARY] VM-20 §7 asset modelling: prescribed default costs and spreads, and grading to ultimate by projection year 4 — [SOA FR 2018](https://www.soa.org/49375c/globalassets/assets/library/newsletters/financial-reporter/2018/march/fr-2018-iss112-slutsker-kehrberg-nicholsen.pdf). The reinvestment guardrail is in VM-20 §7.E.1.g and VM-21 §4.D.4.b [VERIFIED – section refs from the NAIC list].
- [UNVERIFIED] VM-21 aggregate reserve = stochastic reserve (CTE 70) + ASPA. C3 Phase 2 uses CTE 98.

### Inferences
- The platform needs GOES scenario-file ingestion and subset selection, CTE 70 (and CTE 98 for C3) aggregation, greatest PV of accumulated deficiency per scenario, hedge (CDHS) simulation with possible nested Greeks, and VM-22 exclusion-test workflows.

### Gaps
- The 2026 VM-20, VM-21 and VM-22 text, adopted GOES scenario counts and C3 instructions (content.naic.org 403).

## 5. Solvency II and similar regimes: stochastic best estimate, SCR, ORSA, proxies and LSMC, nested stochastic

### Takeaway
[SECONDARY] Directive (EU) 2025/2 applies from 30 January 2027. Small and non-complex undertakings may value life guarantees deterministically. Large life insurers remain on market-consistent stochastic best estimates with SCR revaluations and multi-year ORSA projections, which in practice requires proxy models or nested stochastic. EUR-Lex could not be opened, so dates are not verified in primary text.

### Cited Findings
- [SECONDARY] Directive (EU) 2025/2 was published in the OJ on 8 Jan 2025. Transposition is by 29 Jan 2027, with application from 30 Jan 2027 — [Deloitte LU](https://www.deloitte.com/lu/en/Industries/insurance/research/solvencyii-amendments-guide); [William Fry](https://www.williamfry.com/knowledge/solvency-ii-reform-key-changes/). EIOPA completed its review mandate on 15 Jul 2026 — [EIOPA](https://www.eiopa.europa.eu/eiopa-completes-solvency-ii-review-mandate-final-guidelines-and-draft-technical-standards-revised-2026-07-15_bg). The amending Delegated Regulation is reported as (EU) 2026/269 of 18 Feb 2026 [single secondary source] — [Forvis Mazars](https://www.forvismazars.com/group/en/insights/latest-insights/solvency-ii-revision).
- [SECONDARY] SNCUs may use deterministic valuation of life options and guarantees, and run the ORSA every two years — [Deloitte LU](https://www.deloitte.com/lu/en/our-thinking/future-of-advice/solvency-ii-review-2025.html).
- [SECONDARY] UK PRA SS5/24 (funded reinsurance; current version Oct 2025) requires recapture modelling under stress, look-through collateral stress and SCR modelling of recaptured assets — [BoE SS5/24](https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2025/ss524-october-2025.pdf).
- [SECONDARY] SOA 2023 on nested stochastic: cloud helps, but "the cost can often be prohibitive", and approximations are the usual answer — [SOA 2023](https://www.soa.org/globalassets/assets/files/resources/research-report/2023/predictive-analytics-and-machine-learning.pdf).
- [UNVERIFIED] Directive Art 77, Delegated Reg Arts 22–34 (methods, management actions, policyholder behaviour), Art 56 (simplifications), EIOPA technical provisions guidelines.

### Inferences
- Needs: market-consistent ESG ingestion (often 1,000–5,000 paths, from practice, not sourced), dynamic policyholder behaviour and management actions per path, around 10–30 shock revaluations, LSMC or proxy fitting and validation, and ORSA projections with nested or proxy best estimates.

### Gaps
- Primary Solvency II text not opened (EUR-Lex challenge; legislation.gov.uk timed out).

## 6. ALM and investment calculations, and asset-modelling granularity

### Takeaway
[VERIFIED – primary for Bermuda] Regulatory asset-modelling granularity is set most explicitly by the BMA:
- holding-level asset reporting (LLSBA §B);
- reinvestment by asset class × rating × tenor (at least three buckets);
- D&D tables by BSCR rating and tenor (1–20 years);
- asset optionality modelled per scenario;
- caps on limited-basis assets at every time step;
- sellability, haircuts and encumbrance;
- currency matching or hedging;
- transaction costs, price impact and back-tested bid-ask.

Risk metrics such as key-rate duration, DV01 and CS01 are industry practice, not regulation, except that the LLSBA asks for modified duration per reinvestment asset type.

### Cited Findings
- [VERIFIED – primary] BMA para 28(6), (9), (12)–(16), (20)–(37), and LLSBA C.1.1–C.1.4 (see section 2): "Asset Duration (in Years) … modified duration … If effective duration is used … due to model limitations, please note this" — [LLSBA instructions](https://cdn.bma.bm/documents/2025-03-19-11-24-30-Lapse-Liquidity-and-Scenario-Based-Approach-Return---2024-Completion-Instructions.pdf). Para 31: liquidity reverse stress tests and a cash needs and sources register — [BMA Rules 2024](https://cdn.bma.bm/documents/2025-07-10-15-35-38-2024-03-28-13-20-55-Insurance-Prudential-Standards-Class-C-Class-D-Class-E-Solvency-Requirement-Amendment-Rules-2024.pdf).
- [VERIFIED – primary] The BMA AIR paper notes that the 2024 changes "have had a substantial impact on the TAR for asset-intensive reinsurers" — [BMA, 21 Mar 2025](https://cdn.bma.bm/documents/2025-03-21-15-17-21-Insights-and-Reflections-on-Asset-Intensive-Reinsurance-in-Bermuda-21-March-2025.pdf).
- [SECONDARY] NAIC VM-20 §7 prescribed spreads and defaults. VM-22 needs granularity for disinvestment, collateral and default assumptions — [Milliman VM-22 asset playbook](https://www.milliman.com/en/insight/practical-playbook-vm-22-stochastic-asset-modeling).
- [SECONDARY] PRA SS5/24: look-through collateral and recapture modelling — [BoE](https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2025/ss524-october-2025.pdf).

### Inferences
- Common practice (P, not sourced to regulation): cash-flow matching and gap analysis, effective duration and convexity, KRD/DV01/CS01, strategic asset allocation optimisation, dynamic hedge simulation, multi-currency with FX hedges, CSA collateral modelling, and ABS/CLO cash-flow engines.

### Gaps
- No regulatory text prescribing KRD or CS01, and no ALM platform survey found.

## 7. Industry surveys and practitioner guidance on platform requirements and selection

### Takeaway
[SECONDARY] Recurring themes: efficiency and shorter close, automation, a single source of truth for data, run times (many models over 24 hours), and cloud cost predictability. Approximation and proxies are the standard answer to nested runtime. GPUs help only a subset of workloads.

### Cited Findings
- [SECONDARY] PwC 2025: efficiency was the top driver (94%, up from 77%); more than 55% lack a single source of truth for data; more than 60% lack sufficiently automated workflows — [PwC 2025](https://www.pwc.com/gx/en/industries/financial-services/assets/2025-pwc-actuarial-modernization-survey.pdf).
- [SECONDARY] Milliman Market Practice Survey 2025 (Irish life insurers): over 50% of companies run models in under 24 hours including shocks, some exceed 72 hours, and 18% use a fast close — [Milliman Nov 2025](https://media.milliman.com/v1/media/edge/images/millimaninc5660-milliman6442-prod27d5-0001/media/Milliman/PDFs/2025-Articles/11-10-25_Milliman-Market-Practice-Survey-2025_Actuarial-Modelling.pdf).
- [SECONDARY] KPMG 2026 activity analysis (40–60 FTE hours per close cycle, snippet only) — [KPMG](https://kpmg.com/kpmg-us/content/dam/kpmg/pdf/2026/before-you-modernize.pdf). Moody's (vendor) on cloud run-time and cost variance — [Moody's](https://www.moodys.com/web/en/us/insights/insurance/accelerating-actuarial-modeling-by-modernizing-axis-execution-performance-egl.html).
- [SECONDARY] SOA 2016 model efficiency (cloud and GPU most promising; actuarial plus technical approaches) — [SOA](https://www.soa.org/globalassets/assets/Library/Newsletters/The-Modeling-Platform/2016/april/mp-2016-iss3-dardis.pdf). IAA 2025 GPU presentation — [IAA](https://actuaries.org/app/uploads/2025/08/July_2025_IAALS_GPU_Presentation.pdf). InsuranceERM 2025: GPUs give large gains for a limited set of applications — [InsuranceERM](https://www.graemegroup.org/wp-content/uploads/2025/06/InsuranceERMs-Actuarial-Modelling-Special-Report-2025.pdf).
- [SECONDARY] Milliman 2025 VM-22/GOES readiness survey — [Milliman](https://www.milliman.com/en/insight/milliman-vm-22-goes-readiness-survey-2025).

### Inferences
- Selection criteria (Pref, synthesised): close-window run time including stresses; predictable compute cost; calculation transparency; audit trail; data integration; scenario and assumption management; results store with analysis of change; elasticity; and agility for new regimes. "Open versus closed code" carries regulatory weight in Bermuda: para 28(41)(j) requires challenger or benchmark models when vendor code is not fully accessible [VERIFIED].

### Gaps
- No 2025–2026 WTW, Oliver Wyman or Deloitte platform-selection survey was retrieved.

## 8. Numerical requirements: precision, tolerances, reproducibility, simplifications

### Takeaway
[VERIFIED – primary for ASOP 56 and BMA] No standard or regulation read mandates a floating-point format. ASOP 56 frames accuracy through intended purpose, materiality, testing and validation, and weighs mitigation cost against model-risk reduction (§3.6(e)). The BMA requires prudent, documented simplifications, quantification of model uncertainty "avoiding spurious accuracy", tolerance levels for model risk reporting, and a 5% of BEL materiality threshold for itemising analysis-of-change items. Bit-level reproducibility is not stated anywhere read. It is an inference from audit-trail, reconciliation and change-log requirements.

### Cited Findings
- [VERIFIED – primary] ASOP 56 §1.2 (materiality per ASOP 1 §2.6), §3.6(e) (cost/benefit of mitigation), §3.6.1(d) (reconcile to prior runs), §3.6.2(e) (compare to alternative models) — [ASOP 56](https://www.actuarialstandardsboard.org/wp-content/uploads/2020/01/asop056_195-1.pdf).
- [VERIFIED – primary] BMA para 28(41)(e)(i) "avoid spurious accuracy (e.g., using ranges instead of single-point estimates)". 28(41)(i)(iii): tolerance levels "reviewed periodically". 28(33)(b) and 28(35): simplifications allowed only if demonstrated prudent. 28(33)(e)(iv): departures "demonstrated to be of immaterial impact" — [BMA Rules 2024](https://cdn.bma.bm/documents/2025-07-10-15-35-38-2024-03-28-13-20-55-Insurance-Prudential-Standards-Class-C-Class-D-Class-E-Solvency-Requirement-Amendment-Rules-2024.pdf). LLSBA C.1.6: material items are those over 5% of start-of-period BEL. Most analysis-of-change steps should use model runs. The unwind step must show unchanged asset IRR — [LLSBA](https://cdn.bma.bm/documents/2025-03-19-11-24-30-Lapse-Liquidity-and-Scenario-Based-Approach-Return---2024-Completion-Instructions.pdf).
- [VERIFIED – primary] SR 26-2: rigour "commensurate with model complexity and materiality" — [SR 26-2 attachment](https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf).
- [SECONDARY] VM-21 E-factor of 5%–100% for imperfect hedge modelling — [AAA Oct 2025](https://actuary.org/wp-content/uploads/2025/10/Life-Webinar-VM31Update.pdf). Solvency II SNCU deterministic option — [Deloitte LU](https://www.deloitte.com/lu/en/our-thinking/future-of-advice/solvency-ii-review-2025.html).
- [SECONDARY] Floating-point non-associativity makes parallel reductions order-dependent — [arXiv 2408.05148](https://arxiv.org/pdf/2408.05148); [NVIDIA CUDA floating point](https://docs.nvidia.com/cuda/archive/12.9.2/floating-point/index.html). A low-confidence 2026 preprint reports 8 distinct results in 200 double-precision reduction runs — [arXiv 2606.16059](https://arxiv.org/pdf/2606.16059).

### Inferences
- Requirements to put in a selection matrix: reproducibility to a documented tolerance across reruns and hardware; an optional deterministic (fixed-order) mode for audit re-performance; and a solver tolerance on the SBA BEL that is explicit and small relative to the materiality thresholds. Double precision is practice, not mandate. Single-precision GPU use would need validation evidence of immaterial impact.

### Gaps
- No regulator or auditor numeric tolerance for actuarial models was found.

## 9. Data, security and operations: lineage, access, SOX, EUC, orchestration, DR, cloud and residency

### Takeaway
[VERIFIED – primary for BMA] The BMA SBA rules require:
- a data policy (completeness, accuracy, appropriateness, external-data justification, documented data controls) under para 28(39);
- adequate systems and infrastructure under 28(40)(h);
- access-restricted, auditable code changes under 28(41)(d)(ii);
- documentation of upstream and downstream model interactions and end-to-end processes under 28(38)(k);
- vendor contingency plans under 28(41)(j)(i)(j);
- no outsourcing of running the model, with oversight of any existing outsourcing under 28(40)(j);
- liquidity data infrastructure under 31(xiii).

SOX 404 and the NAIC Model Audit Rule add financial-reporting controls [SECONDARY]. DORA, PRA outsourcing and cyber codes remain [UNVERIFIED].

### Cited Findings
- [VERIFIED – primary] BMA paras 28(38)(k), 28(39), 28(40)(h)–(j), 28(41)(d)(ii), 28(41)(j)(i)(j), 31(xiii) — [BMA Rules 2024](https://cdn.bma.bm/documents/2025-07-10-15-35-38-2024-03-28-13-20-55-Insurance-Prudential-Standards-Class-C-Class-D-Class-E-Solvency-Requirement-Amendment-Rules-2024.pdf).
- [VERIFIED – primary] SR 26-2: documentation supports "continuity of operations", and there is a section on vendor and other third-party products — [SR 26-2 attachment](https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf).
- [SECONDARY] SOX 404 is non-prescriptive and relies on PCAOB guidance. The Model Audit Rule and SOX actuarial controls include end-user computing — [CAS (Marlo)](https://casact.org/sites/default/files/document/marlo_1.pdf); [AAA Model Audit Rule](https://www.actuary.org/content/model-audit-rule). Access and change control is the weakest area in SOA surveys — [SOA 2015](https://www.soa.org/49349b/globalassets/assets/library/newsletters/the-modeling-platform/2015/july/modeling-platform-2015-vol-1-iss-1-perras.pdf).
- [UNVERIFIED] EU DORA (Reg (EU) 2022/2554, applying from 17 Jan 2025); EIOPA cloud outsourcing guidelines; PRA SS2/21; BMA Operational Cyber Risk Management Code; Bermuda PIPA.

### Inferences
- Platform needs: role-based access with segregation of duties; immutable run records; lineage metadata from input extract to reported figure; orchestration with restart; DR with documented RTO and RPO; region-pinned cloud for residency; and the ability for the insurer itself to run and maintain the model, which the BMA requires.

### Gaps
- No current auditor publication on actuarial platform controls was found. DORA, PRA and BMA cyber details were not verified.

## 10. What each requirement implies for the calculation engine (summary table)

### Takeaway
The table maps verified (V), secondary (S) and unverified (U) requirements to engine capabilities. The BMA SBA is the most demanding verified source for asset–liability interaction, solver use and change control. US PBR, LDTI and Solvency II drive stochastic and nested volume, but their texts were only secondary-verified this session.

### Cited Findings
| Requirement (source, status) | Asset–liability interaction per period | Solver on starting assets | Number of runs (per filing or close) | Nested / stochastic needs | Reproducibility and audit re-run | Change control |
|---|---|---|---|---|---|---|
| BMA SBA BEL, para 28(7)–(11) (V) | Yes: at least annual netting, buy and sell at scenario yields, 28(9) | Yes: highest asset requirement across 9 scenarios, 28(10), per non-fungible sub-portfolio | 9 scenarios × sub-portfolios × solver iterations; plus LTIC second run, 28(18) | Deterministic only | Analysis of change "using model runs rather than estimates"; IRR check in unwind (LLSBA C.1.6) | Major changes need BMA approval; minor-to-SBA scope extension needs a no-objection, 28(40)(e); 30(1)(iii) |
| BMA reinvestment and disinvestment, D&D, costs, 28(22)–(36) (V) | Rating × tenor reinvestment (≥3 buckets); unsellable assets; no borrowing; no negative cash roll-forward; caps at every time step | Inside the same solver loop | — | — | CIO and chief actuary attestations, 28(29), 28(36) | Material reinvestment strategy change needs written approval, 28(33)(i) |
| BMA eligibility, para 29 (V) | Lapse up and down BSCR stresses on the SBA model | Re-solve under stresses | LapC plus ECR lapse up and down plus LCR liquidity stress | — | — | — |
| BMA analysis of change (LLSBA C.1.6) (V) | — | Re-solve at each step | About 12 steps × up to 10 sub-portfolios, annual | — | Automated per sub-portfolio (para 48) | Model-change step itemised; items over 5% of BEL itemised |
| BMA year-end stress (Dec 2025) (V) | SBA revalued on stressed assets; spread shock in year 1 then revert | Re-solve per stress | One per stress scenario (R1–R5 and others) | — | Simplifications documented | — |
| BMA model risk management, 28(38)–(41) (V) | — | — | Validation before use and at least every 3 years; annual review | — | "changes shall be recorded and auditable"; review log; results with and without overlays | Only authorised parties edit code; model inventory; challenger model if vendor code closed |
| ASOP 56 §3.6–3.7 (V) | — | — | Sensitivity runs; comparison to prior runs | — | Reconcile to prior runs, §3.6.1(d); documentation to qualified-actuary standard | Changes since prior run explained |
| SR 26-2 (V; banks, P for insurers) | — | — | Materiality-tiered | — | Documentation for continuity; inventory | Materiality-tiered |
| NAIC VM-21 / VM-22 / GOES (S) | Yes: asset model with reinvestment guardrail (VM-20 §7.E.1.g, VM-21 §4.D.4.b — V for section refs) | No (CTE of deficiencies) | Hundreds to 1,000+ scenarios (GOES subset; count S) plus CTE 98 for C3 | CDHS hedge simulation; Greeks may need inner valuations | VM-31 reporting (S) | VM-31 model change disclosure (U) |
| LDTI MRB fair value (S) | Optional | No | Risk-neutral sets per valuation, plus analysis-of-change steps | Nested if MRB is projected (planning, hedging) | Convergence evidence | SOX / Model Audit Rule (S) |
| IFRS 17 GMM/VFA (V for paras 22, 44, B72, B39, 104, 119) | For VFA underlying items | No | Annual cohorts (para 22); current and locked-in curves (B72); analysis-of-change steps per close | Stochastic "likely to be necessary" for interrelated options (B39) | Reconciliations, paras 101 and 104 | — |
| Solvency II internal model, Arts 121–125 (V, UK-retained text); best estimate, SCR, ORSA (S/U) | Yes, for with-profits and management actions | No | Base plus about 10–30 shocks; proxy fitting and validation sets; annual P&L attribution (Art 123) | ORSA projections of a stochastic best estimate imply nested runs or proxies | Regular validation cycle incl. stability analysis (Art 124); documentation (Art 125) | Major changes documented per Art 115 (Art 125; Art 115 itself U) |

### Inferences
- From the verified sources, an engine that will be judged against Bermuda SBA requirements must provide:
  - an integrated asset–liability cash-flow loop at holding level;
  - an embedded, tolerance-controlled solver;
  - batch orchestration for about 100–1,000 deterministic solves per filing (an estimate);
  - automated analysis of change;
  - immutable, attributable code and assumption versions;
  - with-and-without-overlay reporting;
  - challenger-model capability.
- US PBR and LDTI add the stochastic and nested scale dimension.

### Gaps
- The scenario-count and run-volume entries for NAIC, IFRS 17 and Solvency II are not primary-verified.
- Run-count estimates for the SBA are interpretation, not sourced.
