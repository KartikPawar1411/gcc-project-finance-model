"""Excel export of the integrated model.

The Python engine is the calculation master. In the workbook, input lines are written as
values (blue font) and every derived line (subtotals, EBITDA, CFADS, debt corkscrew, DSCR,
cash waterfall, IRR) is a LIVE Excel formula on those lines, so a reviewer can trace and
re-perform the arithmetic. Each formula is also stored with the engine's value as its cached
result, and a Checks sheet compares formula results with engine outputs.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name, xl_rowcol_to_cell

from ..assumptions import SOURCES, register_rows
from ..checks import run_checks

NAVY, GREY = "#1F3864", "#F2F2F2"


def _fmt(wb):
    f = {}
    f["title"] = wb.add_format({"bold": True, "font_size": 16, "font_color": NAVY})
    f["sub"] = wb.add_format({"italic": True, "font_color": "#7F7F7F"})
    f["hdr"] = wb.add_format({"bold": True, "font_color": "white", "bg_color": NAVY, "border": 1, "text_wrap": True,
                              "valign": "vcenter"})
    f["sec"] = wb.add_format({"bold": True, "bg_color": GREY})
    f["inp"] = wb.add_format({"num_format": "#,##0.0;(#,##0.0);-", "font_color": "#0000FF"})
    f["num"] = wb.add_format({"num_format": "#,##0.0;(#,##0.0);-"})
    f["tot"] = wb.add_format({"num_format": "#,##0.0;(#,##0.0);-", "bold": True, "top": 1})
    f["x"] = wb.add_format({"num_format": '0.00"x";-0.00"x";-'})
    f["pct"] = wb.add_format({"num_format": "0.0%"})
    f["pct2"] = wb.add_format({"num_format": "0.00%"})
    f["int"] = wb.add_format({"num_format": "0"})
    f["date"] = wb.add_format({"num_format": "yyyy-mm-dd"})
    f["wrap"] = wb.add_format({"text_wrap": True, "valign": "top"})
    f["ok"] = wb.add_format({"bg_color": "#C6EFCE", "font_color": "#006100"})
    f["bad"] = wb.add_format({"bg_color": "#FFC7CE", "font_color": "#9C0006"})
    f["bold"] = wb.add_format({"bold": True})
    return f


def _df(ws, df, r0, c0, f, num_fmt=None, index=True):
    """Write a DataFrame as a formatted table; returns next free row."""
    cols = ([df.index.name or ""] if index else []) + [str(c) for c in df.columns]
    for j, c in enumerate(cols):
        ws.write(r0, c0 + j, c, f["hdr"])
    for i, (idx, row) in enumerate(df.iterrows()):
        j0 = 0
        if index:
            ws.write(r0 + 1 + i, c0, str(idx)); j0 = 1
        for j, v in enumerate(row):
            fm = (num_fmt or {}).get(df.columns[j], f["num"]) if isinstance(num_fmt, dict) else (num_fmt or f["num"])
            if isinstance(v, (float, np.floating)) and not np.isfinite(v):
                ws.write_blank(r0 + 1 + i, c0 + j0 + j, None)
            elif isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
                ws.write_number(r0 + 1 + i, c0 + j0 + j, float(v), fm)
            else:
                ws.write(r0 + 1 + i, c0 + j0 + j, str(v))
    return r0 + len(df) + 2


# (label, key in annual df or None, kind) - kind: 'v' value input, 'f' formula, 'sec' section header
ANNUAL_LINES = [
    ("OPERATIONS", None, "sec"),
    ("Generation (GWh)", "generation_gwh", "v"),
    ("Tariff (USD/MWh)", "tariff_usd_mwh", "v"),
    ("Revenue", "revenue", "f:={generation_gwh}*{tariff_usd_mwh}/1000"),
    ("O&M", "opex_oandm", "v"), ("Insurance", "opex_insurance", "v"),
    ("Land lease", "opex_land_lease", "v"), ("SPV admin", "opex_spv_admin", "v"),
    ("Total opex", "total_opex", "f:={opex_oandm}+{opex_insurance}+{opex_land_lease}+{opex_spv_admin}"),
    ("EBITDA", "ebitda", "f:={revenue}-{total_opex}"),
    ("TAX", None, "sec"),
    ("Tax depreciation", "tax_depreciation", "v"),
    ("Senior interest (operations)", "interest_ops", "v"),
    ("Taxable income (pre loss relief)", "taxable_income", "f:={ebitda}-{tax_depreciation}-{interest_ops}"),
    ("Tax paid (CIT + zakat)", "tax_paid", "v"),
    ("CFADS", None, "sec"),
    ("Change in working capital", "change_in_wc", "v"),
    ("Sustaining capex", "sustaining_capex", "v"),
    ("MRA contribution (inverter reserve)", "mra_contribution", "v"),
    ("CFADS", "cfads", "f:={ebitda}-{tax_paid}-{change_in_wc}-{sustaining_capex}-{mra_contribution}"),
    ("SENIOR DEBT", None, "sec"),
    ("Opening balance", "debt_opening", "f:prev_closing"),
    ("Drawdowns (construction)", "debt_drawdown", "v"),
    ("Refinancing draw", "refi_draw", "v"),
    ("Principal repaid", "principal", "v"),
    ("Closing balance", "debt_closing", "f:={debt_opening}+{debt_drawdown}+{refi_draw}-{principal}"),
    ("Debt service (operations)", "debt_service", "f:={interest_ops}+{principal}"),
    ("DSCR", "dscr", "f:=IF({debt_service}>0.000001,{cfads}/{debt_service},\"\")"),
    ("CASH WATERFALL", None, "sec"),
    ("Cash after debt service", "cash_after_ds", "f:={cfads}-{debt_service}"),
    ("DSRA top-up", "dsra_topup", "v"), ("DSRA release", "dsra_release", "v"), ("DSRA draw", "dsra_draw", "v"),
    ("Lock-up trapped", "lockup_in", "v"), ("Lock-up released", "lockup_out", "v"),
    ("Sponsor cure", "sponsor_cure", "v"), ("Refinancing proceeds", "refi_proceeds", "v"),
    ("Distributions", "distribution",
     "f:={cash_after_ds}-{dsra_topup}+{dsra_release}+{dsra_draw}-{lockup_in}+{lockup_out}+{sponsor_cure}+{refi_proceeds}"),
    ("DSRA closing balance", "dsra_close", "v"),
    ("EQUITY", None, "sec"),
    ("Equity contributions", "equity_contribution", "v"),
    ("Equity cash flow", "equity_cf", "f:=-{equity_contribution}+{distribution}-{sponsor_cure}"),
    ("Cumulative equity cash flow", None, "f:cum_equity"),
]


def _annual_sheet(wb, f, r):
    ws = wb.add_worksheet("Annual_CF")
    A = r.annual
    years = list(A.index)
    ws.write(0, 0, f"{r.a.project_name} - annual cash flow (USD m)", f["title"])
    ws.write(1, 0, "Blue = engine value; black = live Excel formula", f["sub"])
    ws.write(3, 0, "Line item", f["hdr"])
    for j, y in enumerate(years):
        ws.write(3, 1 + j, int(y), f["hdr"])
    rowmap, row = {}, 4
    for label, key, kind in ANNUAL_LINES:
        if kind == "sec":
            ws.write(row, 0, label, f["sec"]); row += 1; continue
        rowmap[key or label] = row
        row += 1
    for label, key, kind in ANNUAL_LINES:
        if kind == "sec":
            continue
        rr = rowmap[key or label]
        ws.write(rr, 0, label, f["bold"] if kind.startswith("f") else None)
        fmt = f["x"] if key == "dscr" else f["tot"] if kind.startswith("f") else f["inp"]
        for j, y in enumerate(years):
            col = 1 + j
            val = A.loc[y, key] if key in A.columns else None
            if kind == "v":
                ws.write_number(rr, col, float(val), fmt)
            elif kind == "f:prev_closing":
                if j == 0:
                    ws.write_number(rr, col, 0.0, f["num"])
                else:
                    ws.write_formula(rr, col, "=" + xl_rowcol_to_cell(rowmap["debt_closing"], col - 1), fmt, float(val))
            elif kind == "f:cum_equity":
                cur = xl_rowcol_to_cell(rowmap["equity_cf"], col)
                prev = xl_rowcol_to_cell(rr, col - 1) if j else "0"
                ws.write_formula(rr, col, f"={prev}+{cur}", fmt, float(A["equity_cf"].iloc[:j + 1].sum()))
            else:
                tmpl = kind[2:]
                formula = tmpl.format(**{k: xl_rowcol_to_cell(v, col) for k, v in rowmap.items() if isinstance(k, str)})
                cached = "" if (key == "dscr" and not np.isfinite(val)) else float(val)
                ws.write_formula(rr, col, formula, fmt, cached)
    ws.set_column(0, 0, 38); ws.set_column(1, len(years), 9)
    ws.freeze_panes(4, 1)
    return ws, rowmap, years


def _debt_sheet(wb, f, r):
    ws = wb.add_worksheet("Debt_Quarterly")
    q = r.q
    cols = ["date", "phase", "rate_all_in_annual", "debt_opening", "debt_drawdown", "refi_draw", "interest",
            "principal", "debt_closing", "debt_service", "cfads", "dscr", "llcr", "plcr", "dsra_target", "dsra_close"]
    ws.write(0, 0, "Senior debt corkscrew and coverage - quarterly (USD m)", f["title"])
    hdr = cols + ["Closing (formula)", "Corkscrew check", "DSCR (formula)"]
    for j, c in enumerate(hdr):
        ws.write(2, j, c, f["hdr"])
    for i, (_, row) in enumerate(q[cols].iterrows()):
        rr = 3 + i
        for j, c in enumerate(cols):
            v = row[c]
            if c == "date":
                ws.write_datetime(rr, j, v.to_pydatetime(), f["date"])
            elif c == "phase":
                ws.write(rr, j, v)
            elif isinstance(v, float) and not np.isfinite(v):
                ws.write_blank(rr, j, None)
            else:
                ws.write_number(rr, j, float(v), f["pct2"] if c == "rate_all_in_annual" else
                                f["x"] if c in ("dscr", "llcr", "plcr") else f["inp"])
        c_ = {c: xl_col_to_name(j) for j, c in enumerate(cols)}
        n = rr + 1
        ws.write_formula(rr, len(cols), f"={c_['debt_opening']}{n}+{c_['debt_drawdown']}{n}-{c_['principal']}{n}",
                         f["num"], float(row["debt_closing"]))
        ws.write_formula(rr, len(cols) + 1, f"=ROUND({xl_col_to_name(len(cols))}{n}-{c_['debt_closing']}{n},6)", f["num"], 0)
        ws.write_formula(rr, len(cols) + 2, f"=IF({c_['debt_service']}{n}>0.000001,{c_['cfads']}{n}/{c_['debt_service']}{n},\"\")",
                         f["x"], float(row["dscr"]) if np.isfinite(row["dscr"]) else "")
    ws.set_column(0, 0, 11); ws.set_column(1, 1, 12); ws.set_column(2, len(hdr), 12)
    ws.freeze_panes(3, 2)


def _returns_sheet(wb, f, r):
    ws = wb.add_worksheet("Returns")
    m, q = r.metrics, r.q
    ws.write(0, 0, "Sponsor returns - unlevered project vs levered equity", f["title"])
    ws.write(2, 0, "Quarter end", f["hdr"]); ws.write(2, 1, "Project CF post-tax (unlevered)", f["hdr"])
    ws.write(2, 2, "Equity CF (levered)", f["hdr"])
    for i, (_, row) in enumerate(q.iterrows()):
        ws.write_datetime(3 + i, 0, row["date"].to_pydatetime(), f["date"])
        ws.write_number(3 + i, 1, float(row["project_cf_post_tax"]), f["inp"])
        ws.write_number(3 + i, 2, float(row["equity_cf"]), f["inp"])
    last = 3 + len(q)
    items = [
        ("Project IRR post-tax (Excel IRR on quarterly CF, annualised)", f"=(1+IRR(B4:B{last}))^4-1", m["project_irr_post_tax"], f["pct2"]),
        ("Equity IRR (Excel IRR on quarterly CF, annualised)", f"=(1+IRR(C4:C{last}))^4-1", m["equity_irr"], f["pct2"]),
        ("Equity NPV @ cost of equity", f"=NPV((1+{r.a.cost_of_equity})^0.25-1,C5:C{last})+C4", m["equity_npv"], f["num"]),
        ("Equity multiple (distributions / contributions)", f"=SUMIF(C4:C{last},\">0\")/-SUMIF(C4:C{last},\"<0\")", m["equity_multiple"], f["x"]),
    ]
    ws.write(2, 4, "Metric", f["hdr"]); ws.write(2, 5, "Excel formula", f["hdr"]); ws.write(2, 6, "Python engine", f["hdr"])
    ws.write(2, 7, "Difference", f["hdr"])
    for i, (lab, form, val, fm) in enumerate(items):
        ws.write(3 + i, 4, lab)
        ws.write_formula(3 + i, 5, form, fm, float(val) if np.isfinite(val) else "")
        ws.write_number(3 + i, 6, float(val) if np.isfinite(val) else 0, fm)
        ws.write_formula(3 + i, 7, f"=F{4 + i}-G{4 + i}", f["num"], 0)
    other = [("Project IRR pre-tax", m["project_irr_pre_tax"], f["pct2"]),
             ("Equity payback (years from FC)", m["equity_payback_years_from_fc"], f["num"]),
             ("Average annual cash yield on equity", m["avg_cash_yield"], f["pct"]),
             ("Total distributions (USD m)", m["total_distributions"], f["num"])]
    for i, (lab, val, fm) in enumerate(other):
        ws.write(9 + i, 4, lab)
        ws.write_number(9 + i, 6, float(val) if np.isfinite(val) else 0, fm)
    ws.set_column(0, 2, 16); ws.set_column(4, 4, 58); ws.set_column(5, 7, 14)


def export_excel(r, path, scenario_df=None, sens_tables=None, sizing_df=None, structures_df=None, tornado_df=None):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    wb = xlsxwriter.Workbook(str(path), {"nan_inf_to_errors": True})
    f = _fmt(wb)
    m = r.metrics

    ws = wb.add_worksheet("Cover")
    ws.write(0, 0, r.a.project_name, f["title"])
    ws.write(1, 0, "GCC project finance model - integrated Python engine export", f["sub"])
    ws.write(2, 0, "HYPOTHETICAL PROJECT. Illustrative assumptions benchmarked to public data; not transaction terms.", f["bad"])
    kpis = [("Capacity (MWac / MWp)", f"{r.a.capacity_mwac:,.0f} / {r.a.capacity_mwp:,.0f}"),
            ("Financial close / COD", f"{r.a.financial_close} / {m['cod_date']}"),
            ("Total project cost (USD m)", f"{m['total_uses']:,.1f}"),
            ("Senior debt (USD m) / gearing", f"{m['debt']:,.1f} / {m['gearing']:.1%}"),
            ("Binding sizing constraint", m["binding_constraint"]),
            ("Min / avg DSCR", f"{m['min_dscr']:.2f}x / {m['avg_dscr']:.2f}x"),
            ("LLCR at COD / PLCR at COD", f"{m['llcr_at_cod']:.2f}x / {m['plcr_at_cod']:.2f}x"),
            ("Project IRR post-tax / Equity IRR", f"{m['project_irr_post_tax']:.2%} / {m['equity_irr']:.2%}"),
            ("Final maturity", str(m["final_maturity"]))]
    for i, (k, v) in enumerate(kpis):
        ws.write(4 + i, 0, k, f["bold"]); ws.write(4 + i, 1, v)
    ws.write(15, 0, "Sheets", f["bold"])
    for i, s in enumerate(["Inputs", "Source_Register", "Sources_Uses", "Annual_CF", "Debt_Quarterly", "Returns",
                           "Quarterly_Model", "Scenarios", "Tornado", "Sensitivities", "Debt_Sizing", "Financing", "Checks"]):
        ws.write_url(16 + i, 0, f"internal:'{s}'!A1", string=s)
    ws.set_column(0, 0, 38); ws.set_column(1, 1, 40)

    ws = wb.add_worksheet("Inputs")
    ws.write(0, 0, "Assumption register (PUBLIC = public fact, BENCH = market benchmark, ILLUS = illustrative)", f["title"])
    reg = pd.DataFrame(register_rows(r.a)).set_index("field")
    _df(ws, reg, 2, 0, f)
    ws.set_column(0, 0, 26); ws.set_column(1, 1, 34); ws.set_column(2, 3, 14); ws.set_column(4, 4, 10); ws.set_column(5, 5, 110)

    ws = wb.add_worksheet("Source_Register")
    ws.write(0, 0, "Data source register", f["title"])
    src = pd.DataFrame(SOURCES, columns=["id", "title", "publisher", "url", "supports", "verification"]).set_index("id")
    _df(ws, src, 2, 0, f)
    ws.set_column(0, 0, 6); ws.set_column(1, 1, 55); ws.set_column(2, 2, 24); ws.set_column(3, 3, 60); ws.set_column(4, 5, 60)

    ws = wb.add_worksheet("Sources_Uses")
    ws.write(0, 0, "Sources and uses of funds (USD m)", f["title"])
    ws.write(2, 0, "Uses", f["hdr"]); ws.write(2, 1, "USD m", f["hdr"]); ws.write(2, 2, "% total", f["hdr"])
    for i, (k, v) in enumerate(r.uses.items()):
        ws.write(3 + i, 0, k); ws.write_number(3 + i, 1, float(v), f["inp"])
        ws.write_formula(3 + i, 2, f"=B{4 + i}/B{4 + len(r.uses)}", f["pct"], v / m["total_uses"])
    tu = 3 + len(r.uses)
    ws.write(tu, 0, "Total uses", f["bold"]); ws.write_formula(tu, 1, f"=SUM(B4:B{tu})", f["tot"], m["total_uses"])
    s0 = tu + 2
    ws.write(s0, 0, "Sources", f["hdr"]); ws.write(s0, 1, "USD m", f["hdr"]); ws.write(s0, 2, "% total", f["hdr"])
    for i, (k, v) in enumerate(r.sources.items()):
        ws.write(s0 + 1 + i, 0, k); ws.write_number(s0 + 1 + i, 1, float(v), f["inp"])
        ws.write_formula(s0 + 1 + i, 2, f"=B{s0 + 2 + i}/B{s0 + 2 + len(r.sources)}", f["pct"], v / m["total_uses"])
    ts = s0 + 1 + len(r.sources)
    ws.write(ts, 0, "Total sources", f["bold"]); ws.write_formula(ts, 1, f"=SUM(B{s0 + 2}:B{ts})", f["tot"], m["total_uses"])
    ws.write(ts + 2, 0, "Check: sources - uses", f["bold"])
    ws.write_formula(ts + 2, 1, f"=ROUND(B{ts + 1}-B{tu + 1},6)", f["num"], 0)
    ws.write(ts + 3, 0, "Debt : equity"); ws.write_formula(ts + 3, 1, f"=B{s0 + 2}/B{s0 + 3}", f["x"], m["debt_to_equity"])
    ws.write(ts + 4, 0, "Cost per kWac (USD)"); ws.write_formula(ts + 4, 1, f"=B{tu + 1}/{r.a.capacity_mwac}*1000", f["num"], m["cost_per_kwac"])
    ws.set_column(0, 0, 34); ws.set_column(1, 2, 12)

    _annual_sheet(wb, f, r)
    _debt_sheet(wb, f, r)
    _returns_sheet(wb, f, r)

    ws = wb.add_worksheet("Quarterly_Model")
    ws.write(0, 0, "Full quarterly model output (USD m) - every schedule, one row per quarter", f["title"])
    qq = r.q.copy(); qq["date"] = qq["date"].dt.date.astype(str)
    _df(ws, qq.set_index("date"), 2, 0, f)
    ws.freeze_panes(3, 1); ws.set_column(0, 0, 11); ws.set_column(1, qq.shape[1], 11)

    if scenario_df is not None:
        ws = wb.add_worksheet("Scenarios")
        ws.write(0, 0, "Scenario analysis: re-sized debt (pre-close) and base debt held (post-close)", f["title"])
        _df(ws, scenario_df.drop(columns=["group"]), 2, 0, f)
        ws.set_column(0, 0, 34); ws.set_column(1, scenario_df.shape[1], 13)
    if tornado_df is not None:
        ws = wb.add_worksheet("Tornado")
        ws.write(0, 0, "Downside risk ranking (base debt held)", f["title"])
        _df(ws, tornado_df, 2, 0, f)
        ws.set_column(0, 0, 36); ws.set_column(1, 6, 16)
    if sens_tables:
        ws = wb.add_worksheet("Sensitivities")
        row = 0
        for title, t in sens_tables.items():
            ws.write(row, 0, title, f["title"])
            fm = f["pct"] if "IRR" in title else f["x"] if "DSCR" in title.split(":")[0] else f["num"]
            row = _df(ws, t, row + 1, 0, f, num_fmt=fm) + 1
        ws.set_column(0, 0, 16); ws.set_column(1, 10, 12)
    if sizing_df is not None:
        ws = wb.add_worksheet("Debt_Sizing")
        ws.write(0, 0, "Debt-sizing engine: target DSCR x tenor", f["title"])
        _df(ws, sizing_df, 2, 0, f, index=False)
        ws.set_column(0, 12, 13)
    if structures_df is not None:
        ws = wb.add_worksheet("Financing")
        ws.write(0, 0, "Financing structure comparison", f["title"])
        _df(ws, structures_df, 2, 0, f)
        ws.set_column(0, 0, 42); ws.set_column(1, 14, 13)

    ws = wb.add_worksheet("Checks")
    ws.write(0, 0, "Model integrity checks (Python engine)", f["title"])
    checks = run_checks(r)
    for j, h in enumerate(["Check", "Result", "Detail"]):
        ws.write(2, j, h, f["hdr"])
    for i, c in enumerate(checks):
        ws.write(3 + i, 0, c["check"]); ws.write(3 + i, 1, "PASS" if c["passed"] else "FAIL", f["ok"] if c["passed"] else f["bad"])
        ws.write(3 + i, 2, c["detail"])
    n = 3 + len(checks)
    ws.write(n + 1, 0, "Excel formula checks", f["bold"])
    ws.write(n + 2, 0, "Sources - uses (Sources_Uses sheet)"); ws.write_formula(n + 2, 1, f"=Sources_Uses!B{ts + 3}", f["num"], 0)
    ws.write(n + 3, 0, "Sum of quarterly corkscrew differences"); ws.write_formula(n + 3, 1, f"=SUM(Debt_Quarterly!R4:R{3 + len(r.q)})", f["num"], 0)
    ws.write(n + 4, 0, "Excel IRR - engine IRR (equity)"); ws.write_formula(n + 4, 1, "=Returns!H5", f["num"], 0)
    ws.set_column(0, 0, 60); ws.set_column(1, 1, 10); ws.set_column(2, 2, 40)
    wb.close()
    return path
