# R1 — Bermuda EBS requirements for the ALM model (long-term commercial insurers)

**Status:** research note, 2026-12-01. Feeds `ARCHITECTURE.md` §4.7 and choices C14, C16, C17, C18.
**Scope:** Class C, D and E (long-term) insurers. The Group rules are parallel, but this note uses the legal-entity texts.

## 0. Conventions and what was read

* **Tags.** `[V: Sx ref]` means the statement was **verified** in source `Sx` at the place given. The source list (§9) gives the URL for every source, and the quotations are copied from the text I extracted. `[U]` means **unverified**: it is an inference, a reading of my own, or something I could not open. `[I]` marks **my interpretation** of verified text, where the text does not say it in so many words.
* **Primary texts actually opened.** All of these were downloaded from `www.bma.bm/viewPDF/documents/...` on 2026-12-01. `cdn.bma.bm` refused direct fetches (proxy 403), but the same files are served under `www.bma.bm`.
  * The **consolidated C/D/E Rules** (BMA consolidation of 20 Oct 2026). Schedule XXVI applies to Class D/E and Part XXVI of Schedule XIII to Class C. The two texts are identical in the paragraphs used here.
  * **BR 18/2024** (the 2024 amending Rules).
  * The **2025 Year-End LT Instructions Handbook** (19 Dec 2025), compared against the 2024 edition.
  * The **LLSBA 2025 Completion Instructions**.
  * The **BMA Default and Downgrade Cost workbook** (18 Feb 2026).
  * The **SBA Scenario Template – Projected Yield Curves** (6 May 2026).
  * The **Guidance Note for the Statutory Reporting Regime** (Mar 2024).
  * **CP1** (24 Feb 2023). It is a proposal and is used only for context.
  * The **2025 Stress & Scenario instructions**, the **Asset/SBA approvals instructions** (Oct 2024), and the BMA's **quarterly regulatory updates** from Q4 2025 to Q3 2026.
* **Not found or not used.**
  * I found no stand-alone "Guidance Note on the Scenario-Based Approach" and no BMA SBA Q&A. The SBA guidance sits in Handbook section E and in the LLSBA instructions.
  * I did not read CP2 (July 2023). It is not on the current BMA listing.
  * I used no secondary (consultancy, SOA or IFoA) sources.
  * As of 1 Dec 2026 I found no 2026 year-end Handbook.
* **Check of the prior design note.**
  * Its citations of ¶28(7)–(11) and ¶28(33)–(37) match the C/D/E text.
  * Its Handbook "E8–E12" points also match: spread calibration, D&D on receipts and sale proceeds but not on t0 or purchase prices, and transaction costs.
  * It cited the Group rules and the 2024 Handbook. This note re-establishes every point from the C/D/E Rules and the 2025 Handbook.

## 1. Technical provisions; standard approach versus SBA

* **TP = BEL + RM, computed separately** unless TP-as-a-whole applies. [V: S1 Sch.XXVI ¶10(2)] The BEL is the probability-weighted PV of cash flows within the contract boundaries. [V: S1 ¶15–16] There is **no surrender-value floor**. [V: S1 ¶35(4); S6 ¶253]
* **Standard approach (SA).** It discounts at BMA-prescribed risk-free curves with an illiquidity adjustment. The BMA publishes these curves on its website and updates them quarterly. If a currency has no published curve, the insurer applies under §6D. [V: S1 ¶27(1)–(3)]
* **Who may use the SBA.** The election covers "some or all of long-term business", subject to ¶28 and ¶29(1). [V: S1 ¶28(1)] The BMA may also impose either approach. [V: S1 ¶28(2)–(3); S3 E1]
  * **Prior approval** is needed for new users and for major model changes. [V: S1 ¶30(1); S3 E5]
  * **No splitting** of policyholder contracts to gain eligibility. [V: S1 ¶28(4)]
  * Portfolios must be **well-matched** [V: S1 ¶28(5); S3 E4], and assets must be in the liability currency or the mismatch hedged. [V: S1 ¶28(6)]
  * **Lapse eligibility.** Either there are no policyholder options, or the following conditions hold [V: S1 ¶29]:
    * a **Lapse Cost (LapC)** is held inside the SBA BEL for business written after the Rules came into force;
    * **ECR ≥ 100%** under the BSCR lapse-up and lapse-down stresses;
    * **LCR ≥ 105%** (eligible liquidity sources ÷ liability outflows, as prescribed by the BMA);
    * CISSA evidence;
    * LLSBA reporting.
  * LapC formula: "(Lapse Rate Sigma ÷ BSCR lapse up down shock) × Lapse up down capital requirement". [V: S1 ¶29(2)(i)D] Lapse Rate Sigma is one standard deviation of actual-versus-expected lapse rates, rounded up to 1%.
  * I did not find the prescribed LCR sources and shocks. LLSBA §F collects only internal liquidity data. [U]

## 2. SBA mechanics

* **Nine scenarios.** [V: S1 ¶28(7)]
  * (a) base: "No adjustment to the rates";
  * (b)/(c) ∓1.5% reached in year 10, then unchanged;
  * (d)/(e) ∓1.5% at year 5, "then back … by tenth year";
  * (f)–(i) twists anchored at the 1y, 10y and 30y spots, reached after ten years, e.g. (f) −1.5/−1.0/−0.5%.
* **Path construction.** "(a) convert initial spot rates to the corresponding forward rates; (b) build spot rate curves at future years … using the forward rates; (c) apply adjustments … to the spot rate curves". [V: S1 ¶28(8)]
* **Interpolation details**, from the BMA template ReadMe [V: S5 ReadMe notes 1–5; checked numerically on sheets Base and Scen_1–3]:
  * linear interpolation across calendar years and between anchor tenors;
  * constant after Y10;
  * tenors beyond 30y take the 30y stress;
  * **no zero floor**;
  * "the same principles apply to the actual time step (e.g., monthly)";
  * the template compounds annually.
* **Risk-free curve.** Either the BMA curve or the market risk-free curve "with no adjustments", kept **flat beyond the last traded tenor**. [V: S3 E9.1–9.2] Spreads are measured against the chosen curve. [V: S3 E9.4]
  * A per-asset **spread adjustment** is solved so that PV equals the actual market value, and "must be used … throughout the SBA projections". [V: S3 E9.5]
  * LLSBA asks for a "UFR", which is inconsistent with E9.2 for market curves. [V: S4 D.2 ¶34] It is presumably relevant only to BMA-published curves. [U]
* **Projection loop.** [V: S1 ¶28(9)]
  * Prices and yields are computed at purchase or sale from the scenario spot curve plus the assumed spreads.
  * "at least annually … liability cash-flows shall be compared to asset cash-flows".
  * Shortfalls: "sell assets, at the yields prevailing in the scenario at the applicable timestep".
  * Excess: purchase assets "in accordance with its investment and reinvestment guidelines".
  * **No step is prescribed beyond "at least annually".** LLSBA asset projections are reported monthly or quarterly. [V: S4 §E ¶55]
* **The requirement.** [V: S1 ¶28(10)]
  * "use the current asset portfolio and reinvestment requirements … to determine the amount of held assets required to cover liability cash-flows under the base scenario";
  * do the same under each stress;
  * "set the best estimate liabilities to be equal to the highest asset requirement across all scenarios".
  * The BEL is the **market value** of the initial asset requirement in the worst scenario. [V: S3 D29.11: "market value of the SBA initial asset requirement in the worst scenario (i.e., the SBA BEL)"]
  * The text never says "least"; "required" is read as the minimum sufficient amount. [I]
  * Assignment: "different approaches may be used to assign assets", in line with the ALM programme. [V: S1 ¶28(37)(d)]
* **Fungibility and aggregation.**
  * "For sets of liabilities where full fungibility exists, insurers may apply the scenario that produces the highest asset requirement in aggregate". [V: S1 ¶28(11)]
  * Blocks are not fungible unless this is demonstrated *and* the BMA has given prior written approval.
  * Fungibility is tested under severe scenarios and is **limited to the legal entity**. Separate collateral accounts require approval. [V: S1 ¶28(37)(e)–(f)]
  * Sub-portfolios are reported separately; fungible blocks may be reported as one. [V: S4 ¶35–36]
* **Horizon.** The projection must reach full run-off of the liability cash flows. No truncation is stated. [I, from ¶28(10) and ¶16(1)]

## 3. Asset modelling under the SBA

* **Eligible assets.** [V: S1 ¶28(12)–(17)]
  * Acceptable: IG government, municipal and public corporate bonds, and cash.
  * Prior approval needed: other IG fixed income, e.g. private assets, MBS/ABS/CLO, residential and commercial mortgage loans, IG preferreds.
  * "Limited basis": BIG assets, CRE and credit funds. These are capped at **≤10% of the SBA portfolio "at the time of the calculation, and at each time step within the projections"**, with ≤0.5% per asset. They "shall not be sold to meet cashflow shortfalls". [V: S1 ¶28(16)]
  * LTIC: non-acceptable assets (e.g. equities) may back cash flows beyond 30y. This gives a capital credit, *not* a lower BEL. It requires a separate BEL run with annual cohort conversion and a one-standard-deviation yield haircut. [V: S1 ¶28(17)–(18)]
  * Delinquent or "troubled or challenged" assets are excluded. [V: S3 E6.2]
  * The limits are "not a target". [V: S3 E6.6]
* **Default and downgrade (D&D) costs.**
  * Projected asset cash flows "shall be reduced by default and downgrade costs". [V: S1 ¶28(22)–(23)]
  * Annualised BMA costs are converted to cumulative loss rates, and "the same loss rate applies to all cashflows within a given period". [V: S3 E10.3]
  * The full cumulative impact applies "when an asset is held to maturity and when it is sold". [V: S3 E10.4]
  * They do **not** affect the t0 market value or reinvestment purchase prices; they **do** reduce sale proceeds. [V: S3 E10.5; S1 ¶28(34)(c)]
  * Cumulative losses must be non-decreasing, and a negative implied spread is capped. [V: S3 E10.6–10.7]
  * **Tables.** [V: S8 sheet "D&D Costs"; S4 ¶38–41]
    * Five asset types: 1st-lien bank loans, other bank loans, secured, senior unsecured and subordinated bonds.
    * Eight ratings, AAA … CC/C.
    * Years 1–20, held flat afterwards [S3 E10.18].
    * Two components: expected loss and cost of downgrade.
  * **Time index.** The BMA example uses "Year (For initial assets: Projection year; For reinvestment assets: Since purchase)". The cumulative haircut is 1−(1−c_t)^t; for example, BBB t=2 gives 0.62%. Sale proceeds are the no-default price × surviving nominal. [V: S8 "Simplified Example"]
  * **Downgrade phase-in** applies to business in force on 31 Dec 2023: 20/40/60/80/100% for valuation dates in 2024/25/26/27/28+. The default component applies in full. [V: S3 E10.8–10.11]
  * Issuer ratings are used, not issue ratings. [V: S3 E10.13]
  * Own assumptions, required for structured assets, mortgages and private credit, are floored at senior-unsecured corporate costs. For structures the floor applies at tranche level. [V: S3 E10.16–10.17; S1 ¶28(24)–(26)]
  * Local-currency government debt rated AA- or better carries zero cost. [V: S3 E10.20]
* **Optionality.** Asset calls and prepayments must "appropriately differ between the … scenarios". [V: S1 ¶28(20)–(21)]
* **Derivatives.**
  * They must be risk-mitigating and approved. "dynamic hedging is not allowed in the SBA, namely daily or intra-day hedging". [V: S3 E8]
  * The insurer must demonstrate "sufficient liquidity and collateral to meet all expected collateral demands in all SBA scenarios". [V: S3 E8.3f(iii)]
  * Hedge replacement may happen at most monthly. [V: S3 B4.8(b)]
* **Reinvestment.** [V: S1 ¶28(33)]
  * Purchases follow the current allocation, the ALM and investment policy, and board targets.
  * Assumptions vary "by rating and tenor within each asset class", with **≥3 tenor buckets**.
  * Prices follow "market values as projected under each scenario".
  * Short-to-long spread grade-in is prudent (longer when short-term spreads are below long-term).
  * No assumed outperformance.
  * Purchases only from approved categories.
  * The strategy must be shown more prudent than reinvesting in the existing allocation.
  * Grading applies to in-force *and* reinvestment assets, and sale prices use graded spreads. [V: S3 E12.3, new in 2025: absent from the 2024 Handbook]
  * No leverage and no credit for active management. [V: S3 E12.1–12.2]
* **Disinvestment.** [V: S1 ¶28(34)]
  * "(a) assets shall only be sold for purposes of meeting excess liability cashflows …;
  * (b) … insurers **shall** sell assets, where required, to maintain the existing asset allocation within existing duration limits;
  * (c) … default and downgrade costs … reflected in the sale proceeds;
  * (d) negative net cashflows shall not be rolled forward;
  * (e) use of borrowing is not allowed;
  * (g) No unsellable assets can be sold". Unsellable assets are non-public assets, approval-requiring assets and encumbered assets, unless approved as sellable "with appropriate haircuts".
  * Prudent simplifications are allowed. [V: S1 ¶28(35)]
  * Management actions **do not** apply to reinvestment or disinvestment. [V: S1 ¶22(4)]
  * LLSBA disinvestment rule codes include: "1 and above" priority, "O- … performs an optimisation (e.g., minimise realised gains/losses)", "P- … proportionate". [V: S4 ¶32]
* **Transaction costs.** [V: S1 ¶28(30)–(32); S3 E11]
  * Best-estimate costs apply to *all* buys and sells, including the full price impact and fees.
  * Bid-ask spreads grade from current to long-term levels.
  * Spreads are "effective", reflecting position size; "spreads that explicitly vary based on the quantities sold/bought" are permitted.
  * Illiquid assets cost no less than comparable liquid ones.

## 4. Liability side under the SBA

* **Rate sensitivity.** "Optionality and all other rate-sensitive assumptions in both assets and liabilities, shall be modelled under all of the scenario-based approach scenarios". [V: S1 ¶28(20)] Policyholder behaviour must also be analysed across economic scenarios. [V: S1 ¶23(3)–(4)] CP1 stated the intent: "dynamic lapses should be captured". [V: S7 §2.4, proposal text]
* **Discretionary benefits.** Where discretionary benefits depend on assets, the BEL is based on the assets held, with future asset allocation following the management-action rules. [V: S1 ¶24] This is the case that needs **two-way coupling** (crediting from portfolio yield). [I]
* **Expenses.** All expense types are included, with inflation. For the SBA, investment expenses are "based on the costs associated with the insurer's actual investment portfolio". [V: S1 ¶17(1),(5)] LLSBA collects investment-management fees as a % of market value by asset type. [V: S4 ¶32]
* **Lapse cost.** LapC is added to the SBA BEL (see §1). The AoC "BEL excludes the LapC adjustment". [V: S4 §D.6]
* **Management actions** (¶22) are allowed on the liability side, e.g. crediting changes. They are excluded for reinvestment and disinvestment.

## 5. Risk margin

* "RM = CoC Σ_{t≥0} ModECR_t / (1+r_{t+1})^{t+1}" [V: S1 ¶36(4)]
  * ModECR_t is "the projected ECR at time t, for the insurance, credit, operational and material, non-hedgeable market risks only … at the valuation date (t=0), and annually thereafter until all insurance obligations have been settled".
  * r is the BMA risk-free curve **without** the illiquidity adjustment.
  * It is computed on the same principles as the ECR, net of reinsurance, and aggregated separately for the LT and GB books. [V: S1 ¶36(5)–(7)]
* **CoC = 6%.** [V: S6 ¶256] Market risk is excluded "except where non hedgeable market risk is material (for example for variable annuity products)". Diversification is allowed. [V: S6 ¶257]
* **Projection method.** Full projection of the BSCR is not mandatory [V: S6 ¶262]. Accepted proxies [V: S6 ¶266–270] are:
  * approximating sub-risks (as in the BMA RM calculator);
  * scaling by the ratio of future to current BEL, or another driver;
  * a single-step modified-duration approach;
  * RM as a % of BEL, as a last resort.
* **Transitionals.** During the BSCR transitional period, project both old-basis and new-basis BSCRs and apply each year's transitional weights. [V: S3 C1.iii] The LT lapse/expense transitional may be frozen at its valuation-date value. [V: S1 Sch.I ¶20; S3 D29.48–52]

## 6. BSCR for long-term insurers

* **Structure** (Schedule I, D/E, "new basis"). [V: S1 Sch.I ¶17–20]
  * BSCRCorr = Basic BSCR + operational risk + regulatory adjustment + LAC of TP + LAC of deferred tax.
  * Basic BSCR aggregates three modules with correlation matrix A:
    * Market: fixed income, equity, interest/liquidity, currency, concentration;
    * Credit;
    * LT: mortality, stop-loss, riders, morbidity, longevity, VA, plus **lapse** (¶34A) and **expense** (¶34B), phased in by LT_TransitionalFactor (10% in 2024, rising 10 points a year to 100%).
  * The interest/currency correlation parameter A = 0 when the shock-based interest-rate charge is driven by the up shock. [V: S1 ¶19]
  * An overall TransitionalFactor also applies (70% in 2025, 80% in 2026). [V: S1 Sch.I ¶1]
* **Interest rate (option 2, shock-based).** [V: S1 Sch.I ¶24; S3 D19.10, C30]
  * C = max{max(Shock_Down, Shock_Up) − OffSet_ScenarioBased, 0}, where OffSet = min(0.5·(BEL_Worst − BEL_Base), 0.75·C_WithoutOffset).
  * Assets and BEL are revalued under per-currency up/down shock vectors (Table 3B / Schedule XXIII). Liability cash flows that depend on rates "need to be projected (re-evaluated) under the stress scenarios". [V: S3 C30.iii]
  * SBA simplification: users "may calculate the capital charge … based on shocks to the balance sheet as if the base scenario had been applied", with the offset computed from the unshocked worst minus base. [V: S3 C30.1g]
  * Hence **BEL under shocked t0 curves is required**: either all nine paths or the base path only. [I]
  * Once option 2 is chosen, the insurer cannot go back to option 1 without approval. [V: S3 D19.1] Option 1 is duration-based. [V: S1 Sch.I ¶4]
* **Lapse (¶34A) and expense (¶34B).**
  * Charge = max(0, ΔNAV) using EBS-basis post-stress BEL. Lapse covers up, down and mass lapse, by region, with mass lapse averaged over NoOffset and FullOffset by homogeneous risk group. [V: S1 ¶34A–34B; S3 D29]
  * SBA options: apply each lapse stress "under the SBA base scenario". [V: S3 D29.23/26/33] With approval, mass lapse may use modified discounting at the implied SBA yield or the book yield. [V: S3 D29.8–16]
  * I found no SBA simplification for expense risk. [U]
* **Other shock-based charges.** Currency (¶25) and equity (¶22) revalue assets and liabilities under instantaneous shocks.
* **Factor-based charges.** Fixed income, concentration, credit, mortality, longevity and morbidity are factor-based on BSCR-rating and asset-class exposures, NAAR or BEL. [V: S1 ¶21, ¶26–32]
* **Management actions** are allowed only in the shock-based components and only after the instantaneous shock. [V: S3 B5.9–5.10]

## 7. Projection of the EBS at future dates

* **No regulatory rule requires SBA BEL to be computed by full nesting at future dates.** [I: none found in S1, S3, S6]
* Future capital enters through:
  * the **RM** (annual ModECR_t until run-off, with proxies accepted per §5);
  * the **CISSA**: "A forward-looking analysis of the risks … over its planning horizon … and still meet regulatory capital requirements". [V: S1 Schedule of Commercial Insurer's Solvency Self Assessment (CISSA), item 7, PDF p.152] No method is prescribed.
* **Stress testing.** Asset values and liability cash flows are recalculated under each stress. "The Scenario-Based Approach liabilities should be revalued reflecting the stressed asset values"; "The Risk Margin and BSCR should be recalculated … Where simplifications are made these should be documented". [V: S9 §A p.2]
* **SBA application stresses** [V: S3 E5.6h]:
  * credit spread plus mass lapse, with spreads widened in year 1 only;
  * a one-notch downgrade, repriced on the lower curve. Any shortfall of eligible assets moves business to the SA **without splitting contracts or blocks**;
  * no reinvestment into limited-basis assets.
* **Roll-forward.** The BMA's own convention, in the AoC "Unwind" step, rolls curves forward using "Forward Rates implied by the Start of Period Spot Curves". The asset IRR stays unchanged, and D&D factors are reset to end-of-period values. [V: S4 §D.6]

## 8. Recent and pending changes (2023–2026)

| Date | Change | Source |
|---|---|---|
| 24 Feb 2023 (CP1), Jul 2023 (CP2) | SBA, lapse/liquidity, RM, §6D proposals | [V: S7; CP2 cited in S4 ¶2, not read] |
| 31 Mar 2024 | BR 18/2024 in operation: new Sch. XXVI (¶27–37 incl. SBA, LapC, liquidity), lapse/expense charges, §6D schedule XXV | [V: S2 ¶16] |
| YE 2024–2028 | Downgrade-cost phase-in 20%→100% (in-force 31/12/2023) | [V: S3 E10.8] |
| YE 2024–2033 | LT_TransitionalFactor 10%→100% | [V: S1 Sch.I ¶20] |
| Oct 2024 / Mar 2025 / 23 Dec 2025 | LLSBA template; 2024 and 2025 instructions (2025 adds SBA AoC, per-scenario asset projections; YE2025 best endeavour) | [V: S4 ¶3–4, ¶54] |
| 19 Dec 2025 | 2025 LT Handbook (adds E12.3 spread grading) | [V: S3; S10] |
| 18 Feb 2026 | D&D cost workbook republished | [V: S8; S11] |
| Feb 2026 | C/D/E Amendment Rules 2025: Asset and Liability Statement (public disclosure) | [V: S12] |
| 6 May 2026 | SBA projected-curve template | [V: S5; S11] |
| 9 Jun 2026 (pending) | Prudent Person Principle: stakeholder response; Code/Group-rules amendments consulted to 27 Jul 2026 | [V: S13; S11] |
| 20 Oct 2026 | Consolidated Rules, "no changes" | [V: S14] |

I found no SBA-mechanics change after the 2025 Handbook up to the Q3 2026 regulatory update. The 2026 year-end Handbook had not been seen as of 1 Dec 2026. [U]

## 9. Sources (all accessed 2026-12-01)

| ID | Document | URL |
|---|---|---|
| S1 | Insurance (Prudential Standards) (Class C, D and E Solvency Requirement) Rules 2011, BMA consolidation. Sch.XXVI ¶28 at PDF pp.434–442 (Part XXVI, Class C: pp.349–357); ¶29 p.451; ¶36 p.456; Sch.I ¶24 p.51, ¶34A p.72 | https://www.bma.bm/viewPDF/documents/2026-10-20-16-39-07-Insurance-Prudential-Standards-Class-C-Class--D-and-Class-E-Solvency-Requirment-Rules-2011.pdf |
| S2 | C/D/E Amendment Rules 2024, BR 18/2024 | https://www.bma.bm/viewPDF/documents/2026-09-04-13-06-17-Insurance-Prudential-Standards-Class-C-Class-D-Class-E-Solvency-Requirement-Amendment-Rules-2024.pdf |
| S3 | 2025 Year-end Long-Term Instructions Handbook (§E pp.268–291; D19 pp.213–221; D29 pp.249–257; C30 pp.150–151; B4–B5 pp.23–27) | https://www.bma.bm/viewPDF/documents/2025-12-19-15-00-17-2025-Year-end-Long-Term-Instructions-Handbook.pdf |
| S3a | 2024 edition (comparison only) | https://www.bma.bm/viewPDF/documents/2024-12-02-12-56-21-2024-Year-end-Long-Term-Instructions-Handbook.pdf |
| S4 | LLSBA Return – 2025 Completion Instructions | https://www.bma.bm/viewPDF/documents/2025-12-23-11-29-23-Lapse-Liquidity-and-Scenario-Based-Approach-Return---Completion-Instructions.pdf |
| S5 | SBA Scenario Template Example – Projected Yield Curves (xlsx) | https://www.bma.bm/viewPDF/documents/2026-05-06-14-44-27-SBA-Scenario-Template-Example---Projected-Yield-Curves.xlsx |
| S6 | Guidance Note for Statutory Reporting Regime (Mar 2024) | https://www.bma.bm/viewPDF/documents/2024-03-28-14-21-58-Guidance-Note-for-Statutory-Reporting-Regime-.pdf |
| S7 | CP: Proposed Enhancements to the Regulatory Regime and Fees for Commercial Insurers (24 Feb 2023) | https://www.bma.bm/viewPDF/documents/2023-04-12-14-51-37-Consultation-Paper---Proposed-Enhancements-to-the-Regulatory-Regime-and-Fees-for-Commercial-Insurers.pdf |
| S8 | Default and Downgrade Costs for the SBA (xlsx) | https://www.bma.bm/viewPDF/documents/2026-02-18-15-15-44-Default-and-Downgrade-Costs-for-the-Scenario-Based-Approach.xlsx |
| S9 | 2025 YE Stress and Scenario Instructions, Class C/D/E | https://www.bma.bm/viewPDF/documents/2025-12-19-15-36-02-2025-Year-End-Stress-and-Scenario-Instructions-for-Class-C-D--E.pdf |
| S10 | Q4 2025 Regulatory Update | https://www.bma.bm/viewPDF/documents/2026-02-12-09-45-52-Q4-2025-Regulatory-Update.pdf |
| S11 | Q1, Q2 and Q3 2026 Regulatory Updates | https://www.bma.bm/viewPDF/documents/2026-04-30-16-27-04-Q1-2026-Regulatory-Update.pdf ; …/2026-07-21-10-26-19-Q2-2026-Regulatory-Update.pdf ; …/2026-10-23-11-39-08-Q3-2026-Regulatory-Update.pdf |
| S12 | C/D/E Amendment Rules 2025 (Asset and Liability Statement) | https://www.bma.bm/viewPDF/documents/2026-02-18-16-19-08-Insurance-Prudential-Standards-Class-C-Class-D-and-Class-E-Solvency-Requirements-Amendment-Rules-2026.pdf |
| S13 | Stakeholder Letter, Prudent Person Principle (9 Jun 2026) | https://www.bma.bm/viewPDF/documents/2026-06-09-09-46-24-Stakeholder-Letter---Consultation-Paper---Proposed-Instructions-and-Guidance-on-the-Application-of-the-Prudent-Person-Principle.pdf |
| S14 | Notice – Consolidated Prudential Standard Rules (21 Oct 2026) | https://www.bma.bm/viewPDF/documents/2026-10-20-16-41-05-Notice---Consolidated-Prudential-Standard-Rules.pdf |
| S15 | Instructions on Asset and SBA-related Approvals (10 Oct 2024) | https://www.bma.bm/viewPDF/documents/2024-10-14-11-21-24-Asset-and-SBA-related-Approvals11-October-2024-FINAL.pdf |

## 10. Rules → calculation-graph requirements

The status column assesses ARCHITECTURE v0.2: **H** handles, **P** handles partially, **W** handles wrongly, **O** omits.

| # | Rule | The graph must | Block | Status |
|---|---|---|---|---|
| G1 | ¶28(7)–(8), S5 | Build 9 deterministic paths from forward-implied future spot curves plus additive shifts (linear in years; anchors 1/10/30y; flat after Y10; >30y uses the 30y stress; no floor), at monthly resolution | scenariolib prescribed paths → Market[k,u] | P (the count is right; construction unspecified) |
| G2 | E9.1–9.2 | RFR choice; flat beyond the last traded tenor | marketlib | O |
| G3 | E9.4–9.5 | Calibrate a per-asset spread adjustment at t0 to the actual MV; carry it through all paths | assetlib + marketlib calibration step | O |
| G4 | E12.3, ¶28(33)(e)(iv) | Spread curves graded short→long per path per month, for in-force and reinvestment assets; sale prices use graded spreads | marketlib spread roles; V[i,u] on path | O |
| G5 | ¶28(9), ¶28(34)(d)–(e) | Per-step cash test after permitted sales (sell at scenario prices to cover the shortfall; no negative carry; no borrowing). Annual is the regulatory minimum; monthly is a modelling choice and is stricter | Portfolio trial predicate | H (monthly; state the choice) |
| G6 | ¶28(10)–(11), ¶28(37) | Keep the **vector** of requirements per (block, k); max within a block; biting scenario over an *approved* fungible set; sum across blocks; never cross entities | Regulatory BEL; fungible blocks | P (max only; vector not kept) |
| G7 | ¶28(10)(a), ¶28(37)(d), D29.11 | Requirement = t0 MV of assets assigned *from current holdings* under a declared assignment rule, capacity-limited | Regulatory/Portfolio assignment | P ("b × opening mix" is one admissible rule) |
| G8 | ¶28(22)–(26), E10, S8 | Cumulative D&D survival factor[type, rating, year]; existing assets indexed by projection year, reinvestments by year since purchase; multiply receipts **and sale proceeds**, not t0 MV or purchase price; phase-in by **valuation year** and vintage (in force on 31/12/2023); floors; issuer ratings; sovereign exemption | creditlib tables; assetlib R and sale-value V | P ("applied once" to receipts only) |
| G9 | ¶28(30)–(32), E11 | Transaction cost on every buy and sell; bid-ask graded over time; optionally size-dependent | portfoliolib trade costs | P (proportional only) |
| G10 | ¶28(33) | Reinvestment candidates per path by class × rating × ≥3 tenor buckets, approved classes only, priced at path market values | Assets candidates (C7), Strategy | H (concept) |
| G11 | ¶28(34)(b),(g), ¶28(16)(f) | Instrument flags sellable/unsellable and haircut; **mandatory allocation/duration rebalancing sales**; limited-basis assets never sold for shortfalls | Strategy rules; assetlib attributes | O |
| G12 | ¶28(16)(a),(d) | Check limited-basis ≤10% of the portfolio and ≤0.5% per asset at t0 and every step | Trial diagnostics/predicate | O |
| G13 | E8, B4.8, ¶28(20)–(21) | Collateral and VM under path curves inside trials; no dynamic hedging; path-dependent asset receipts (calls, prepayments) | Portfolio collateral; FlowBook | P |
| G14 | ¶28(20), ¶23, ¶24 | Liability flows respond to the path (dynamic lapse); asset-dependent crediting needs a liability state inside the trial | Liabilities[k] | P (one-way only) |
| G15 | ¶17(5) | Investment expense proportional to the trial's holdings | Portfolio trial | O |
| G16 | ¶29(2)(i) | Reported BEL = SBA BEL + LapC, where LapC needs the BSCR lapse up/down charge | Regulatory ordering | O |
| G17 | ¶29(2)(ii)–(iii) | ECR ≥100% under lapse stresses; LCR ≥105% | Regulatory checks | O |
| G18 | Sch.I ¶24; C30.1f–g | BEL (all paths, or the base path only) under per-currency up/down shocked t0 curves; offset from BEL_worst − BEL_base | BSCR interest-rate module | O |
| G19 | ¶34A–34B; D29 | Liability-variant SBA reruns (lapse up/down/mass; expense) **sharing path asset economics**; NoOffset/FullOffset by homogeneous risk group; base-scenario option | BSCR LT module; Path[k] reuse | O |
| G20 | Sch.I ¶21–27 | Asset exposures by BSCR rating/class for the factor charges; FX and equity shocked values | Results / BSCR | P |
| G21 | ¶36; S6 ¶256–270 | RM: 6% CoC; annual ModECR_t (insurance, credit, operational; market risk only if non-hedgeable); BMA RF curve; transitional weights; proxies permitted | RiskMargin | H |
| G22 | ¶27; E5.6h(ii)3 | Standard-approach BEL as fallback and for non-eligible blocks; no contract splitting | Regulatory | O |
| G23 | S4 §D.6, §E; E4.3 | Retain per-path diagnostics: asset sales, peak accumulated shortfall, reinvestment share, implied SBA spread, asset projections | Results | O (`min_cash` only) |
| G24 | S9; E5.6h | Stress variants (spread shock in year 1 then reversion; one-notch downgrade with repricing; no limited-basis reinvestment) re-run the SBA, RM and BSCR | Scenarios/credit variants | O |

### Draft assumptions: verdicts

| Draft assumption | Verdict |
|---|---|
| Nine paths | **Confirmed** [¶28(7)]. The construction details in G1 must be added. |
| Requirement = least funding with no borrowing in any month | **Partly confirmed.** "Required … to cover", no negative carry and no borrowing are verified. "Least" and "monthly" are the model's choices (the regulatory minimum is annual comparison). Funding must be drawn from current holdings, and the feasibility test must also cover unsellable assets and the 10%/0.5% limits. |
| Predetermined (non-optimising) inner strategy | **Predetermined: confirmed** (¶22(4), ¶28(33)–(34), E12.2). **Non-optimising: refuted as a regulatory requirement.** An optimising sale-selection rule is a recognised option (LLSBA code "O"). The rules also *require* rebalancing sales. Both can break C18's monotonicity. |
| Max over paths within a fungible block | **Confirmed**, with the default reversed: blocks are non-fungible unless the BMA approves; the scope is the legal entity at most; separate collateral accounts are not fungible. |
| RM = CoC on projected capital for non-hedgeable risks | **Confirmed.** 6%; ModECR = insurance + credit + operational + *material* non-hedgeable market risk; BMA risk-free curve without the illiquidity adjustment; proxies allowed. |
| One-way liability coupling acceptable for v1 | **Conditionally confirmed.** It is acceptable where liability flows depend on the path but not on the portfolio (fixed-rate MYGA, payout annuities). It is not acceptable where crediting or discretionary benefits depend on the assets held (¶24). Investment expenses (¶17(5)) are portfolio-dependent in any case; they can be modelled on the asset side. |

**Effect on PLAN §2.1.** At one valuation point, the stressed SBA reruns needed are:

* interest rate up and down;
* lapse up, lapse down and mass lapse;
* expense;
* LapC, which reuses the lapse runs.

The cost is about 9 + 2 + 3 + 9 = 23 path-solves with the base-scenario simplifications, against 9 × 7 = 63 without them. That is a multiplier of about **2.6× to 7×** on the base BEL, before the RM projection and before any per-homogeneous-risk-group NoOffset runs. [I]

## 11. Open questions for a practitioner or the BMA

1. Is proportional scaling of the current portfolio ("b × opening mix") an accepted ¶28(37)(d) assignment rule? How is the surplus outside the assigned slice treated?
2. Is the requirement defined as the infimum over feasible funding amounts? What if feasibility is not monotone (lot sizes, rebalancing, volume-dependent costs, LLSBA "O" sale rules)?
3. In multi-currency blocks, do the nine shifts apply simultaneously to every currency's curve? Are FX rates held flat along SBA paths?
4. If a limited-basis asset share rises above 10% during a projection because other assets were sold, what happens: model failure, forced reallocation, or haircut?
5. How do practitioners compute mass-lapse NoOffset by homogeneous risk group when the SBA BEL is a pooled asset requirement?
6. Is there a base-scenario simplification for the expense-risk post-stress BEL? Is "ECR ≥100% under lapse stresses" computed with a full BSCR rerun?
7. Within a projection year at a monthly step, how should the D&D cumulative factor be interpolated? E10.3 says "same loss rate … within a given period". (C16: book values are needed only for D29.13 option B and for reporting.)
8. Where are the eligible liquidity sources and shocks for the LCR of ¶29(2)(iii) prescribed?
