# Architecture

```mermaid
flowchart LR
    A[assumptions.py<br/>inputs + registers] --> T[timeline.py]
    T --> C[construction.py<br/>capex, funding, S&U]
    T --> R[revenue.py<br/>generation, tariff]
    T --> O[opex.py<br/>opex, MRA, WC]
    R --> M{{model.py<br/>orchestrator + financing loop}}
    O --> M
    C --> M
    M --> X[tax.py]
    X --> F[cfads.py]
    F --> D[debt.py<br/>rates, sculpting, corkscrew, ratios]
    D --> S[dsra.py]
    S --> W[waterfall.py]
    W --> RT[returns.py]
    M --> K[checks.py]
    M --> SC[scenarios.py]
    M --> SE[sensitivity.py]
    M --> FI[financing.py]
    SC & SE & FI & K --> AN[reporting/analysis.py]
    AN --> XL[reporting/excel.py<br/>.xlsx with live formulas]
    AN --> MD[reporting/memos.py<br/>lender, IC, financing, analysis pack]
    AN --> PP[reporting/deck.py<br/>.pptx]
    M --> UI[app/dashboard.py<br/>Streamlit + Plotly]
```

| Layer | Files | Responsibility |
|---|---|---|
| Inputs | `assumptions.py` | Frozen `Assumptions` dataclass; `with_()` for scenario overrides; assumption and source registers |
| Calculation | `timeline`, `construction`, `revenue`, `opex`, `tax`, `cfads`, `debt`, `dsra`, `waterfall`, `returns` | Pure NumPy functions, one schedule each, no I/O |
| Orchestration | `model.py` | Links schedules, solves circularities, builds quarterly + annual DataFrames and metrics |
| Analysis | `scenarios.py`, `sensitivity.py`, `financing.py`, `checks.py` | Re-run the model under overrides; validate every run |
| Reporting | `reporting/*` | Excel, Markdown memos, PowerPoint; all read one `build_analysis()` result |
| UI | `app/dashboard.py` | Live inputs, charts, scenario tables, Excel download |
| Tests | `tests/` | Maths, integrity, scenarios, outputs |

Design rules: every schedule is a function of `Assumptions` plus upstream arrays (traceable); no number is typed into a
report; deliverables regenerate from `python build_outputs.py`.
