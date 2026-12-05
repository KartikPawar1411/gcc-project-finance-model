# Model Methodology

## 1. Scope and conventions

* **Project**: Project Rimal, a hypothetical 1,500 MWac / 1,950 MWp single-axis-tracker bifacial PV IPP in Saudi Arabia,
  selling all output to a state single buyer (SPPC-style) under a 25-year build-own-operate PPA at a flat USD tariff.
* **Periodicity**: quarterly from financial close (1-Jan-2027) to PPA expiry (scheduled COD + 25 years), plus an
  optional merchant tail (off in base); annual view for reporting. Array length is fixed, so a delay shortens
  operations instead of extending the model. Interest accrues on ACT/360 (30/360 option).
* **Currency**: USD millions. SAR is pegged at 3.75/USD, so SAR costs are treated as USD costs.
* **Classification**: every input is tagged PUBLIC / BENCH / ILLUS in `pfmodel/assumptions.py` and `docs/assumption_register.md`.

## 2. Calculation flow

```
Assumptions -> Timeline -> Capex S-curve ------------------------------+
                        -> Generation -> Revenue -> EBITDA -> WC, MRA  |
                                                       |               v
          +----------------- financing loop (fixed-point) -------------------+
          | Construction funding (IDC, fees, DSRA, initial WC; pro-rata D/E)  |
          | Tax (depreciation on capitalised cost, interest deduction)        |
          | CFADS = EBITDA - tax - dWC - maintenance                           |
          | Debt = min(PV(CFADS/DSCR), gearing cap x uses)  -> sculpted DS     |
          | Optional refinancing re-sculpt  -> interest, DSRA target           |
          +--------------------- until change < 1e-8 ---------------------------+
                        -> Waterfall (DSRA, lock-up, cure, distributions)
                        -> Ratios (DSCR, LLCR, PLCR) -> Returns -> Checks
```

## 3. Schedules

| # | Schedule | Method |
|---|---|---|
| 1 | Construction | Capex S-curve over 8 quarters; a construction delay stretches the cumulative curve; grid/COD delay adds idle quarters with IDC |
| 2 | Sources & uses | Uses = hard costs + IDC + upfront + commitment fees + ECA premium + initial DSRA + initial WC; sources = debt + equity + EPC delay LDs (contractor delay only, capped). Funding order: pro-rata, equity first or debt first |
| 3 | Capex | EPC + contingency + development + grid + land, x (1 + overrun) |
| 4 | Revenue | (Delivered + curtailed x deemed-energy share) x tariff; tariff flat unless escalation set; merchant price after PPA expiry |
| 5 | Generation | MWp x P50 yield x seasonality x availability x (1 - degradation)^(op year - 1) x (1 - curtailment) |
| 6 | Opex | O&M, insurance, land, G&A; inflated by calendar year |
| 7 | EBITDA | Revenue - opex |
| 8 | Tax | CIT: taxable = EBITDA - maintenance - declining-balance tax depreciation (half of additions in year 1, half in year 2) - interest; annual; losses carried forward with a 25% utilisation cap; foreign share x 20%. Zakat: Saudi share x 2.5777% x max(net profit + opening net current assets, net profit, 0). Paid in Q2 of the following year |
| 9 | Working capital | Receivable / payable days; first-quarter build funded at COD; unwinds at expiry |
| 10 | CFADS | EBITDA - tax paid - dWC - sustaining capex - MRA contribution |
| 11 | Debt drawdown | Pro-rata with equity at the solved gearing |
| 12 | Repayment | Sculpted: DS_t = CFADS_t / DSCR x scale; principal = DS - interest |
| 13 | Interest | Opening balance x (swap + margin step-up + weighted tranche adjustment) x ACT/360 year fraction; construction interest capitalised; reported by tranche (pari passu, pro-rata) |
| 14 | DSRA | Target = next 2 quarters' DS; funded at COD; top-up/release/draw in waterfall |
| 15 | Waterfall | CFADS -> DS -> (shortfall: lock-up acct, DSRA, sponsor cure) -> DSRA top-up -> lock-up test -> distribution |
| 16 | Equity cash flows | -contributions + distributions - cures |
| 17 | Returns | Quarterly IRR by bisection, annualised (1+r)^4-1; NPV at cost of equity; multiple; payback |
| 18 | Income statement | Net income = EBITDA - maintenance - book depreciation (straight-line to end of life) - interest - refinancing fee - tax accrued; dividends only out of retained earnings, the rest is a return of capital |
| 19 | Balance sheet | PP&E + working capital + reserve cash = debt + tax payable + share capital + retained earnings, checked every quarter |

## 4. Debt sizing and sculpting

For repayment quarters t = COD ... COD + tenor:

* Target debt service `DS_t = max(CFADS_t, 0) / DSCR_target`
* Discount factor `DF_t = prod_{k <= t} 1 / (1 + r_k)` with `r_k` the quarterly all-in rate
* DSCR capacity `D* = sum_t DS_t x DF_t`
* Debt raised `D = min(D*, gearing_max x total uses)`; if the cap binds, `DS_t` is scaled by `D / D*`, so DSCR is
  flat at `DSCR_target x D*/D`.

Because debt = PV of debt service at the debt rate, the closing balance at maturity is zero by construction, and the
LLCR at COD equals the sculpted DSCR (a test in `tests/test_model.py`).

**Circularities.** Total uses depend on IDC and fees, which depend on the debt amount, which depends on total uses
(gearing cap) and on CFADS, which depends on tax, which depends on interest. All are solved by explicit fixed-point
iteration with a convergence tolerance of 1e-8 (typically 10-20 iterations). No circular formula is hidden anywhere.

**Maintenance reserve.** A mid-life inverter replacement would make CFADS dip below interest, forcing negative
principal in a sculpted profile. The MRA spreads its nominal cost over the earlier operating years.

**Hedging.** Re-sized cases apply the full rate shock (pre-close swap pricing). Base-debt-held cases apply it only to
the unhedged share `(1 - hedge_ratio)`.

**Refinancing.** At the start of operating year N the outstanding balance is replaced by a new loan sculpted at the
refinancing DSCR and lower margin; net proceeds (new debt - balance - fee) go to equity.

**Tax.** KSA taxes the foreign share at 20% CIT and the Saudi share through zakat. Tax depreciation uses the
declining-balance method on one plant-and-machinery pool at the 25% group rate. Half of the cost enters the pool
in the first operating year and half in the second (KSA half-additions rule); the residual is written off at the end
of life. Putting the whole plant in the 25% group (no 5% buildings) needs tax advice. Front-loaded deductions create early losses, and because losses can
shelter at most 25% of a year's profit, much of the shield is deferred or lost. The zakat base is simplified to
net profit plus opening net current assets (for an SPV, equity + long-term debt - fixed assets), floored at net
profit, which is the regulatory minimum. The rate is 2.5% x 365/354 for a Gregorian year. The year's liability is
paid about 120 days after year-end (Q2), so CFADS benefits from the deferral; advance CIT payments are not modelled.

**Funding order.** Pro-rata draws at the solved gearing (base), equity first, or debt first (back-ended equity,
normally backed by an LC whose cost is not modelled). Debt first raises IDC but improves the equity IRR.

**Delay LDs.** A contractor delay earns delay LDs at a fixed rate per quarter up to a cap on the EPC price. They are
received at COD and reduce funded uses and capitalised cost. A grid or COD delay earns none.

**Tranches.** Commercial, ECA-covered and Islamic (Ijara) tranches are drawn and repaid pro-rata and rank pari passu,
so sizing is unchanged; each pays its own margin adjustment, and the weighted adjustment feeds the all-in rate.

## 5. Ratios

* DSCR_t = CFADS_t / DS_t; annual DSCR = annual CFADS / annual DS; covenant test on trailing 4 quarters.
* LLCR_t = PV(CFADS over remaining loan life) / opening debt_t.
* PLCR_t = PV(CFADS to PPA expiry) / opening debt_t.

## 6. Returns

* **Unlevered project IRR** - capex (excluding financing costs) against CFADS computed with tax that ignores interest. Shown
  pre-tax and post-tax.
* **Levered equity IRR** - equity contributions against distributions (including reserve releases and refinancing
  proceeds) less cures.
* NPV at an illustrative 8% cost of equity; payback measured from financial close.

## 7. Scenarios and sensitivities

Each scenario is run twice:

1. **Re-sized** - debt re-sculpted to the stressed CFADS. Shows maximum debt capacity and the sponsor's view before close.
2. **Base debt held** - base-case amount and principal profile kept (shifted by whole years if COD is late, so
   seasonality still lines up). Shows what lenders face after close: DSCR, LLCR, DSRA draws, lock-ups, cures.

Two-variable tables: tariff x capex, generation x opex, rate x tenor, target DSCR x tenor. A tornado ranks single-factor
stresses; a bisection solver finds break-evens (e.g. the tariff at which equity IRR = cost of equity).

## 8. Validation

* 26 automated integrity checks per run (`pfmodel/checks.py`), enforced for every scenario in `tests/`, including
  balance sheet = 0 in every quarter, tax payable settled, PP&E fully depreciated and tranche interest summing to total.
* Independent tests: closed-form IRR, PV of debt service = debt, year-1 generation hand calculation, blended tax rate.
* Excel workbook recalculated in Microsoft Excel: all ~1,140 live formulas, including the operations lines driven by
  the named inputs on the `Drivers` sheet, match the engine's cached values to within 1e-9.

## 9. Simplifications (see README "Limitations")

Zakat base simplified (no detailed adjustments under the zakat regulations); one tax depreciation pool; no advance CIT
payments; tranches pro-rata (no separate tenors; flat illustrative ECA premium); no LC cost for back-ended equity; capital returns are
not split between share capital and shareholder loans; insurance recoveries and deemed-COD payments not modelled; the
Excel workbook recalculates operations from its own inputs but takes tax, financing and the waterfall from the engine.
