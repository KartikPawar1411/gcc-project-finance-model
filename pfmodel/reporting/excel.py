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
from ..syndication import lender_groups, syndicate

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
    f["inp4"] = wb.add_format({"num_format": "#,##0.0000", "font_color": "#0000FF"})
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


# (label, key in annual df or None, kind) - kinds:
#   'v'   engine value (blue)          'f:'  live formula on other lines
#   'd:'  live formula on the named Drivers inputs (falls back to the engine value if COD is not on 1 January)
#   'r:'  roll-forward: previous year's closing + formula      'sec' section header
OP = "IF({op_year}>0,"
GEN = "Cap_MWac*DC_AC*Yield_P50*Availability*Gen_Factor*(1-Degradation)^({op_year}-1)/1000"
INFL = "*(1+Opex_Infl)^({year}-FC_Year)*Opex_Factor,0)"
ANNUAL_LINES = [
    ("OPERATIONS", None, "sec"),
    ("Operating year", "op_year", "v"),
    ("Generation delivered (GWh)", "generation_gwh", f"d:={OP}{GEN}*(1-Curtailment),0)"),
    ("Deemed energy paid (curtailed, GWh)", "deemed_gwh", f"d:={OP}{GEN}*Curtailment*Deemed_Share,0)"),
    ("Tariff (USD/MWh)", "tariff_usd_mwh",
     "d:=IF({op_year}=0,0,IF({year}<PPA_End_Year,Tariff*Tariff_Factor*(1+Tariff_Esc)^({op_year}-1),Merchant_Price*Tariff_Factor))"),
    ("Revenue", "revenue", "f:=({generation_gwh}+{deemed_gwh})*{tariff_usd_mwh}/1000"),
    ("O&M", "opex_oandm", f"d:={OP}OM_per_kWac*Cap_MWac/1000{INFL}"),
    ("Insurance", "opex_insurance", f"d:={OP}Ins_Pct*EPC_Price{INFL}"),
    ("Land lease", "opex_land_lease", f"d:={OP}Land_Lease{INFL}"),
    ("SPV admin", "opex_spv_admin", f"d:={OP}SPV_Admin{INFL}"),
    ("Total opex", "total_opex", "f:={opex_oandm}+{opex_insurance}+{opex_land_lease}+{opex_spv_admin}"),
    ("EBITDA", "ebitda", "f:={revenue}-{total_opex}"),
    ("TAX", None, "sec"),
    ("Maintenance expense (sustaining + inverter)", "maintenance_expense", "f:={sustaining_capex}+{inverter_replacement}"),
    ("Tax depreciation (declining balance)", "tax_depreciation", "v"),
    ("Senior interest (operations)", "interest_ops", "v"),
    ("Taxable income (pre loss relief)", "taxable_income",
     "f:={ebitda}-{maintenance_expense}-{tax_depreciation}-{interest_ops}"),
    ("CIT on foreign share (after loss relief)", "cit", "v"),
    ("Zakat on Saudi share", "zakat", "v"),
    ("Tax accrued", "tax_accrued", "f:={cit}+{zakat}"),
    ("Tax paid (Q2 of following year)", "tax_paid", "v"),
    ("Tax payable (closing)", "tax_payable", "r:+{tax_accrued}-{tax_paid}"),
    ("CFADS", None, "sec"),
    ("Change in working capital", "change_in_wc", "v"),
    ("Sustaining capex", "sustaining_capex", "v"),
    ("Inverter replacement (paid from MRA)", "inverter_replacement", "v"),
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
    ("INCOME STATEMENT", None, "sec"),
    ("Book depreciation", "book_depreciation", "v"),
    ("Refinancing fee", "refi_fee", "v"),
    ("Net income", "net_income",
     "f:={ebitda}-{maintenance_expense}-{book_depreciation}-{interest_ops}-{refi_fee}-{tax_accrued}"),
    ("Dividends (out of retained earnings)", "dividends", "v"),
    ("Return of capital", "capital_return", "f:={distribution}-{dividends}"),
    ("BALANCE SHEET (closing)", None, "sec"),
    ("PP&E, net", "ppe_net", "v"),
    ("Net working capital", "working_capital", "v"),
    ("Cash and reserve accounts", "cash_and_reserves", "v"),
    ("Total assets", "total_assets", "f:={ppe_net}+{working_capital}+{cash_and_reserves}"),
    ("Share capital", "share_capital", "r:+{equity_contribution}+{sponsor_cure}-{capital_return}"),
    ("Retained earnings", "retained_earnings", "r:+{net_income}-{dividends}"),
    ("Total liabilities and equity", "total_liabilities_and_equity",
     "f:={debt_closing}+{tax_payable}+{share_capital}+{retained_earnings}"),
    ("Balance check (assets - liabilities - equity)", "bs_check", "f:=ROUND({total_assets}-{total_liabilities_and_equity},6)"),
    ("EQUITY", None, "sec"),
    ("Equity contributions", "equity_contribution", "v"),
    ("Equity cash flow", "equity_cf", "f:=-{equity_contribution}+{distribution}-{sponsor_cure}"),
    ("Cumulative equity cash flow", "cum_equity_cf", "r:+{equity_cf}"),
]


def drivers_aligned(r):
    """Annual driver formulas reproduce the engine only when financial close and COD fall on 1 January."""
    tl = r.extra["timeline"]
    return tl.cal_q[0] == 1 and tl.cod_idx < tl.n and tl.cal_q[tl.cod_idx] == 1 and tl.cal_q[tl.ppa_end % tl.n] == 1


def _drivers_sheet(wb, f, r):
    a, tl = r.a, r.extra["timeline"]
    ppa_end_year = int(tl.year[tl.ppa_end]) if tl.ppa_end < tl.n else int(tl.year[-1]) + 1
    rows = [("Cap_MWac", "Capacity (MWac)", a.capacity_mwac), ("DC_AC", "DC/AC ratio", a.dc_ac_ratio),
            ("Yield_P50", "P50 specific yield (kWh/kWp)", a.specific_yield_kwh_kwp),
            ("Availability", "Availability", a.availability), ("Gen_Factor", "Generation factor (stress)", a.generation_factor),
            ("Degradation", "Degradation per year", a.degradation), ("Curtailment", "Grid curtailment", a.curtailment_pct),
            ("Deemed_Share", "Share of curtailed energy paid (deemed energy)", a.deemed_energy_share),
            ("Tariff", "PPA tariff (USD/MWh)", a.tariff_usd_mwh), ("Tariff_Factor", "Tariff factor (stress)", a.tariff_factor),
            ("Tariff_Esc", "Tariff escalation", a.tariff_escalation),
            ("Merchant_Price", "Post-PPA price (USD/MWh)", a.merchant_price_usd_mwh),
            ("PPA_End_Year", "First calendar year after PPA expiry", ppa_end_year),
            ("OM_per_kWac", "O&M (USD/kWac/yr, 2027 real)", a.om_usd_per_kwac),
            ("Ins_Pct", "Insurance (% of EPC)", a.insurance_pct_epc), ("EPC_Price", "EPC price (USD m)", a.epc_usd_m),
            ("Land_Lease", "Land lease (USD m/yr)", a.land_lease_usd_m), ("SPV_Admin", "SPV admin (USD m/yr)", a.spv_admin_usd_m),
            ("Opex_Infl", "Opex inflation", a.opex_inflation), ("Opex_Factor", "Opex factor (stress)", a.opex_factor),
            ("FC_Year", "Financial close year (inflation base)", a.financial_close.year)]
    ws = wb.add_worksheet("Drivers")
    ws.write(0, 0, "Operating drivers - named input cells used by the Annual_CF formulas", f["title"])
    ws.write(1, 0, "Change a blue cell and the Annual_CF operations lines recalculate. Financing lines remain engine values.",
             f["sub"])
    for j, h in enumerate(["Input", "Value", "Excel name"]):
        ws.write(3, j, h, f["hdr"])
    for i, (name, label, val) in enumerate(rows):
        ws.write(4 + i, 0, label)
        ws.write_number(4 + i, 1, float(val), f["inp4"])
        ws.write(4 + i, 2, name)
        wb.define_name(name, f"=Drivers!$B${5 + i}")
    if not drivers_aligned(r):
        ws.write(5 + len(rows), 0, "COD is not on 1 January in this run, so Annual_CF shows engine values instead of "
                                   "driver formulas.", f["bad"])
    ws.set_column(0, 0, 46); ws.set_column(1, 1, 12); ws.set_column(2, 2, 16)


def _annual_sheet(wb, f, r):
    ws = wb.add_worksheet("Annual_CF")
    A = r.annual.copy()
    A["op_year"] = r.q.groupby("year")["op_year"].max()
    A["deemed_gwh"] = A["curtailed_gwh"] * r.a.deemed_energy_share
    paid = A["generation_gwh"] + A["deemed_gwh"]
    A["tariff_usd_mwh"] = np.where(paid > 0, A["revenue"] / paid.where(paid > 0, 1.0) * 1000, 0.0)
    A["cum_equity_cf"] = A["equity_cf"].cumsum()
    aligned = drivers_aligned(r)
    years = list(A.index)
    ws.write(0, 0, f"{r.a.project_name} - annual model (USD m)", f["title"])
    ws.write(1, 0, "Blue = engine value; black = live Excel formula (operations lines driven by the Drivers sheet)", f["sub"])
    ws.write(3, 0, "Line item", f["hdr"])
    for j, y in enumerate(years):
        ws.write(3, 1 + j, int(y), f["hdr"])
    rowmap, row = {"year": 3}, 4
    for label, key, kind in ANNUAL_LINES:
        if kind == "sec":
            ws.write(row, 0, label, f["sec"]); row += 1; continue
        rowmap[key] = row
        row += 1
    for label, key, kind in ANNUAL_LINES:
        if kind == "sec":
            continue
        rr = rowmap[key]
        if kind.startswith("d:") and not aligned:
            kind = "v"
        ws.write(rr, 0, label, None if kind == "v" else f["bold"])
        fmt = (f["x"] if key == "dscr" else f["int"] if key == "op_year" else f["inp"] if kind == "v" else f["tot"])
        for j, y in enumerate(years):
            col = 1 + j
            val = A.loc[y, key]
            refs = {k: xl_rowcol_to_cell(v, col) for k, v in rowmap.items()}
            if kind == "v":
                ws.write_number(rr, col, float(val), fmt)
            elif kind == "f:prev_closing":
                if j == 0:
                    ws.write_number(rr, col, 0.0, f["num"])
                else:
                    ws.write_formula(rr, col, "=" + xl_rowcol_to_cell(rowmap["debt_closing"], col - 1), fmt, float(val))
            elif kind.startswith("r:"):
                prev = xl_rowcol_to_cell(rr, col - 1) if j else "0"
                ws.write_formula(rr, col, f"={prev}" + kind[2:].format(**refs), fmt, float(val))
            else:
                cached = "" if (key == "dscr" and not np.isfinite(val)) else float(val)
                ws.write_formula(rr, col, kind[2:].format(**refs), fmt, cached)
    ws.set_column(0, 0, 44); ws.set_column(1, len(years), 9)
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
    for i, s in enumerate(["Inputs", "Drivers", "Source_Register", "Sources_Uses", "Annual_CF", "Debt_Quarterly", "Returns",
                           "Quarterly_Model", "Scenarios", "Tornado", "Sensitivities", "Debt_Sizing", "Financing", "Syndication", "Checks"]):
        ws.write_url(16 + i, 0, f"internal:'{s}'!A1", string=s)
    ws.set_column(0, 0, 38); ws.set_column(1, 1, 40)

    ws = wb.add_worksheet("Inputs")
    ws.write(0, 0, "Assumption register (PUBLIC = public fact, BENCH = market benchmark, ILLUS = illustrative)", f["title"])
    reg = pd.DataFrame(register_rows(r.a)).set_index("field")
    _df(ws, reg, 2, 0, f)
    ws.set_column(0, 0, 26); ws.set_column(1, 1, 34); ws.set_column(2, 3, 14); ws.set_column(4, 4, 10); ws.set_column(5, 5, 110)

    _drivers_sheet(wb, f, r)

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

    _, rowmap, years = _annual_sheet(wb, f, r)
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

    ws = wb.add_worksheet("Syndication")
    ws.write(0, 0, "Senior debt syndication (USD m) - ILLUSTRATIVE: generic lender labels, not the terms of any transaction", f["title"])
    syn = syndicate(r.a, m["debt"])
    row = _df(ws, lender_groups(syn).reset_index(), 2, 0, f, index=False) + 2
    ws.write(row, 0, "By lender", f["bold"])
    _df(ws, syn, row + 1, 0, f)
    ws.set_column(0, 0, 42); ws.set_column(1, 3, 22); ws.set_column(4, 12, 13)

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
    bs = rowmap["bs_check"] + 1
    ws.write(n + 5, 0, "Sum of annual balance-sheet differences (Annual_CF)")
    ws.write_formula(n + 5, 1, f"=SUM(Annual_CF!B{bs}:{xl_col_to_name(len(years))}{bs})", f["num"], 0)
    ws.set_column(0, 0, 60); ws.set_column(1, 1, 10); ws.set_column(2, 2, 40)
    wb.close()
    return path
