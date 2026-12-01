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
    hedge_ratio: float = 0.90         # share of debt swapped; only the unhedged share sees post-close rate moves
    margin_construction: float = 0.0100
    margin_steps: tuple = ((5, 0.0100), (10, 0.0115), (15, 0.0130), (99, 0.0145))  # (to op-year, margin)
    upfront_fee: float = 0.0125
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
    ("capacity_mwac", "Contracted AC capacity", "MWac", "BENCH", "Scale in line with Sudair 1,500 MW [S1] and Najran 1,400 MW [S4]"),
    ("dc_ac_ratio", "DC/AC ratio", "x", "ILLUS", "Typical for tracker plants; site design not available"),
    ("financial_close", "Financial close", "date", "ILLUS", "Hypothetical timetable"),
    ("construction_quarters", "Construction period", "quarters", "BENCH", "Najran: award Oct-2025, COD expected H1-2028 [S5]"),
    ("ppa_term_years", "PPA term (BOO)", "years", "PUBLIC", "SPPC solar PPAs are 25-year BOO [S1][S5]"),
    ("merchant_tail_years", "Operations after PPA expiry", "years", "ILLUS", "Off in base. KSA has no merchant market, so a tail stands for a PPA extension or re-contracting"),
    ("merchant_price_usd_mwh", "Post-PPA price", "USD/MWh", "ILLUS", "20% below the PPA tariff; no public basis"),
    ("tariff_usd_mwh", "Flat PPA tariff", "USD/MWh", "BENCH", "Between Round 6 awards Ad Darb 13.61 and Samtah 14.87 [S4]; other public awards: Najran 10.97 [S4], Sudair 12.39 [S2]"),
    ("tariff_escalation", "Tariff indexation", "%/yr", "ILLUS", "Flat tariff assumed; public awards are quoted as a single levelised USc/kWh"),
    ("specific_yield_kwh_kwp", "P50 net specific yield", "kWh/kWp/yr", "ILLUS", "Assumed ~2,000 kWh/kWp fixed-tilt baseline x ~13.5% tracker gain x ~8% bifacial gain [S13] = ~2,450. Not site-specific: replace with Global Solar Atlas / site P50 [S14]"),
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
    ("epc_usd_m", "EPC contract price", "USD m", "BENCH", "USD 360/kWac (~277/kWdc). Sudair cost ~USD 616/kWac (2021) [S1]; IRENA 2024 global avg USD 691/kW [S7]; 15 GW KSA portfolio ~USD 547/kW total [S11]; Round 6 USD 2.4bn for 4.5 GW incl. 1.5 GW wind = ~USD 533/kW blended [S18]"),
    ("development_usd_m", "Development & owner's costs", "USD m", "ILLUS", "3% of EPC"),
    ("grid_interconnection_usd_m", "Grid interconnection", "USD m", "ILLUS", "Project substation and OHL"),
    ("contingency_pct_epc", "Contingency", "% EPC", "ILLUS", "Fixed-price EPC, low contingency"),
    ("delay_ld_usd_m_per_q", "EPC delay liquidated damages", "USD m/quarter", "ILLUS", "Sized at about one quarter of senior interest plus fixed opex; paid for contractor delay only, not grid delay"),
    ("ld_cap_pct_epc", "Delay LD cap", "% EPC", "ILLUS", "Assumed; the actual cap comes from the EPC contract"),
    ("foreign_ownership", "Foreign shareholding", "%", "ILLUS", "Mixed Saudi/foreign consortium"),
    ("cit_rate", "Corporate income tax (foreign share)", "%", "PUBLIC", "20% [S8][S9]"),
    ("zakat_rate", "Zakat (Saudi share)", "%", "PUBLIC", "2.5% per Hijri year [S8]; pro-rated x 365/354 for a Gregorian year [S15]. Applied to a simplified base: net profit + opening net current assets, floored at net profit"),
    ("loss_utilisation_cap", "Loss carry-forward cap", "% of profit", "PUBLIC", "KSA limits utilisation to 25% of year's taxable profit [S8]"),
    ("tax_depreciation_method", "Tax depreciation method", "-", "PUBLIC", "KSA tax depreciation is declining balance by asset group [S16]"),
    ("tax_depreciation_rate", "Declining-balance rate", "%/yr", "ILLUS", "Whole plant in one plant-and-machinery pool at 25%. Buildings at 5% are confirmed [S16]; the 25% rate is from analyst knowledge of the Income Tax Law and needs tax advice"),
    ("tax_depreciation_years", "Tax depreciation life (straight-line option)", "years", "ILLUS", "Used only if the method is set to straight-line"),
    ("tax_payment_lag", "Tax paid after year-end", "-", "PUBLIC", "Return and final payment due within 120 days of year-end [S17]. Advance payments are not modelled"),
    ("base_rate", "Swapped base rate", "%", "BENCH", "30-day avg SOFR ~3.92% (Nov-2026) [S10]; long-dated swap assumed 3.75%"),
    ("day_count", "Interest day count", "-", "ILLUS", "ACT/360, the usual USD loan-market convention"),
    ("equity_funding", "Equity funding order", "-", "ILLUS", "Pro-rata in base; upfront and back-ended (debt first) options for comparison"),
    ("tranches", "Senior tranches", "share, margin adj.", "ILLUS", "Commercial / ECA-covered / Islamic split and pricing are illustrative; the weighted margin adjustment nets to zero"),
    ("margin_steps", "Senior margin schedule", "%", "ILLUS", "100-145 bps step-ups; GCC IPP margins are not publicly disclosed"),
    ("hedge_ratio", "Interest-rate hedge ratio", "%", "ILLUS", "Lenders typically require 75-100% hedging; post-close rate shocks hit only the unhedged share"),
    ("upfront_fee", "Upfront fee", "% of debt", "ILLUS", "Market convention"),
    ("commitment_fee", "Commitment fee", "% undrawn p.a.", "ILLUS", "~35% of margin"),
    ("target_dscr", "Sculpting DSCR (P50)", "x", "ILLUS", "Contracted solar with sovereign-backed offtaker typically 1.15-1.25x"),
    ("max_gearing", "Maximum gearing", "%", "BENCH", "15 GW KSA portfolio: USD 5.9bn debt / USD 8.2bn cost ~72% [S11]"),
    ("debt_tenor_years", "Repayment tenor from COD", "years", "BENCH", "Recent NREP deals 27.75-28 yrs incl. construction / mini-perm [S3][S12]; 2-yr PPA tail kept"),
    ("dsra_quarters", "DSRA size", "quarters of DS", "ILLUS", "6 months forward debt service"),
    ("lockup_dscr", "Distribution lock-up", "x", "ILLUS", "Trailing 12-month DSCR"),
    ("default_dscr", "Event of default", "x", "ILLUS", "Trailing 12-month DSCR"),
    ("cost_of_equity", "Sponsor discount rate", "%", "ILLUS", "For NPV only"),
]

# (id, title, publisher, url, what it supports, verification)
SOURCES = [
    ("S1", "Sudair PV IPP project page", "ACWA Power", "https://acwapower.com/en/what-we-do/projects/sudair-pv-ipp/",
     "1,500 MW; PPA-BOO-25 yr with SPPC; project cost USD 924m", "Reported via web search summary"),
    ("S2", "Sudair Solar PV project press release (2021)", "Public Investment Fund", "https://pif.gov.sa/en/news-and-insights/press-releases/2021/solar-pv-project",
     "Tariff 1.239 USc/kWh", "Reported via web search summary"),
    ("S3", "Financial close for 1.5 GW solar PV project in Saudi Arabia (16-Aug-2021)", "pv magazine", "https://pv-magazine.com/2021/08/16/financial-close-for-1-5-gw-solar-pv-project-in-saudi-arabia",
     "Sudair financial close; press reports a 28-year soft mini-perm structure", "Tenor detail from search summary; confirm in primary text"),
    ("S4", "SPPC awards 4.5 GW under sixth round of NREP (Oct-2025)", "Power Line / TaiyangNews", "https://powerline.net.in/2025/10/31/sppc-awards-4-5-gw-under-sixth-round-of-national-renewable-energy-programme/",
     "Round 6 LCOEs: Najran 1.09682, Ad Darb 1.36070, Samtah 1.48678 USc/kWh", "Reported via web search summary"),
    ("S5", "Masdar awarded 1,400 MW Najran and 600 MW Jizan solar projects", "Masdar", "https://masdar.ae/en/news/newsroom/masdar-awarded-solar-projects-in-saudi-arabia",
     "25-year BOO PPA with SPPC; COD expected H1-2028 (trade press)", "Reported via web search summary"),
    ("S6", "Al Dhafra Solar PV factsheet", "Masdar", "https://masdar.ae/-/media/corporate-revamp/projects/downloads/al-dhafra-solar-pv/al-dhafra-factsheet-en.pdf",
     "UAE comparator: 2 GW, 1.35 USc/kWh, 30-year PPA with EWEC", "Reported via web search summary"),
    ("S7", "Renewable Power Generation Costs in 2024", "IRENA", "https://www.irena.org/publications/2025/Jun/Renewable-Power-Generation-Costs-in-2024",
     "Utility PV global weighted-average installed cost USD 691/kW; LCOE USD 0.043/kWh", "Reported via web search summary"),
    ("S8", "Saudi Arabia - Taxes on corporate income", "PwC Worldwide Tax Summaries", "https://taxsummaries.pwc.com/saudi-arabia/corporate/taxes-on-corporate-income",
     "20% CIT on foreign share; 2.5% zakat on Saudi share; loss utilisation rules", "Rates via search summary; 25% loss cap from analyst knowledge - confirm"),
    ("S9", "Tax laws and regulations overview", "Ministry of Investment (MISA)", "https://eservices.misa.gov.sa/en/resources/taxLawsRegulationOverview",
     "20% CIT on foreign partners' share", "Reported via web search summary"),
    ("S10", "30-Day Average SOFR (SOFR30DAYAVG)", "FRED, St. Louis Fed", "https://fred.stlouisfed.org/graph?graph_id=1588082",
     "~3.92% on 12-Nov-2026", "Reported via web search summary"),
    ("S11", "Saudi Arabia secures financing for 15 GW of new solar and wind capacity (1-Dec-2025)", "pv magazine", "https://www.pv-magazine.com/2025/12/01/saudi-arabia-secures-financing-for-15-gw-of-new-solar-and-wind-capacity/",
     "USD 5.9bn senior debt; total investment USD 8.2bn (theenergyyear.com) => ~72% debt", "Reported via web search summary"),
    ("S12", "ACWA Power, Badeel, SAPCO financial close on PV projects (2024)", "Gulf Business", "https://gulfbusiness.com/en/2024/energy/acwa-power-badeel-sapco-get-financial-close-on-pv-projects",
     "4.5 GW package financing duration 27.75 years (press)", "Tenor attribution from search summary; confirm"),
    ("S13", "20-month field tests: tracker bifacial PV vs fixed tilt in desert", "pv magazine", "https://www.pv-magazine.com/2026/05/01/20-month-field-tests-show-tracker-based-bifacial-pv-outpeforms-fixed-tilt-counterparts-with-13-5-higher-ouput-in-desert-enviroments/",
     "~13.5% tracker gain; 9.4-12.1% bifacial gain (Qatar test site)", "Reported via web search summary"),
    ("S14", "Global Solar Atlas", "World Bank / Solargis", "https://globalsolaratlas.info",
     "Recommended for site-specific PVOUT; NOT queried for this model", "Not used for any number"),
    ("S15", "Saudi Minister of Finance approves new Zakat Implementing Regulation", "KPMG", "https://kpmg.com/sa/en/insights/tax-insights/tax-alert-saudi-minister-of-finance-approves-new-zakat-implementing-regulation.html",
     "Zakat at 2.5% for a Hijri year, pro-rated by days for a Gregorian year (~2.577%)", "Reported via web search summary; exact figure depends on the Hijri year length"),
    ("S16", "Saudi Arabia - Deductions", "PwC Worldwide Tax Summaries", "https://taxsummaries.pwc.com/saudi-arabia/corporate/deductions",
     "Tax depreciation by asset category on the declining-balance method; fixed buildings 5%", "Search summary; other group rates not confirmed"),
    ("S17", "Saudi Arabia - Tax administration", "PwC Worldwide Tax Summaries", "https://taxsummaries.pwc.com/saudi-arabia/corporate/tax-administration",
     "Return and final tax due within 120 days of year-end; three advance payments", "Reported via web search summary"),
    ("S18", "Saudi Arabia awards 4.5 GW renewable energy projects", "Zawya", "https://www.zawya.com/en/projects/utilities/saudi-arabia-awards-45-gw-renewable-energy-projects-jugjnz9i",
     "Round 6 total investment > SAR 9bn (~USD 2.4bn) for 3 GW solar + 1.5 GW wind", "Search summary attributes this to a Ministry of Energy statement; page not opened, confirm"),
]


def register_rows(a: Assumptions = BASE):
    """Assumption register joined to the live value of each field."""
    vals = {f.name: getattr(a, f.name) for f in fields(a)}
    return [dict(field=f, description=d, unit=u, value=str(vals[f]), classification=c, basis=b)
            for f, d, u, c, b in ASSUMPTION_REGISTER]
