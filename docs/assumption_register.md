# Assumption Register

Generated from `pfmodel/assumptions.py`. PUBLIC = publicly reported fact; BENCH = market benchmark derived from public data; ILLUS = illustrative assumption (not transaction data). Source ids refer to the [data source register](source_register.md).

| field | description | unit | value | classification | basis |
|---|---|---|---|---|---|
| capacity_mwac | Contracted AC capacity | MWac | 1500.0 | BENCH | Scale in line with Sudair ~1,500 MW [S2] and Najran 1,400 MW [S5] |
| dc_ac_ratio | DC/AC ratio | x | 1.3 | ILLUS | Typical for tracker plants; site design not available |
| financial_close | Financial close | date | 2027-01-01 | ILLUS | Hypothetical timetable |
| construction_quarters | Construction period | quarters | 8 | BENCH | Najran: award Oct-2025, COD expected H1-2028 [S5] |
| ppa_term_years | PPA term (BOO) | years | 25 | PUBLIC | SPPC solar PPAs are 25-year [S2][S3][S5] |
| merchant_tail_years | Operations after PPA expiry | years | 0 | ILLUS | Off in base. KSA has no merchant market, so a tail stands for a PPA extension or re-contracting |
| merchant_price_usd_mwh | Post-PPA price | USD/MWh | 11.6 | ILLUS | 20% below the PPA tariff; no public basis |
| tariff_usd_mwh | Flat PPA tariff | USD/MWh | 14.5 | BENCH | Between Round 6 awards Ad Darb 13.6 and Samtah 14.9 [S23]; other public awards: Sufun 15.1 [S23], Najran ~11.0 [S24], Sudair 12.39 [S2] |
| tariff_escalation | Tariff indexation | %/yr | 0.0 | ILLUS | Flat tariff assumed; public awards are quoted as a single levelised USc/kWh |
| specific_yield_kwh_kwp | P50 net specific yield | kWh/kWp/yr | 2450.0 | ILLUS | Assumed ~2,000 kWh/kWp fixed-tilt baseline x ~13.5% tracker gain [S13] x ~8% bifacial gain (haircut to the 12.1% measured in Qatar [S26]) = ~2,450. Not site-specific: replace with Global Solar Atlas / site P50 [S14] |
| availability | Plant availability | % | 0.99 | ILLUS | Typical O&M guarantee level |
| degradation | Annual degradation | %/yr | 0.004 | ILLUS | Typical module warranty slope |
| seasonality | Quarterly generation profile | share | (0.22, 0.28, 0.27, 0.23) | ILLUS | Summer-weighted irradiance, net of heat losses |
| curtailment_pct | Grid curtailment | % of energy | 0.0 | ILLUS | Off in base; stressed at 5% with no compensation |
| deemed_energy_share | Curtailment paid as deemed energy | % | 1.0 | ILLUS | Full compensation assumed; the actual PPA deemed-energy regime must be confirmed |
| om_usd_per_kwac | O&M cost | USD/kWac/yr | 4.5 | ILLUS | Low-cost GCC O&M; no public contract data |
| insurance_pct_epc | Insurance | % EPC/yr | 0.003 | ILLUS | Operational all-risks + BI |
| land_lease_usd_m | Land lease | USD m/yr | 0.4 | ILLUS | Government land lease; terms not public |
| spv_admin_usd_m | SPV G&A | USD m/yr | 1.2 | ILLUS | Management, audit, agency fees |
| opex_inflation | Opex inflation | %/yr | 0.02 | ILLUS | USD-linked costs (SAR pegged at 3.75) |
| inverter_replacement_usd_m | Inverter replacement | USD m | 18.0 | ILLUS | ~3% of EPC mid-life |
| inverter_replacement_years | Inverter replacement timing | op. years | (12, 13) | ILLUS | Pre-funded by a maintenance reserve account (MRA) accrued from COD |
| receivable_days | Receivable days | days | 45.0 | ILLUS | Monthly invoicing, ~45 days to cash |
| epc_usd_m | EPC contract price | USD m | 540.0 | BENCH | USD 360/kWac (~277/kWdc). Total-cost benchmarks: Sudair ~USD 605/kWac (SAR 3.4bn, 2021) [S2][S3]; Haden/Muwayh/Al Khushaybi ~USD 582/kW [S20]; 15 GW KSA portfolio ~USD 547/kW incl. wind [S19]; Round 6 ~USD 533/kW incl. wind [S4][S18]; IRENA 2024 global avg USD 691/kW [S22] |
| development_usd_m | Development & owner's costs | USD m | 18.0 | ILLUS | 3% of EPC |
| grid_interconnection_usd_m | Grid interconnection | USD m | 25.0 | ILLUS | Project substation and OHL |
| contingency_pct_epc | Contingency | % EPC | 0.04 | ILLUS | Fixed-price EPC, low contingency |
| delay_ld_usd_m_per_q | EPC delay liquidated damages | USD m/quarter | 8.0 | ILLUS | Sized at about one quarter of senior interest plus fixed opex; paid for contractor delay only, not grid delay |
| ld_cap_pct_epc | Delay LD cap | % EPC | 0.15 | ILLUS | Assumed; the actual cap comes from the EPC contract |
| foreign_ownership | Foreign shareholding | % | 0.5 | ILLUS | Mixed Saudi/foreign consortium |
| cit_rate | Corporate income tax (foreign share) | % | 0.2 | PUBLIC | 20% of net adjusted profit attributable to non-Saudi interest [S8] |
| zakat_rate | Zakat (Saudi share) | % | 0.025777 | PUBLIC | 2.5% of the zakat base for a Hijri year [S8][S15]; KPMG gives approx. 2.57% for a Gregorian year [S15]; model uses 2.5% x 365/354. Applied to a simplified base: net profit + opening net current assets, floored at net profit |
| loss_utilisation_cap | Loss carry-forward cap | % of profit | 0.25 | PUBLIC | Loss offset may not exceed 25% of the year's taxable profit; carried forward until fully used [S16] |
| tax_depreciation_method | Tax depreciation method | - | declining | PUBLIC | Declining balance by asset group, with 50% of additions entering the pool in the year of acquisition and 50% the next year [S16] |
| tax_depreciation_rate | Declining-balance rate | %/yr | 0.25 | PUBLIC | Group 3 'factories, machines and equipment' 25% [S16]. Allocating the whole plant to this group (no 5% buildings) is an assumption to confirm with tax advisers |
| tax_depreciation_years | Tax depreciation life (straight-line option) | years | 25 | ILLUS | Used only if the method is set to straight-line |
| tax_payment_lag | Tax paid after year-end | - | True | PUBLIC | Return and final payment due within 120 days of year-end [S17]. Advance payments (3 x 25% of prior-year liability) are not modelled |
| base_rate | Swapped base rate | % | 0.0375 | BENCH | 30-day avg SOFR 3.93% on 1-Dec-2026 [S10]; long-dated swap assumed 3.75% |
| day_count | Interest day count | - | act/360 | ILLUS | ACT/360, the usual USD loan-market convention |
| equity_funding | Equity funding order | - | pro_rata | ILLUS | Pro-rata in base; upfront and back-ended (debt first) options for comparison |
| tranches | Senior tranches | share, margin adj. | (('Commercial banks', 0.5, 0.0), ('ECA-covered', 0.3, -0.001), ('Islamic (Ijara)', 0.2, 0.0015)) | ILLUS | Commercial / ECA-covered / Islamic split and pricing are illustrative; the weighted margin adjustment nets to zero |
| margin_steps | Senior margin schedule | % | ((5, 0.01), (10, 0.0115), (15, 0.013), (99, 0.0145)) | ILLUS | 100-145 bps step-ups; GCC IPP margins are not publicly disclosed |
| syndication | Syndication plan | MLAs, hold %, ticket | (('Commercial banks', 'Saudi and international commercial banks', 4, 0.6, 25.0), ('ECA-covered', 'ECA-covered lenders', 2, 1.0, 25.0), ('Islamic (Ijara)', 'Saudi Islamic banks', 3, 0.75, 15.0)) | ILLUS | MLAs underwrite each tranche equally and sell down to participants; bank numbers, holds and tickets are illustrative, not the terms of any transaction |
| mla_participation_fee | MLA participation fee | % of hold | 0.01 | ILLUS | Paid out of the upfront fee; tiered fees are market convention but GCC IPP fee levels are not public |
| participant_fee | Participant fee | % of ticket | 0.0075 | ILLUS | Paid out of the upfront fee; the residual is the MLAs' underwriting fee |
| hedge_ratio | Interest-rate hedge ratio | % | 0.9 | ILLUS | Lenders typically require 75-100% hedging; post-close rate shocks hit only the unhedged share |
| eca_premium | ECA premium | % of covered tranche | 0.04 | ILLUS | Paid upfront to the ECA and financed. Actual premia are risk-based (OECD country-risk category, tenor, cover); no public figure used |
| upfront_fee | Upfront fee | % of debt | 0.0125 | ILLUS | Market convention |
| commitment_fee | Commitment fee | % undrawn p.a. | 0.004 | ILLUS | ~35% of margin |
| target_dscr | Sculpting DSCR (P50) | x | 1.2 | ILLUS | Contracted solar with sovereign-backed offtaker typically 1.15-1.25x |
| max_gearing | Maximum gearing | % | 0.8 | BENCH | 15 GW KSA portfolio: USD 5.9bn senior debt / USD 8.2bn investment ~72% [S19]; Haden/Muwayh/Al Khushaybi USD 2.5bn / 3.2bn ~78% [S20] |
| debt_tenor_years | Repayment tenor from COD | years | 23.0 | BENCH | Sudair 28-year soft mini-perm [S3]; Haden/Muwayh/Al Khushaybi 27.3 years [S21]; both include construction. 2-yr PPA tail kept |
| dsra_quarters | DSRA size | quarters of DS | 2 | ILLUS | 6 months forward debt service |
| lockup_dscr | Distribution lock-up | x | 1.1 | ILLUS | Trailing 12-month DSCR |
| default_dscr | Event of default | x | 1.05 | ILLUS | Trailing 12-month DSCR |
| cost_of_equity | Sponsor discount rate | % | 0.08 | ILLUS | For NPV only |
