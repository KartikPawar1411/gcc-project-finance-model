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
| PPA | 25-year BOO, flat USD 14.50/MWh (between public Round 6 awards of 13.60 and 14.90) |
| Financial close / COD | Jan-2027 / Jan-2029 (8-quarter build) |
| Total project cost | USD 675.3m (USD 450/kWac), including IDC, fees, the ECA premium, DSRA and initial working capital |
| Senior debt / equity | USD 540.2m / USD 135.1m: **80% gearing, and the gearing cap is the binding constraint** |
| Debt terms | Sculpted at 1.20x P50 DSCR, 23 years from COD, 2-year PPA tail, swap 3.75% + 100-145 bp, ACT/360; commercial / ECA / Islamic tranches pari passu |
| DSCR (min = avg) / LLCR / PLCR | **1.26x** / 1.26x / 1.31x |
| Tax | CIT USD 43.3m (declining-balance depreciation with the half-additions rule, 25% loss-utilisation cap) and zakat USD 12.4m over the life, paid in Q2 of the following year |
| Project IRR (unlevered) | 6.36% pre-tax / **5.87%** post-tax |
| Equity IRR (levered, post-tax) | **6.97%**; 2.51x multiple; 14.75-year payback from FC; USD 135.1m of the USD 338.5m distributed is a return of capital, not a dividend |
| Break-evens | Tariff for an 8% equity IRR is USD 14.81/MWh. Debt still covers 1.00x with a 14.6% generation shortfall or a 52% opex increase |

Run `python build_outputs.py` to regenerate the full numbers in `outputs/`.

## Quick start

Requires Python 3.11 or newer. It was developed on Python 3.15 for Windows.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest                       # 58 tests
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
r.q        # quarterly model, including income statement and balance sheet
r.annual   # annual reporting view
```

## Deliverables

| # | Deliverable | File |
|---|---|---|
| 1 | Integrated financial model (Excel) | `outputs/gcc_solar_project_finance_model.xlsx` (operations driven by named inputs on `Drivers`) |
| 2 | Interactive dashboard | `app/dashboard.py` |
| 3 | Sources and uses | Excel `Sources_Uses`; `outputs/analysis_pack.md` §1 |
| 4 | Debt sizing and sculpting | Excel `Debt_Sizing`, `Debt_Quarterly`; analysis pack §2 |
| 5 | DSCR and LLCR analysis | Excel `Annual_CF`, `Debt_Quarterly`; analysis pack §3 |
| 6 | Sponsor equity returns | Excel `Returns`; analysis pack §4 |
| 7 | Scenarios and sensitivities | Excel `Scenarios`, `Tornado`, `Sensitivities`; analysis pack §5-8 |
| 8 | Lender credit memo | `outputs/lender_credit_memo.md` (includes an illustrative syndication section) |
| 9 | Sponsor IC memo | `outputs/sponsor_ic_memo.md` |
| 10 | Financing structure recommendation | `outputs/financing_structure_recommendation.md` |
| 11 | Presentation | `outputs/project_finance_presentation.pptx` (+ `.pdf`) |
| 12 | Technical documentation | `docs/methodology.md`, `docs/architecture.md`, `docs/data_dictionary.md` |
| 13 | Web slide deck, one-page credit summary and dashboard redesign | `design/` (see below) |

The memos and deck are generated from the model run, so every figure in them traces back to an input. `build_outputs.py`
does not create the PDF. That copy was exported from the `.pptx` with Microsoft PowerPoint.

## Presentation design

`design/` holds a second presentation layer in the same navy and blue palette as the Excel, PowerPoint and dashboard:

- `design/slides/project/`: a 16-slide web deck (one HTML file per slide plus a shared `deck.css`).
  `design/gen_deck.py` regenerates every slide from the live model:
  `PYTHONPATH=. python design/gen_deck.py design/slides`. Previews are in `design/preview/`.
- `design/canvas/project/`: a one-page credit summary (`Main.dc.html`) and a dashboard redesign mock-up (`Dashboard.dc.html`).
  The figures in both are copied from the base case.

![Deck preview](design/preview/deck_slides_1.png)

## Repository structure

```
gcc-project-finance-model/
├── pfmodel/                    calculation engine (pure functions, no I/O)
│   ├── assumptions.py          inputs, assumption register, source register
│   ├── timeline.py             quarterly timeline, COD, operating years
│   ├── construction.py         capex S-curve, IDC/fee funding loop, sources & uses
│   ├── revenue.py              generation, degradation, PPA revenue
│   ├── opex.py                 opex, maintenance reserve (MRA), working capital
│   ├── tax.py                  book/tax depreciation, CIT (foreign share), zakat base (Saudi share), payment lag
│   ├── cfads.py                CFADS
│   ├── debt.py                 rates, sculpting, corkscrew, refinancing, DSCR/LLCR/PLCR
│   ├── dsra.py                 DSRA target
│   ├── waterfall.py            DSRA, lock-up, sponsor cure, distributions
│   ├── returns.py              IRR, NPV, multiple, payback
│   ├── model.py                orchestrator, circularity solver, income statement, balance sheet
│   ├── scenarios.py            cases, single-factor stresses, tornado
│   ├── sensitivity.py          2-D tables, debt-sizing engine, break-even solver
│   ├── financing.py            capital-structure comparison
│   ├── syndication.py          illustrative MLA underwriting, final holds, fees and lender groups
│   ├── checks.py               26 integrity checks
│   └── reporting/              analysis bundle, Excel, memos, PowerPoint
├── app/dashboard.py            Streamlit + Plotly dashboard
├── tests/                      pytest suite
├── docs/                       methodology, architecture, data dictionary, registers, screenshots
├── design/                     web slide deck, credit one-pager, dashboard redesign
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
- **Tax.** CIT on the foreign share uses KSA declining-balance depreciation and the 25% loss-utilisation cap. Zakat on
  the Saudi share uses a simplified balance-sheet base (net profit + opening net current assets, floored at net profit).
  Tax is paid in Q2 of the following year.
- **Financial statements.** Income statement and balance sheet every quarter, balanced to zero. Distributions are
  dividends only up to retained earnings; the rest is a return of capital.
- **Syndication (illustrative).** The USD 540m is underwritten by 9 MLAs across the three tranches and sold down to
  7 participants (16 lenders). The 1.25% upfront fee pays tiered participation fees on final holds, and the residual is
  the MLAs' underwriting fee; totals tie to the upfront fee in sources and uses. A 4% ECA premium on the covered tranche is paid to the ECA
  and financed. Shown in the lender memo, the deck, the `Syndication` Excel sheet and the Financing tab. Lender names are generic and the terms are not from any
  transaction.
- **Options** (off or neutral in base): merchant tail after the PPA, grid curtailment with deemed-energy compensation,
  EPC delay LDs, equity-first or debt-first funding, 30/360 day count, straight-line tax depreciation.
- **Returns.** Unlevered project IRR (pre- and post-tax) is shown separately from levered equity IRR, along with NPV,
  multiple, payback and cash yield.

Formulas and simplifications are documented in [docs/methodology.md](docs/methodology.md).

## Validation

- **26 integrity checks on every run:** sources = uses; debt, DSRA, lock-up, MRA and tax-payable corkscrews; balance
  sheet balances in every quarter; waterfall reconciliation by quarter and over the project life; debt repaid within the
  PPA term; no negative balances or negative principal; dividends only out of retained earnings; PP&E fully
  depreciated; tranche interest = total interest; DSCR re-computation; NPV at IRR = 0; gearing within the cap;
  construction draws only before COD; convergence.
- **58 pytest tests.** These include closed-form IRR answers, syndication holds and fees tying to the debt and upfront fee, the financed ECA premium, payback with back-ended equity, PV of debt service = debt, a hand calculation of year-1
  generation, CIT on the foreign share, the declining-balance and loss-cap rules, the zakat base floor and rate, tax
  paid in Q2, dividend classification, merchant tail, funding order, ACT/360, delay LDs, deemed energy, LLCR = DSCR
  for uncapped sculpting, and all 26 checks across every scenario, stress and financing structure in both the
  re-sized and debt-held views (40 model runs).
- **Excel cross-check.** The workbook was recalculated in Microsoft Excel. All ~1,140 live formulas, including Excel's
  own `IRR` and `NPV` and the operations lines driven by named inputs, match the engine's values to within 1e-9.

## Data sources and assumptions

- [docs/source_register.md](docs/source_register.md) lists 26 public sources. Each page was opened on 1-Dec-2026 and the
  *verification* column records what it showed. Five pages could not be opened (404, firewall, refused connection or bot check); they are
  kept as an audit trail, and their facts are re-cited to pages that did open.
- [docs/assumption_register.md](docs/assumption_register.md) lists every input with its value, classification and
  basis.
- **Not sourced:** project-specific yield (no site was chosen, so the P50 figure is illustrative), loan margins and
  DSCR covenants (they are not public for GCC IPPs), and O&M contract pricing.

## Limitations

- **The total cost of USD 450/kWac is below every public benchmark** (Sudair ~605, Haden/Muwayh/Al Khushaybi ~582,
  IRENA 2024 global 691, the KSA 15 GW portfolio ~547 and Round 6 ~533 blended, both including wind). It reflects post-2023 module prices, but it is
  aggressive and needs EPC bids to confirm it.
- **Tax is simplified.** The whole plant sits in one declining-balance pool at 25%. The 25% rate and the half-additions rule are
  confirmed [S16], but putting the whole plant in that group (no 5% buildings) needs tax advice; straight-line is an option. The
  zakat base leaves out the detailed adjustments in the zakat regulations, and advance CIT payments are not modelled.
- **Tranches are pro-rata and pari passu.** They have no separate tenors, a flat illustrative ECA premium (not risk-based) and no Islamic-structure
  mechanics (Ijara rent is treated as interest).
- **Back-ended equity has no LC cost**, and returns of capital are not split between share capital and shareholder loans.
- **The merchant tail is a placeholder.** KSA has no merchant market, so it stands for an uncontracted extension at an
  assumed price, and it is off in the base case.
- **Not modelled:** insurance recoveries, deemed-COD payments from the offtaker, and P90 sizing (it needs an energy
  yield report).
- **The Excel workbook is a hybrid.** Operations lines recalculate from named inputs on `Drivers` when COD falls on
  1 January. Tax, financing, the waterfall and the balance sheet balances are engine values with live subtotals and
  checks. It has no circularity switch of its own.

## Possible extensions

- Lender sizing on the lower of P50 at 1.20x and P90 (1-year) at 1.00-1.05x, using an energy yield report.
- Tranches with separate tenors and amortisation (ECA vs commercial), a risk-based ECA premium and Islamic Ijara mechanics.
- A UAE (EWEC) variant: EWEC PPA terms and 9% UAE corporate tax.
- Monte Carlo on yield, availability and degradation.
