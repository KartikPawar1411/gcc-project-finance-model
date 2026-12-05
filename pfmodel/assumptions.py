"""Model inputs, the assumption register and the data-source register.

Every input lives in `Assumptions`. Every field is classified in ASSUMPTION_REGISTER as
  PUBLIC  - a publicly reported fact about a comparable project / the market,
  BENCH   - a market benchmark derived from public data,
  ILLUS   - an illustrative modelling assumption (NOT transaction data).

Project Rimal is HYPOTHETICAL. No figure here is the financing term of a real transaction.
Units: USD millions unless stated; rates are annual decimals.
"""
from dataclasses import dataclass, field, fields, replace
from datetime import date


@dataclass(frozen=True)
class Assumptions:
    # --- Project & timing ---------------------------------------------------------------
    project_name: str = "Project Rimal Solar PV IPP (hypothetical)"
    country: str = "Kingdom of Saudi Arabia"
    capacity_mwac: float = 1500.0
    dc_ac_ratio: float = 1.30
    financial_close: date = date(2027, 1, 1)
    construction_quarters: int = 8
    ppa_term_years: int = 25          # term runs from SCHEDULED COD; delays eat into it
    merchant_tail_years: int = 0      # optional operations after PPA expiry (re-contracted / extension)
    merchant_price_usd_mwh: float = 11.60

    # --- Revenue ------------------------------------------------------------------------
    tariff_usd_mwh: float = 14.50     # flat, USD-denominated, paid in SAR at the 3.75 peg
    tariff_escalation: float = 0.0
    specific_yield_kwh_kwp: float = 2450.0   # P50 net yield (bifacial + single-axis tracker)
    availability: float = 0.99
    degradation: float = 0.004        # per year, compounding, stepped annually from COD
    seasonality: tuple = (0.22, 0.28, 0.27, 0.23)  # share of annual energy by calendar quarter
    curtailment_pct: float = 0.0      # share of energy curtailed by the grid operator
    deemed_energy_share: float = 1.0  # share of curtailed energy paid as deemed energy under the PPA

    # --- Operating costs (real 2027 USD, escalated) ---------------------------------------
    om_usd_per_kwac: float = 4.5      # O&M contract incl. module cleaning, per kWac per year
    insurance_pct_epc: float = 0.0030
    land_lease_usd_m: float = 0.40
    spv_admin_usd_m: float = 1.20
    opex_inflation: float = 0.020
    sustaining_capex_usd_per_kwac: float = 0.50
    inverter_replacement_usd_m: float = 18.0
    inverter_replacement_years: tuple = (12, 13)   # operating years, split evenly
    receivable_days: float = 45.0
    payable_days: float = 30.0

    # --- Construction cost ----------------------------------------------------------------
    epc_usd_m: float = 540.0
    development_usd_m: float = 18.0   # owner's costs, development, advisers
    grid_interconnection_usd_m: float = 25.0
    land_site_prep_usd_m: float = 6.0
    contingency_pct_epc: float = 0.04
    delay_ld_usd_m_per_q: float = 8.0    # EPC delay LDs per quarter of contractor delay (~interest + fixed costs)
    ld_cap_pct_epc: float = 0.15         # delay LD cap as a share of the EPC price
    capex_profile: tuple = (0.05, 0.10, 0.15, 0.20, 0.20, 0.15, 0.10, 0.05)

    # --- Tax (KSA mixed ownership) --------------------------------------------------------
    foreign_ownership: float = 0.50
    cit_rate: float = 0.20            # on foreign share
    zakat_rate: float = 0.025777      # on Saudi share of the zakat base: 2.5% x 365/354 (Gregorian year)
    tax_depreciation_method: str = "declining"   # "declining" (KSA group method) or "straight"
    tax_depreciation_rate: float = 0.25          # declining-balance rate (plant & machinery group)
    tax_depreciation_years: int = 25             # straight-line option only
    tax_payment_lag: bool = True      # pay in Q2 of the following year (~120 days after year-end)
    loss_utilisation_cap: float = 0.25

    # --- Financing --------------------------------------------------------------------------
    base_rate: float = 0.0375         # SOFR swap rate fixed at financial close
    day_count: str = "act/360"        # "act/360" (USD loan market) or "30/360"
    equity_funding: str = "pro_rata"  # "pro_rata", "upfront" (equity first) or "backended" (debt first)
    tranches: tuple = (("Commercial banks", 0.50, 0.0), ("ECA-covered", 0.30, -0.0010),
                       ("Islamic (Ijara)", 0.20, 0.0015))   # (name, share, margin adjustment); pari passu, pro-rata
    # (tranche, lender group, number of MLAs, MLA final hold as % of underwriting, max participant ticket USD m)
    syndication: tuple = (("Commercial banks", "Saudi and international commercial banks", 4, 0.60, 25.0),
                          ("ECA-covered", "ECA-covered lenders", 2, 1.00, 25.0),
                          ("Islamic (Ijara)", "Saudi Islamic banks", 3, 0.75, 15.0))
    mla_participation_fee: float = 0.0100   # on MLA final hold; the rest of the upfront fee is the arrangers' underwriting fee
    participant_fee: float = 0.0075         # on participant tickets in general syndication
    hedge_ratio: float = 0.90         # share of debt swapped; only the unhedged share sees post-close rate moves
    margin_construction: float = 0.0100
    margin_steps: tuple = ((5, 0.0100), (10, 0.0115), (15, 0.0130), (99, 0.0145))  # (to op-year, margin)
    upfront_fee: float = 0.0125
    eca_premium: float = 0.04          # upfront ECA premium, % of the ECA-covered tranche
    commitment_fee: float = 0.0040
    target_dscr: float = 1.20
    max_gearing: float = 0.80
    debt_tenor_years: float = 23.0    # repayment period from COD
    dsra_quarters: int = 2            # 6 months forward debt service
    lockup_dscr: float = 1.10
    default_dscr: float = 1.05
    cost_of_equity: float = 0.08

    # --- Refinancing (off in base) ----------------------------------------------------------
    refinance: bool = False
    refi_year: int = 5                # operating year in which refinancing closes (start of)
    refi_margin_reduction: float = 0.0025
    refi_tenor_years: float = 19.0    # from refinancing date (keeps the 2-year PPA tail)
    refi_dscr: float = 1.20
    refi_fee: float = 0.0075

    # --- Stress levers (neutral in base) ------------------------------------------------------
    capex_overrun: float = 0.0
    construction_delay_q: int = 0     # stretches the capex S-curve
    cod_delay_q: int = 0              # e.g. grid-connection delay after mechanical completion
    generation_factor: float = 1.0
    opex_factor: float = 1.0
    tariff_factor: float = 1.0
    rate_shock: float = 0.0           # added to base_rate

    # --- derived ------------------------------------------------------------------------------
    @property
    def capacity_mwp(self):
        return self.capacity_mwac * self.dc_ac_ratio

    @property
    def hard_cost_usd_m(self):
        """Hard + soft construction cost before financing costs, including any overrun."""
        base = (self.epc_usd_m * (1 + self.contingency_pct_epc) + self.development_usd_m
                + self.grid_interconnection_usd_m + self.land_site_prep_usd_m)
        return base * (1 + self.capex_overrun)

    def with_(self, **kw):
        return replace(self, **kw)


BASE = Assumptions()

# (field, description, unit, class, basis)
ASSUMPTION_REGISTER = [
    ("capacity_mwac", "Contracted AC capacity", "MWac", "BENCH", "Scale in line with Sudair ~1,500 MW [S2] and Najran 1,400 MW [S5]"),
    ("dc_ac_ratio", "DC/AC ratio", "x", "ILLUS", "Typical for tracker plants; site design not available"),
    ("financial_close", "Financial close", "date", "ILLUS", "Hypothetical timetable"),
    ("construction_quarters", "Construction period", "quarters", "BENCH", "Najran: award Oct-2025, COD expected H1-2028 [S5]"),
    ("ppa_term_years", "PPA term (BOO)", "years", "PUBLIC", "SPPC solar PPAs are 25-year [S2][S3][S5]"),
    ("merchant_tail_years", "Operations after PPA expiry", "years", "ILLUS", "Off in base. KSA has no merchant market, so a tail stands for a PPA extension or re-contracting"),
    ("merchant_price_usd_mwh", "Post-PPA price", "USD/MWh", "ILLUS", "20% below the PPA tariff; no public basis"),
    ("tariff_usd_mwh", "Flat PPA tariff", "USD/MWh", "BENCH", "Between Round 6 awards Ad Darb 13.6 and Samtah 14.9 [S23]; other public awards: Sufun 15.1 [S23], Najran ~11.0 [S24], Sudair 12.39 [S2]"),
    ("tariff_escalation", "Tariff indexation", "%/yr", "ILLUS", "Flat tariff assumed; public awards are quoted as a single levelised USc/kWh"),
    ("specific_yield_kwh_kwp", "P50 net specific yield", "kWh/kWp/yr", "ILLUS", "Assumed ~2,000 kWh/kWp fixed-tilt baseline x ~13.5% tracker gain [S13] x ~8% bifacial gain (haircut to the 12.1% measured in Qatar [S26]) = ~2,450. Not site-specific: replace with Global Solar Atlas / site P50 [S14]"),
    ("availability", "Plant availability", "%", "ILLUS", "Typical O&M guarantee level"),
    ("degradation", "Annual degradation", "%/yr", "ILLUS", "Typical module warranty slope"),
    ("seasonality", "Quarterly generation profile", "share", "ILLUS", "Summer-weighted irradiance, net of heat losses"),
    ("curtailment_pct", "Grid curtailment", "% of energy", "ILLUS", "Off in base; stressed at 5% with no compensation"),
    ("deemed_energy_share", "Curtailment paid as deemed energy", "%", "ILLUS", "Full compensation assumed; the actual PPA deemed-energy regime must be confirmed"),
    ("om_usd_per_kwac", "O&M cost", "USD/kWac/yr", "ILLUS", "Low-cost GCC O&M; no public contract data"),
    ("insurance_pct_epc", "Insurance", "% EPC/yr", "ILLUS", "Operational all-risks + BI"),
    ("land_lease_usd_m", "Land lease", "USD m/yr", "ILLUS", "Government land lease; terms not public"),
    ("spv_admin_usd_m", "SPV G&A", "USD m/yr", "ILLUS", "Management, audit, agency fees"),
    ("opex_inflation", "Opex inflation", "%/yr", "ILLUS", "USD-linked costs (SAR pegged at 3.75)"),
    ("inverter_replacement_usd_m", "Inverter replacement", "USD m", "ILLUS", "~3% of EPC mid-life"),
    ("inverter_replacement_years", "Inverter replacement timing", "op. years", "ILLUS", "Pre-funded by a maintenance reserve account (MRA) accrued from COD"),
    ("receivable_days", "Receivable days", "days", "ILLUS", "Monthly invoicing, ~45 days to cash"),
    ("epc_usd_m", "EPC contract price", "USD m", "BENCH", "USD 360/kWac (~277/kWdc). Total-cost benchmarks: Sudair ~USD 605/kWac (SAR 3.4bn, 2021) [S2][S3]; Haden/Muwayh/Al Khushaybi ~USD 582/kW [S20]; 15 GW KSA portfolio ~USD 547/kW incl. wind [S19]; Round 6 ~USD 533/kW incl. wind [S4][S18]; IRENA 2024 global avg USD 691/kW [S22]"),
    ("development_usd_m", "Development & owner's costs", "USD m", "ILLUS", "3% of EPC"),
    ("grid_interconnection_usd_m", "Grid interconnection", "USD m", "ILLUS", "Project substation and OHL"),
    ("contingency_pct_epc", "Contingency", "% EPC", "ILLUS", "Fixed-price EPC, low contingency"),
    ("delay_ld_usd_m_per_q", "EPC delay liquidated damages", "USD m/quarter", "ILLUS", "Sized at about one quarter of senior interest plus fixed opex; paid for contractor delay only, not grid delay"),
    ("ld_cap_pct_epc", "Delay LD cap", "% EPC", "ILLUS", "Assumed; the actual cap comes from the EPC contract"),
    ("foreign_ownership", "Foreign shareholding", "%", "ILLUS", "Mixed Saudi/foreign consortium"),
    ("cit_rate", "Corporate income tax (foreign share)", "%", "PUBLIC", "20% of net adjusted profit attributable to non-Saudi interest [S8]"),
    ("zakat_rate", "Zakat (Saudi share)", "%", "PUBLIC", "2.5% of the zakat base for a Hijri year [S8][S15]; KPMG gives approx. 2.57% for a Gregorian year [S15]; model uses 2.5% x 365/354. Applied to a simplified base: net profit + opening net current assets, floored at net profit"),
    ("loss_utilisation_cap", "Loss carry-forward cap", "% of profit", "PUBLIC", "Loss offset may not exceed 25% of the year's taxable profit; carried forward until fully used [S16]"),
    ("tax_depreciation_method", "Tax depreciation method", "-", "PUBLIC", "Declining balance by asset group, with 50% of additions entering the pool in the year of acquisition and 50% the next year [S16]"),
    ("tax_depreciation_rate", "Declining-balance rate", "%/yr", "PUBLIC", "Group 3 'factories, machines and equipment' 25% [S16]. Allocating the whole plant to this group (no 5% buildings) is an assumption to confirm with tax advisers"),
    ("tax_depreciation_years", "Tax depreciation life (straight-line option)", "years", "ILLUS", "Used only if the method is set to straight-line"),
    ("tax_payment_lag", "Tax paid after year-end", "-", "PUBLIC", "Return and final payment due within 120 days of year-end [S17]. Advance payments (3 x 25% of prior-year liability) are not modelled"),
    ("base_rate", "Swapped base rate", "%", "BENCH", "30-day avg SOFR 3.93% on 1-Dec-2026 [S10]; long-dated swap assumed 3.75%"),
    ("day_count", "Interest day count", "-", "ILLUS", "ACT/360, the usual USD loan-market convention"),
    ("equity_funding", "Equity funding order", "-", "ILLUS", "Pro-rata in base; upfront and back-ended (debt first) options for comparison"),
    ("tranches", "Senior tranches", "share, margin adj.", "ILLUS", "Commercial / ECA-covered / Islamic split and pricing are illustrative; the weighted margin adjustment nets to zero"),
    ("margin_steps", "Senior margin schedule", "%", "ILLUS", "100-145 bps step-ups; GCC IPP margins are not publicly disclosed"),
    ("syndication", "Syndication plan", "MLAs, hold %, ticket", "ILLUS", "MLAs underwrite each tranche equally and sell down to participants; bank numbers, holds and tickets are illustrative, not the terms of any transaction"),
    ("mla_participation_fee", "MLA participation fee", "% of hold", "ILLUS", "Paid out of the upfront fee; tiered fees are market convention but GCC IPP fee levels are not public"),
    ("participant_fee", "Participant fee", "% of ticket", "ILLUS", "Paid out of the upfront fee; the residual is the MLAs' underwriting fee"),
    ("hedge_ratio", "Interest-rate hedge ratio", "%", "ILLUS", "Lenders typically require 75-100% hedging; post-close rate shocks hit only the unhedged share"),
    ("eca_premium", "ECA premium", "% of covered tranche", "ILLUS", "Paid upfront to the ECA and financed. Actual premia are risk-based (OECD country-risk category, tenor, cover); no public figure used"),
    ("upfront_fee", "Upfront fee", "% of debt", "ILLUS", "Market convention"),
    ("commitment_fee", "Commitment fee", "% undrawn p.a.", "ILLUS", "~35% of margin"),
    ("target_dscr", "Sculpting DSCR (P50)", "x", "ILLUS", "Contracted solar with sovereign-backed offtaker typically 1.15-1.25x"),
    ("max_gearing", "Maximum gearing", "%", "BENCH", "15 GW KSA portfolio: USD 5.9bn senior debt / USD 8.2bn investment ~72% [S19]; Haden/Muwayh/Al Khushaybi USD 2.5bn / 3.2bn ~78% [S20]"),
    ("debt_tenor_years", "Repayment tenor from COD", "years", "BENCH", "Sudair 28-year soft mini-perm [S3]; Haden/Muwayh/Al Khushaybi 27.3 years [S21]; both include construction. 2-yr PPA tail kept"),
    ("dsra_quarters", "DSRA size", "quarters of DS", "ILLUS", "6 months forward debt service"),
    ("lockup_dscr", "Distribution lock-up", "x", "ILLUS", "Trailing 12-month DSCR"),
    ("default_dscr", "Event of default", "x", "ILLUS", "Trailing 12-month DSCR"),
    ("cost_of_equity", "Sponsor discount rate", "%", "ILLUS", "For NPV only"),
]

# (id, title, publisher, url, what it supports, verification)
SOURCES = [
    ('S1', 'Sudair PV IPP project page', 'ACWA Power', 'https://acwapower.com/en/what-we-do/projects/sudair-pv-ipp/', 'Originally cited for Sudair facts; no longer cited', 'Not reachable (HTTP 404, 1-Dec-2026); facts re-sourced to S2 and S3'),
    ('S2', 'PIF reaches major milestone in landmark solar PV project (2021)', 'Public Investment Fund', 'https://pif.gov.sa/en/news-and-insights/press-releases/2021/solar-pv-project', 'Sudair ~1,500 MW; 25-year PPA with SPPC; investment ~SAR 3.4bn; USD 1.239 cents/kWh', 'Opened 1-Dec-2026'),
    ('S3', 'Financial close for 1.5 GW solar PV project in Saudi Arabia (16-Aug-2021)', 'pv magazine', 'https://pv-magazine.com/2021/08/16/financial-close-for-1-5-gw-solar-pv-project-in-saudi-arabia', 'Sudair financial close; 28-year soft mini-perm; cost SAR 3.4bn (USD 907m); 25-year PPA with SPPC', 'Opened 1-Dec-2026'),
    ('S4', 'SPPC awards 4.5 GW under sixth round of NREP (Oct-2025)', 'Power Line', 'https://powerline.net.in/2025/10/31/sppc-awards-4-5-gw-under-sixth-round-of-national-renewable-energy-programme/', 'Round 6: total investments exceeding USD 2.4bn; includes 1,500 MW Dawadmi wind', 'Opened 1-Dec-2026; page gives no project tariffs'),
    ('S5', 'Masdar awarded 1,400 MW Najran and 600 MW Jizan solar projects (28-Oct-2025)', 'Masdar', 'https://masdar.ae/en/news/newsroom/masdar-awarded-solar-projects-in-saudi-arabia', 'Najran 1,400 MW and Ad Darb 600 MW; 25-year PPA with SPPC; Najran COD expected H1-2028', 'Opened 1-Dec-2026'),
    ('S6', 'Al Dhafra Solar PV factsheet', 'Masdar', 'https://masdar.ae/-/media/corporate-revamp/projects/downloads/al-dhafra-solar-pv/al-dhafra-factsheet-en.pdf', 'Originally cited for Al Dhafra; no longer cited', 'Not reachable (404 page, 1-Dec-2026); re-sourced to S25'),
    ('S7', 'Renewable Power Generation Costs in 2024', 'IRENA', 'https://www.irena.org/publications/2025/Jun/Renewable-Power-Generation-Costs-in-2024', 'Primary report for the IRENA cost figures', "Blocked by IRENA's firewall (HTTP 403); figures confirmed via S22"),
    ('S8', 'Saudi Arabia - Taxes on corporate income', 'PwC Worldwide Tax Summaries', 'https://taxsummaries.pwc.com/saudi-arabia/corporate/taxes-on-corporate-income', 'Income tax 20% of net adjusted profit on the non-Saudi interest; zakat 2.5% of the zakat base on the Saudi share', 'Opened 1-Dec-2026 (page last reviewed 29-Jul-2026)'),
    ('S9', 'Tax laws and regulations overview', 'Ministry of Investment (MISA)', 'https://eservices.misa.gov.sa/en/resources/taxLawsRegulationOverview', 'Originally cited for the 20% CIT; no longer cited', 'Not reachable (connection refused, 1-Dec-2026); re-sourced to S8'),
    ('S10', '30-Day Average SOFR (SOFR30DAYAVG)', 'FRED, St. Louis Fed', 'https://fred.stlouisfed.org/series/SOFR30DAYAVG', '3.93302% on 1-Dec-2026', 'Opened 1-Dec-2026'),
    ('S11', 'Saudi Arabia secures financing for 15 GW of new solar and wind capacity (1-Dec-2025)', 'pv magazine', 'https://www.pv-magazine.com/2025/12/01/saudi-arabia-secures-financing-for-15-gw-of-new-solar-and-wind-capacity/', 'USD 5.9bn senior debt for seven projects totalling 15 GW', 'Opened 1-Dec-2026; total investment is not on this page (see S19)'),
    ('S12', 'ACWA Power, Badeel, SAPCO financial close on PV projects (2024)', 'Gulf Business', 'https://gulfbusiness.com/en/2024/energy/acwa-power-badeel-sapco-get-financial-close-on-pv-projects', 'Originally cited for a 27.75-year tenor; no longer cited', 'Blocked by a Cloudflare bot check (HTTP 403); tenor not verified, replaced by S21'),
    ('S13', '20-month field tests: tracker bifacial PV vs fixed tilt in desert (1-May-2026)', 'pv magazine', 'https://www.pv-magazine.com/2026/05/01/20-month-field-tests-show-tracker-based-bifacial-pv-outpeforms-fixed-tilt-counterparts-with-13-5-higher-ouput-in-desert-enviroments/', 'Qatar field tests: tracker +13.5% specific energy yield vs fixed tilt (annual average)', 'Opened 1-Dec-2026'),
    ('S14', 'Global Solar Atlas', 'World Bank / Solargis', 'https://globalsolaratlas.info', 'Recommended for site-specific PVOUT; NOT queried for this model', 'Not used for any number'),
    ('S15', 'Saudi Minister of Finance approves new Zakat Implementing Regulation (22-Mar-2024)', 'KPMG', 'https://kpmg.com/sa/en/insights/tax-insights/tax-alert-saudi-minister-of-finance-approves-new-zakat-implementing-regulation.html', 'Zakat 2.5% of the base for a Hijri year; approx. 2.57% for a Gregorian year; new minimum and maximum base limits', 'Opened 1-Dec-2026'),
    ('S16', 'Saudi Arabia - Deductions', 'PwC Worldwide Tax Summaries', 'https://taxsummaries.pwc.com/saudi-arabia/corporate/deductions', 'Declining-balance groups (buildings 5%, factories/machines/equipment 25%, other 10%); half-additions rule; losses offset up to 25% of taxable profit', 'Opened 1-Dec-2026 (page last reviewed 29-Jul-2026)'),
    ('S17', 'Saudi Arabia - Tax administration', 'PwC Worldwide Tax Summaries', 'https://taxsummaries.pwc.com/saudi-arabia/corporate/tax-administration', 'Return and final tax due within 120 days of year-end; three advance payments', 'Opened 1-Dec-2026 (page last reviewed 29-Jul-2026)'),
    ('S18', 'Saudi Arabia awards 4.5 GW renewable energy projects', 'Zawya', 'https://www.zawya.com/en/projects/utilities/saudi-arabia-awards-45-gw-renewable-energy-projects-jugjnz9i', 'Round 6: 4,500 MW; total investments estimated to exceed USD 2.4bn', 'Opened 1-Dec-2026 (paywalled after the lede)'),
    ('S19', 'ACWA Power, Badeel and SAPCO achieve US$8.2 billion financial close for 15 GW (Dec-2025)', 'ACWA Power', 'https://acwapower.com/en/media-center/latest-news/acwa-power-badeel-and-aramco-subsidiary-sapco-achieve-us-82-billion-financial-close-to-develop-15-gw-of-renewables-in-saudi-arabia/', 'Seven projects, 12 GW solar + 3 GW wind; total investment USD 8.2bn; USD 5.9bn senior debt', 'Opened 1-Dec-2026'),
    ('S20', 'ACWA Power, Badeel and SAPCO reach financial close for Haden, Muwayh and Al Khushaybi (29-Sep-2024)', 'ACWA Power', 'https://acwapower.com/en/media-center/latest-news/acwa-power-pif-company-badeel-and-aramco-subsidiary-sapco-reach-financial-close-for-haden-muwayh-and-al-khushaybi-solar-pv-projects/', '5.5 GW solar; total investment ~USD 3.2bn; USD 2.5bn senior debt; COD Q1-2027', 'Opened 1-Dec-2026'),
    ('S21', 'Acwa Power secures funding for three major solar projects (2-Sep-2024)', 'Enterprise AM', 'https://enterpriseam.com/ksa/2024/09/02/acwa-power-secures-funding-for-three-major-solar-projects/', 'SAR 9.7bn financing for Haden, Muwayh, Al Khushaybi with a 27.3-year tenor (citing a Tadawul disclosure)', 'Opened 1-Dec-2026; Tadawul filing itself not opened'),
    ('S22', 'Global average solar LCOE stood at $0.043/kWh in 2024, says IRENA (23-Jul-2025)', 'pv magazine', 'https://www.pv-magazine.com/2025/07/23/global-average-solar-lcoe-stood-at-0-043-kwh-in-2024-says-irena/', 'IRENA: utility PV global weighted-average installed cost USD 691/kW; LCOE USD 0.043/kWh (2024)', 'Opened 1-Dec-2026'),
    ('S23', 'Saudi Arabia awards 3 GW of solar in sixth renewables tender round (28-Oct-2025)', 'pv magazine', 'https://www.pv-magazine.com/2025/10/28/saudi-arabia-awards-3-gw-of-solar-in-sixth-renewables-tender-round/', 'Round 6 LCOEs: Ad Darb USD 0.0136, Samtah 0.0149, Sufun 0.0151 per kWh', 'Opened 1-Dec-2026'),
    ('S24', 'Saudi Arabia awards 4.5 GW of solar and wind capacity in latest auction', 'Enerdata', 'https://www.enerdata.net/publications/daily-energy-news/saudi-arabia-awards-45-gw-solar-and-wind-capacity-latest-auction.html', 'Najran LCOE US$1.1c/kWh; Dawadmi wind 1.5 GW at US$1.33c/kWh', 'Opened 1-Dec-2026'),
    ('S25', 'EWEC (UAE) awards a 2 GW solar project to a TAQA-led consortium', 'Enerdata', 'https://www.enerdata.net/publications/daily-energy-news/ewec-uae-awards-2-gw-solar-project-taqa-led-consortium.html', 'Al Dhafra 2 GW; AED 4.97 fils/kWh (US$1.35c/kWh); long-term PPA with EWEC', 'Opened 1-Dec-2026; PPA length not stated'),
    ('S26', 'Yield Assessment of Tracked PV Systems in Desert Climates', 'Hamad Bin Khalifa University', 'https://elmi.hbku.edu.qa/en/publications/yield-assessment-of-tracked-pv-systems-in-desert-climates/', 'Qatar test site: yearly average bifacial gain 12.1% on a tracker; tracker gain ~14.4% vs fixed tilt', 'Opened 1-Dec-2026 (abstract only)'),
]


def register_rows(a: Assumptions = BASE):
    """Assumption register joined to the live value of each field."""
    vals = {f.name: getattr(a, f.name) for f in fields(a)}
    return [dict(field=f, description=d, unit=u, value=str(vals[f]), classification=c, basis=b)
            for f, d, u, c, b in ASSUMPTION_REGISTER]
