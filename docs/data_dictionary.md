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
| `generation_gwh` | GWh | Delivered energy: MWp x specific yield x seasonality x availability x generation factor x degradation x (1 - curtailment) | revenue |
| `curtailed_gwh` | GWh | Energy curtailed by the grid operator | revenue |
| `tariff_usd_mwh` | USD/MWh | PPA tariff (x tariff factor, escalation); merchant price after PPA expiry | revenue |
| `revenue` | USD m | (delivered + curtailed x deemed-energy share) x tariff | revenue |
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
| `tax_depreciation` | USD m | Declining balance (one pool, annual) on capitalised cost net of LDs, half added in each of the first two years; residual written off at end of life. Straight-line option | tax |
| `interest_ops` | USD m | Senior interest in operations (tax-deductible) | debt |
| `taxable_income` | USD m | ebitda - maintenance_expense - tax_depreciation - interest_ops (before loss relief) | tax |
| `profit_before_tax` | USD m | ebitda - maintenance_expense - book_depreciation - interest_ops (zakat basis) | tax |
| `cit` | USD m | Foreign share x 20% x (taxable income - losses used, capped at 25% of the year's profit); spread over operating quarters | tax |
| `zakat_base` | USD m | Annual base: max(profit + opening net current assets, profit, 0) | tax |
| `zakat` | USD m | Saudi share x zakat rate x zakat base | tax |
| `tax_accrued` | USD m | cit + zakat | tax |
| `tax_paid` | USD m | Year's accrued tax paid in Q2 of the following year (final year in the last quarter); or as accrued if the lag is off | tax |
| `tax_payable` | USD m | Cumulative tax_accrued - tax_paid | tax |
| `cfads` | USD m | ebitda - tax_paid - change_in_wc - maintenance_capex | cfads |
| `capex_spend` | USD m | Hard + soft construction cost (S-curve, incl. overrun) | construction |
| `idc` | USD m | Interest during construction (capitalised, funded by draws) | construction |
| `commitment_fee` | USD m | Fee on undrawn commitment | construction |
| `upfront_fee` | USD m | Arrangement fee at financial close | construction |
| `eca_premium` | USD m | ECA premium on the covered tranche, paid at financial close and financed | construction |
| `dsra_initial_funding` | USD m | DSRA funded in the last construction quarter | construction |
| `delay_lds` | USD m | EPC delay liquidated damages received in the last construction quarter (a construction source) | construction |
| `debt_draw` | USD m | Senior debt draw (pro rata, equity first or debt first, per `equity_funding`) | construction |
| `equity_contribution` | USD m | Sponsor equity contribution | construction |
| `rate_all_in_annual` | % | Swap rate + shock (+ unhedged share only, post-close) + margin + weighted tranche adjustment; quarterly rate = annual x day-count year fraction | debt |
| `debt_opening` | USD m | Opening balance (incl. any refinancing draw that quarter) | debt |
| `refi_draw` | USD m | Increase in debt at refinancing (new amount - balance refinanced) | debt |
| `debt_drawdown` | USD m | Construction draws (same as `debt_draw`, zero in operations) | debt |
| `interest` | USD m | Opening balance x quarterly rate (construction = IDC) | debt |
| `principal` | USD m | Debt service - interest (sculpted) or fixed profile (stress) | debt |
| `debt_closing` | USD m | opening + drawdown - principal | debt |
| `debt_service` | USD m | interest + principal in operations | debt |
| `interest_<tranche>` | USD m | Tranche share x opening balance x (all-in rate + tranche margin adjustment - weighted adjustment) | debt |
| `debt_closing_<tranche>` | USD m | Tranche share x closing balance (pari passu, pro-rata) | debt |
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
| `project_cf_pre_tax` | USD m | -capex_spend + delay LDs + ebitda - change in WC - maintenance (unlevered, pre-tax) | returns |
| `project_cf_post_tax` | USD m | -capex_spend + delay LDs + cfads_unlevered | returns |
| `cfads_unlevered` | USD m | CFADS with tax computed without interest deductions | model |
| `maintenance_expense` | USD m | sustaining_capex + inverter_replacement (expensed when incurred) | model |
| `book_depreciation` | USD m | Straight-line over the operating life to the end of the model | tax |
| `refi_fee` | USD m | Refinancing fee, expensed when refinancing closes | model |
| `net_income` | USD m | ebitda - maintenance_expense - book_depreciation - interest_ops - refi_fee - tax_accrued | model |
| `dividends` | USD m | Part of each distribution covered by retained earnings | model |
| `capital_return` | USD m | distribution - dividends (return of share capital / shareholder loans) | model |
| `ppe_net` | USD m | Capitalised cost (capex + IDC + fees - delay LDs) - cumulative book depreciation | model |
| `cash_and_reserves` | USD m | DSRA + lock-up account + MRA + initial-WC cash held at COD | model |
| `total_assets` | USD m | ppe_net + working_capital + cash_and_reserves | model |
| `share_capital` | USD m | Cumulative equity contributions + cures - capital returns | model |
| `retained_earnings` | USD m | Cumulative net income - dividends | model |
| `total_liabilities_and_equity` | USD m | debt_closing + tax_payable + share_capital + retained_earnings | model |
| `bs_check` | USD m | total_assets - total_liabilities_and_equity (zero in every quarter) | model |

## Annual view (`Result.annual`, Excel `Annual_CF`)

Flows are calendar-year sums of the quarterly columns. Balances (`debt_closing` and tranche balances, `dsra_close`,
`lockup_close`, `working_capital`, `mra_balance`, `dsra_target`, `tax_payable`, and every balance-sheet line) are year-end;
`zakat_base` is the year's base; `debt_opening` is prior year-end; `tariff_usd_mwh` is the
realised average (revenue / generation); `dscr` = annual CFADS / annual debt service; `llcr`/`plcr` are at the start of the year.

## Metrics (`Result.metrics`)

| Key | Definition |
|---|---|
| `total_uses`, `debt`, `equity` | Sources and uses totals |
| `gearing`, `debt_to_equity` | debt / funded uses (total uses less delay LDs); debt / equity |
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
| `delay_lds` | EPC delay LDs received |
| `cit_total`, `zakat_total` | Life-of-project CIT and zakat |
| `total_dividends`, `total_capital_return` | Split of distributions between dividends and return of capital |
| `min_share_capital`, `max_bs_diff` | Balance-sheet diagnostics |
