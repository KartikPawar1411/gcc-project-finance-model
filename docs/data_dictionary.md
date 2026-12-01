# Data Dictionary

All money in **USD millions**, flows per **quarter** (quarterly model) or per **calendar year** (annual view).
Sign convention: costs and uses are positive numbers that are subtracted; `equity_cf` is negative for
contributions and positive for distributions.

## Quarterly model (`Result.q`, `outputs/quarterly_model.csv`, Excel `Quarterly_Model`)

| Column | Unit | Definition | Module |
|---|---|---|---|
| `date` | date | Quarter-end date | timeline |
| `year` | year | Calendar year | timeline |
| `phase` | text | `Construction` before actual COD, `Operations` after | timeline |
| `op_year` | # | Operating year from actual COD (0 in construction) | timeline |
| `generation_gwh` | GWh | MWp x specific yield x seasonality x availability x generation factor x degradation | revenue |
| `tariff_usd_mwh` | USD/MWh | Applied PPA tariff (x tariff factor, escalation) | revenue |
| `revenue` | USD m | generation x tariff | revenue |
| `opex_oandm` | USD m | O&M contract, USD/kWac/yr x MWac, inflated | opex |
| `opex_insurance` | USD m | % of EPC, inflated | opex |
| `opex_land_lease` | USD m | Land lease, inflated | opex |
| `opex_spv_admin` | USD m | SPV G&A, inflated | opex |
| `total_opex` | USD m | Sum of opex lines | opex |
| `ebitda` | USD m | revenue - total_opex | model |
| `working_capital` | USD m | Receivables (revenue x days / 91.25) - payables (opex x days / 91.25); zero at PPA expiry | opex |
| `change_in_wc` | USD m | Increase in working capital charged to CFADS (first-quarter build excluded, funded at COD) | model |
| `initial_wc_funding` | USD m | Initial receivables build funded from construction sources | construction |
| `sustaining_capex` | USD m | Routine maintenance capex | opex |
| `inverter_replacement` | USD m | Actual inverter replacement spend (paid from MRA) | opex |
| `mra_contribution` | USD m | Maintenance reserve account accrual (charged to CFADS) | opex |
| `mra_balance` | USD m | Cumulative MRA contributions - spend | model |
| `maintenance_capex` | USD m | sustaining_capex + mra_contribution (CFADS charge) | model |
| `tax_depreciation` | USD m | Straight-line on capitalised cost (excl. DSRA and WC) from COD | tax |
| `interest_ops` | USD m | Senior interest in operations (tax-deductible) | debt |
| `taxable_income` | USD m | ebitda - tax_depreciation - interest_ops (before loss relief) | tax |
| `tax_paid` | USD m | Annual CIT (foreign share) + zakat (Saudi share) after 25%-capped loss relief, spread over the year's operating quarters | tax |
| `cfads` | USD m | ebitda - tax_paid - change_in_wc - maintenance_capex | cfads |
| `capex_spend` | USD m | Hard + soft construction cost (S-curve, incl. overrun) | construction |
| `idc` | USD m | Interest during construction (capitalised, funded by draws) | construction |
| `commitment_fee` | USD m | Fee on undrawn commitment | construction |
| `upfront_fee` | USD m | Arrangement fee at financial close | construction |
| `dsra_initial_funding` | USD m | DSRA funded in the last construction quarter | construction |
| `debt_draw` | USD m | Senior debt draw (pro rata with equity) | construction |
| `equity_contribution` | USD m | Sponsor equity contribution | construction |
| `rate_all_in_annual` | % | Swap rate + shock (+ unhedged share only, post-close) + margin | debt |
| `debt_opening` | USD m | Opening balance (incl. any refinancing draw that quarter) | debt |
| `refi_draw` | USD m | Increase in debt at refinancing (new amount - balance refinanced) | debt |
| `debt_drawdown` | USD m | Construction draws (same as `debt_draw`, zero in operations) | debt |
| `interest` | USD m | Opening balance x quarterly rate (construction = IDC) | debt |
| `principal` | USD m | Debt service - interest (sculpted) or fixed profile (stress) | debt |
| `debt_closing` | USD m | opening + drawdown - principal | debt |
| `debt_service` | USD m | interest + principal in operations | debt |
| `dscr` | x | cfads / debt_service | debt |
| `llcr` | x | PV(CFADS to final maturity, at debt rate) / opening balance | debt |
| `plcr` | x | PV(CFADS to PPA expiry, at debt rate) / opening balance | debt |
| `dsra_target` | USD m | Debt service due in the next `dsra_quarters` quarters | dsra |
| `cash_after_ds` | USD m | cfads - debt_service | waterfall |
| `dsra_open` / `dsra_close` | USD m | DSRA balance roll-forward | waterfall |
| `dsra_fund` | USD m | Initial DSRA funding from construction sources | waterfall |
| `dsra_topup` | USD m | Top-up from operating cash to target | waterfall |
| `dsra_release` | USD m | Release of excess over target (and full release at expiry) | waterfall |
| `dsra_draw` | USD m | Draw to cover a debt service shortfall | waterfall |
| `lockup_open` / `lockup_close` | USD m | Lock-up account balance | waterfall |
| `lockup_in` / `lockup_out` | USD m | Cash trapped / released | waterfall |
| `lockup_active` | 0/1 | Trailing-12m DSCR below lock-up level | waterfall |
| `dscr_ttm` | x | Trailing 4-quarter DSCR (covenant test) | waterfall |
| `sponsor_cure` | USD m | Equity injected when CFADS + reserves cannot meet debt service | waterfall |
| `distribution` | USD m | Cash paid to equity (incl. refinancing proceeds) | waterfall |
| `refi_proceeds` | USD m | Net refinancing proceeds to equity | model |
| `equity_cf` | USD m | -equity_contribution + distribution - sponsor_cure | returns |
| `project_cf_pre_tax` | USD m | -capex_spend + ebitda - change in WC - maintenance (unlevered, pre-tax) | returns |
| `project_cf_post_tax` | USD m | -capex_spend + cfads_unlevered | returns |
| `cfads_unlevered` | USD m | CFADS with tax computed without interest deductions | model |

## Annual view (`Result.annual`, Excel `Annual_CF`)

Flows are calendar-year sums of the quarterly columns. Balances (`debt_closing`, `dsra_close`, `lockup_close`,
`working_capital`, `mra_balance`, `dsra_target`) are year-end; `debt_opening` is prior year-end; `tariff_usd_mwh` is the
realised average (revenue / generation); `dscr` = annual CFADS / annual debt service; `llcr`/`plcr` are at the start of the year.

## Metrics (`Result.metrics`)

| Key | Definition |
|---|---|
| `total_uses`, `debt`, `equity` | Sources and uses totals |
| `gearing`, `debt_to_equity` | debt / total uses; debt / equity |
| `dscr_debt_capacity` | PV of CFADS / target DSCR over the tenor (before gearing cap) |
| `binding_constraint` | `DSCR`, `Gearing` or `Fixed (stress)` |
| `min_dscr`, `avg_dscr` | Quarterly DSCR over the repayment period |
| `min_annual_dscr`, `avg_annual_dscr` | Annual DSCR |
| `llcr_at_cod`, `min_llcr`, `plcr_at_cod` | Coverage ratios |
| `dsra_initial` | DSRA funded at COD |
| `avg_annual_debt_service`, `total_interest_ops` | Debt service statistics |
| `final_maturity`, `debt_tenor_from_cod_years`, `cod_date` | Dates |
| `project_irr_pre_tax`, `project_irr_post_tax`, `project_npv` | Unlevered returns |
| `equity_irr`, `equity_npv`, `equity_multiple`, `equity_payback_years_from_fc`, `avg_cash_yield`, `total_distributions` | Levered returns |
| `lockup_quarters`, `dsra_draw_quarters`, `sponsor_cure_total`, `default_quarters` | Covenant / stress outcomes |
| `year1_*` | First calendar year of operations |
| `refinanced`, `refi_proceeds` | Refinancing outcome |
| `cost_per_kwac` | Total uses / MWac (USD/kWac) |
