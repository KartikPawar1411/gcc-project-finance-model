# GCC Project Finance Model: Utility-Scale Solar PPA

A project finance model and credit analysis platform for a 1,500 MWac utility-scale solar PV IPP in Saudi Arabia,
selling its output under a 25-year PPA. It covers construction funding, sculpted debt sizing, DSRA and the cash waterfall,
lender coverage ratios, sponsor returns, scenarios, sensitivities and alternative financing structures. Everything is
generated from one Python engine: an Excel model, a Streamlit dashboard, lender and IC memos, and a PowerPoint/PDF deck.

> **Project Rimal is hypothetical.** Inputs are benchmarked to public data on Saudi NREP / SPPC and UAE EWEC solar
> projects. Each input is labelled **PUBLIC** (reported fact), **BENCH** (market benchmark) or **ILLUS** (illustrative
> assumption). None of them are the financing terms of a real transaction. The model is for training and interview
> demonstration only and is not investment advice.

![Dashboard](docs/screenshots/dashboard_overview.png)

## Base-case results

| | |
|---|---|
| Capacity | 1,500 MWac / 1,950 MWp, single-axis tracker, bifacial |
| PPA | 25-year BOO, flat USD 14.50/MWh (between public Round 6 awards of 13.61 and 14.87) |
| Financial close / COD | Jan-2027 / Jan-2029 (8-quarter build) |
| Total project cost | USD 667.0m (USD 445/kWac), including IDC, fees, DSRA and initial working capital |
| Senior debt / equity | USD 533.6m / USD 133.4m: **80% gearing, and the gearing cap is the binding constraint** |
| Debt terms | Sculpted at 1.20x P50 DSCR, 23 years from COD, 2-year PPA tail, swap 3.75% + 100-145 bp |
| DSCR (min = avg) / LLCR / PLCR | **1.30x** / 1.30x / 1.35x |
| Project IRR (unlevered) | 6.36% pre-tax / **5.68%** post-tax |
| Equity IRR (levered, post-tax) | **7.90%**; 2.77x multiple; 13.5-year payback from FC |
| Break-evens | Tariff for an 8% equity IRR is USD 14.53/MWh. Debt still covers 1.00x with a 17.7% generation shortfall or a 60% opex increase |

Run `python build_outputs.py` to regenerate the full numbers in `outputs/`.

## Quick start

Requires Python 3.11 or newer. It was developed on Python 3.15 for Windows.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest                       # 44 tests
.venv\Scripts\python build_outputs.py                # Excel, memos, deck, CSVs -> outputs/
.venv\Scripts\python -m streamlit run app/dashboard.py
```

macOS and Linux use the same commands with `.venv/bin/python`.

Use the engine directly:

```python
from pfmodel.assumptions import BASE
from pfmodel.model import run_model

r = run_model(BASE.with_(tariff_usd_mwh=14.0, capex_overrun=0.10))
r.metrics["equity_irr"], r.metrics["min_dscr"]
r.q        # quarterly model (65 columns)
r.annual   # annual reporting view
```

## Deliverables

| # | Deliverable | File |
|---|---|---|
| 1 | Integrated financial model (Excel) | `outputs/gcc_solar_project_finance_model.xlsx` |
| 2 | Interactive dashboard | `app/dashboard.py` |
| 3 | Sources and uses | Excel `Sources_Uses`; `outputs/analysis_pack.md` §1 |
| 4 | Debt sizing and sculpting | Excel `Debt_Sizing`, `Debt_Quarterly`; analysis pack §2 |
| 5 | DSCR and LLCR analysis | Excel `Annual_CF`, `Debt_Quarterly`; analysis pack §3 |
| 6 | Sponsor equity returns | Excel `Returns`; analysis pack §4 |
| 7 | Scenarios and sensitivities | Excel `Scenarios`, `Tornado`, `Sensitivities`; analysis pack §5-8 |
| 8 | Lender credit memo | `outputs/lender_credit_memo.md` |
| 9 | Sponsor IC memo | `outputs/sponsor_ic_memo.md` |
| 10 | Financing structure recommendation | `outputs/financing_structure_recommendation.md` |
| 11 | Presentation | `outputs/project_finance_presentation.pptx` (+ `.pdf`) |
| 12 | Technical documentation | `docs/methodology.md`, `docs/architecture.md`, `docs/data_dictionary.md` |

The memos and deck are generated from the model run, so every figure in them traces back to an input. `build_outputs.py`
does not create the PDF. That copy was exported from the `.pptx` with Microsoft PowerPoint.

## Repository structure

```
gcc-project-finance-model/
├── pfmodel/                    calculation engine (pure functions, no I/O)
│   ├── assumptions.py          inputs, assumption register, source register
│   ├── timeline.py             quarterly timeline, COD, operating years
│   ├── construction.py         capex S-curve, IDC/fee funding loop, sources & uses
│   ├── revenue.py              generation, degradation, PPA revenue
│   ├── opex.py                 opex, maintenance reserve (MRA), working capital
│   ├── tax.py                  depreciation, CIT (foreign share) + zakat (Saudi share)
│   ├── cfads.py                CFADS
│   ├── debt.py                 rates, sculpting, corkscrew, refinancing, DSCR/LLCR/PLCR
│   ├── dsra.py                 DSRA target
│   ├── waterfall.py            DSRA, lock-up, sponsor cure, distributions
│   ├── returns.py              IRR, NPV, multiple, payback
│   ├── model.py                orchestrator + circularity solver
│   ├── scenarios.py            cases, single-factor stresses, tornado
│   ├── sensitivity.py          2-D tables, debt-sizing engine, break-even solver
│   ├── financing.py            capital-structure comparison
│   ├── checks.py               21 integrity checks
│   └── reporting/              analysis bundle, Excel, memos, PowerPoint
├── app/dashboard.py            Streamlit + Plotly dashboard
├── tests/                      pytest suite
├── docs/                       methodology, architecture, data dictionary, registers, screenshots
├── outputs/                    generated deliverables
└── build_outputs.py            regenerates outputs/ and the registers
```

The full module diagram is in [docs/architecture.md](docs/architecture.md).

## Methodology in brief

- **Quarterly** schedules from financial close to PPA expiry, with an annual view for reporting. A COD delay takes
  quarters out of the PPA term because the term runs from scheduled COD.
- **Debt sculpting.** In each quarter, debt service = CFADS / target DSCR. Debt = PV of that debt service at the
  all-in rate, capped at 80% of total uses. When the cap binds, debt service is scaled down evenly, so the DSCR stays
  flat above target.
- **Circularities** (IDC and fees vs debt size, and interest tax shield vs CFADS vs debt) are solved by explicit
  fixed-point iteration to 1e-8. The model contains no hidden circular references.
- **Reserves.** A 6-month DSRA is funded at COD. A maintenance reserve account pre-funds the mid-life inverter
  replacement, so a single expensive year does not force negative principal.
- **Waterfall.** CFADS pays debt service. Any shortfall is met first from the lock-up account, then the DSRA, then a
  sponsor cure. Surplus cash tops up the DSRA, then passes the lock-up test (trailing 12-month DSCR < 1.10x), then is
  distributed.
- **Two views of every stress.** *Re-sized* re-sculpts the debt, which shows the sponsor's maximum debt capacity before
  close. *Debt held* keeps the base debt package, which is the lender's downside view after close. Post-close rate
  shocks affect only the unhedged 10% of debt.
- **Returns.** Unlevered project IRR (pre- and post-tax) is shown separately from levered equity IRR, along with NPV,
  multiple, payback and cash yield.

Formulas and simplifications are documented in [docs/methodology.md](docs/methodology.md).

## Validation

- **21 integrity checks on every run:** sources = uses; debt, DSRA, lock-up and MRA corkscrews; waterfall
  reconciliation by quarter and over the project life; debt fully repaid by maturity; no negative balances or negative
  principal; DSCR re-computation; NPV at IRR = 0; gearing within the cap; construction draws only before COD;
  convergence.
- **44 pytest tests.** These include closed-form IRR answers, PV of debt service = debt, a hand calculation of year-1
  generation, the blended tax rate, LLCR = DSCR for uncapped sculpting, and all 21 checks across every scenario,
  stress and financing structure, in both the re-sized and debt-held views (36 model runs).
- **Excel cross-check.** The workbook was recalculated in Microsoft Excel. Excel's own `IRR`, `NPV`, corkscrew and
  sources = uses formulas match the engine to about 1e-12.

## Data sources and assumptions

- [docs/source_register.md](docs/source_register.md) lists 14 public sources: ACWA Power, PIF, Masdar, SPPC Round 6
  award coverage, IRENA, PwC, MISA, FRED and pv magazine. Each source has a verification status. The facts were
  gathered from web-search summaries, and the primary documents should be read before relying on them.
- [docs/assumption_register.md](docs/assumption_register.md) lists every input with its value, classification and
  basis.
- **Not sourced:** project-specific yield (no site was chosen, so the P50 figure is illustrative), loan margins and
  DSCR covenants (they are not public for GCC IPPs), and O&M contract pricing.

## Limitations

- **The total cost of USD 445/kWac is below every public benchmark** (Sudair ~616, IRENA 2024 global 691, and the
  KSA 15 GW portfolio ~547 including wind). It reflects post-2023 module prices, but it is aggressive and needs EPC
  bids to confirm it.
- **Zakat** is applied to taxable income instead of the balance-sheet zakat base. Tax depreciation is straight-line,
  not the KSA declining-balance groups, and tax is paid in the year it accrues.
- **No terminal value or merchant tail** after the PPA expires. That is conservative for the sponsor case.
- **Equity funds pro-rata with debt.** The model has no equity bridge or shareholder loans, and no retained-earnings
  test on dividends.
- **Rates** compound quarterly at a simple rate with no day count, and there is a single senior tranche (no
  ECA/commercial/Islamic split).
- **Not modelled:** EPC delay liquidated damages, insurance recoveries and curtailment compensation.
- **The Excel workbook is an export.** Derived lines (subtotals, CFADS, corkscrew, DSCR, waterfall, IRR) are live
  formulas, but the input lines are engine values. It is not a standalone formula-driven model with its own
  circularity switch.

## Possible extensions

- Lender sizing on the lower of P50 at 1.20x and P90 (1-year) at 1.00-1.05x, using an energy yield report.
- A full KSA zakat base and declining-balance tax depreciation.
- Multiple tranches (ECA, commercial, Islamic) with separate margins and tenors.
- A UAE (EWEC) variant: 30-year PPA and 9% UAE corporate tax.
- Monte Carlo on yield, availability and degradation.
