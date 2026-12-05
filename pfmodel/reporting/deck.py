"""Project finance presentation (PowerPoint) with native, editable charts."""
import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
from pptx.util import Inches, Pt

from ..syndication import lender_groups, syndicate
from .memos import pct, usd, x

# Corporate palette shared across the portfolio: navy, corporate blue, slate grey, muted red for breaches
NAVY, TEAL, GREY, RED = RGBColor(0x0A, 0x25, 0x40), RGBColor(0x1F, 0x5A, 0xA6), RGBColor(0x5E, 0x68, 0x78), RGBColor(0xB4, 0x23, 0x18)


def _slide(prs, title, subtitle=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.9))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    tf = bar.text_frame; tf.text = title
    p = tf.paragraphs[0]; p.font.size = Pt(24); p.font.bold = True; p.font.color.rgb = RGBColor(255, 255, 255)
    if subtitle:
        tb = s.shapes.add_textbox(Inches(0.4), Inches(0.95), Inches(12.5), Inches(0.4))
        tb.text_frame.text = subtitle
        tb.text_frame.paragraphs[0].font.size = Pt(13); tb.text_frame.paragraphs[0].font.color.rgb = GREY
    foot = s.shapes.add_textbox(Inches(0.4), Inches(7.05), Inches(12.5), Inches(0.3))
    foot.text_frame.text = "Hypothetical project - illustrative assumptions benchmarked to public data; not transaction terms."
    foot.text_frame.paragraphs[0].font.size = Pt(9); foot.text_frame.paragraphs[0].font.color.rgb = GREY
    return s


def _table(s, df, left, top, width, height, font=10, index=True):
    cols = ([df.index.name or ""] if index else []) + [str(c) for c in df.columns]
    t = s.shapes.add_table(len(df) + 1, len(cols), Inches(left), Inches(top), Inches(width), Inches(height)).table
    for j, c in enumerate(cols):
        cell = t.cell(0, j); cell.text = c
        cell.text_frame.paragraphs[0].font.size = Pt(font); cell.text_frame.paragraphs[0].font.bold = True
    for i, (idx, row) in enumerate(df.iterrows()):
        vals = ([str(idx)] if index else []) + [str(v) for v in row]
        for j, v in enumerate(vals):
            cell = t.cell(i + 1, j); cell.text = v
            cell.text_frame.paragraphs[0].font.size = Pt(font)
    return t


def _chart(s, kind, cats, series, left, top, width, height, title=None, number_format="#,##0", legend=True):
    cd = CategoryChartData(); cd.categories = cats
    for name, vals in series.items():
        cd.add_series(name, [float(v) if np.isfinite(v) else 0.0 for v in vals])
    ch = s.shapes.add_chart(kind, Inches(left), Inches(top), Inches(width), Inches(height), cd).chart
    ch.has_legend = legend and len(series) > 1
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(10)
    if title:
        ch.has_title = True; ch.chart_title.text_frame.text = title
        ch.chart_title.text_frame.paragraphs[0].font.size = Pt(12)
    try:
        ch.value_axis.tick_labels.number_format = number_format
        ch.value_axis.tick_labels.number_format_is_linked = False
        ch.value_axis.tick_labels.font.size = Pt(9); ch.category_axis.tick_labels.font.size = Pt(9)
        ch.value_axis.has_major_gridlines = False
    except (AttributeError, ValueError):
        pass
    palette = [NAVY, TEAL, RGBColor(0xA9, 0xC1, 0xE0), RED]
    if kind == XL_CHART_TYPE.PIE:
        for i, pt in enumerate(ch.series[0].points):
            pt.format.fill.solid(); pt.format.fill.fore_color.rgb = palette[i % 4]
        return ch
    if kind in (XL_CHART_TYPE.BAR_CLUSTERED, XL_CHART_TYPE.COLUMN_CLUSTERED, XL_CHART_TYPE.COLUMN_STACKED):
        ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    for i, ser in enumerate(ch.series):
        fmt = ser.format
        if kind in (XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS):
            fmt.line.color.rgb = palette[i % 4]; fmt.line.width = Pt(2.25)
        else:
            ser.invert_if_negative = False
            fmt.fill.solid(); fmt.fill.fore_color.rgb = palette[i % 4]
    return ch


def _bullets(s, lines, left, top, width, height, size=14):
    tb = s.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame; tf.word_wrap = True
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = "- " + line; p.font.size = Pt(size); p.space_after = Pt(6)
    return tb


def build_deck(an, path):
    r = an["result"]; m = r.metrics; a = r.a; A = r.annual; ops = A[A["revenue"] > 0]
    sc, tor, st, be = an["scenarios"], an["tornado"], an["structures"], an["breakevens"]
    prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    cp = prs.core_properties   # replace the python-pptx template defaults (description, last-modified-by, 2013 dates)
    cp.title, cp.last_modified_by = "Project Rimal Solar PV IPP - Project Finance Analysis", ""
    cp.comments = "Hypothetical project; illustrative assumptions benchmarked to public data"
    cp.created = cp.modified = datetime.datetime.now(); cp.revision = 1
    yrs = [str(y) for y in ops.index]

    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY
    tb = s.shapes.add_textbox(Inches(0.8), Inches(2.3), Inches(11.5), Inches(3)); tf = tb.text_frame
    tf.text = a.project_name
    tf.paragraphs[0].font.size = Pt(38); tf.paragraphs[0].font.bold = True; tf.paragraphs[0].font.color.rgb = RGBColor(255, 255, 255)
    for line in [f"{a.capacity_mwac:,.0f} MWac utility-scale solar PV | {a.country} | {a.ppa_term_years}-year PPA",
                 "Project finance model, debt sizing and credit analysis",
                 "Hypothetical case for training and demonstration - not an actual transaction"]:
        p = tf.add_paragraph(); p.text = line; p.font.size = Pt(18); p.font.color.rgb = RGBColor(0xC9, 0xD7, 0xEA)

    s = _slide(prs, "Executive summary")
    _bullets(s, [
        f"{a.capacity_mwac:,.0f} MWac / {a.capacity_mwp:,.0f} MWp single-axis tracker PV; flat USD {a.tariff_usd_mwh:.2f}/MWh, {a.ppa_term_years}-year BOO PPA with a state single buyer",
        f"Total cost {usd(m['total_uses'])} (USD {m['cost_per_kwac']:,.0f}/kWac), funded {pct(m['gearing'])} senior debt / {pct(1 - m['gearing'])} equity",
        f"Debt sculpted at {x(a.target_dscr)} P50 but capped at {pct(a.max_gearing, 0)} gearing (binding); DSCR flat at {x(m['min_dscr'])}, LLCR {x(m['llcr_at_cod'])}",
        f"Project IRR {pct(m['project_irr_post_tax'], 2)} post-tax; equity IRR {pct(m['equity_irr'], 2)} vs {pct(a.cost_of_equity, 0)} cost of equity; multiple {x(m['equity_multiple'])}",
        f"Debt survives a {pct(1 - be['Generation factor for min DSCR = 1.00x (base debt)'])} generation shortfall or {pct(be['Opex factor for min DSCR = 1.00x (base debt)'] - 1)} opex increase before DSCR < 1.00x",
        f"Biggest risks: tariff/yield (revenue) and capex; equity needs tariff >= USD {be['Tariff for equity IRR = cost of equity (USD/MWh)']:.2f}/MWh to clear its hurdle",
        "Recommendation: lenders - support with covenant package; sponsor - approve with tariff floor, locked EPC and refinancing plan",
    ], 0.5, 1.3, 12.3, 5.5, 16)

    s = _slide(prs, "Market context: public GCC solar PPA benchmarks", "Publicly reported tariffs (see source register)")
    bench = pd.DataFrame([
        ("Sudair (KSA)", "1,500", "12.39", "25", "PIF press release [S2]"),
        ("Najran (KSA, NREP R6)", "1,400", "~11.0", "25", "SPPC award, Oct-2025 [S5][S24]"),
        ("Ad Darb (KSA, NREP R6)", "600", "13.60", "25", "SPPC award [S5][S23]"),
        ("Samtah (KSA, NREP R6)", "600", "14.90", "25", "SPPC award [S23]"),
        ("Sufun (KSA, NREP R6)", "400", "15.10", "n/a", "SPPC award [S23]"),
        ("Al Dhafra (UAE, EWEC)", "2,000", "13.50", "n/a", "EWEC award [S25]"),
        ("Project Rimal (this model)", f"{a.capacity_mwac:,.0f}", f"{a.tariff_usd_mwh:.2f}", f"{a.ppa_term_years}", "ILLUSTRATIVE"),
    ], columns=["Project", "MWac", "Tariff USD/MWh", "PPA yrs", "Source"]).set_index("Project")
    _table(s, bench, 0.5, 1.5, 12.3, 3.2, 12)
    _bullets(s, ["Tariffs are levelised awards quoted in USc/kWh; Project Rimal's tariff is set inside the Round 6 range",
                 f"Cost benchmarks: Sudair ~USD 605/kWac (2021); Haden/Muwayh/Al Khushaybi ~USD 582/kW (2024); IRENA 2024 global USD 691/kW; model USD {m['cost_per_kwac']:,.0f}/kWac - below benchmarks, must be validated by EPC bids",
                 "Financing benchmarks: debt ~72% (15 GW portfolio) to ~78% (Haden et al.); tenors 27.3-28 years incl. construction"],
             0.5, 5.0, 12.3, 1.9, 13)

    s = _slide(prs, "Sources and uses of funds", "USD millions, at financial close through COD")
    su = pd.DataFrame({"USD m": {k: f"{v:,.1f}" for k, v in {**r.uses, "Total uses": m["total_uses"]}.items()}})
    _table(s, su, 0.5, 1.5, 5.8, 4.8, 11)
    _chart(s, XL_CHART_TYPE.PIE, list(r.sources.keys()), {"Sources": list(r.sources.values())}, 6.8, 1.4, 6.0, 5.2,
           title=f"Sources: {pct(m['gearing'])} debt / {pct(1 - m['gearing'])} equity", legend=False)
    s.shapes[-1].chart.has_legend = True; s.shapes[-1].chart.legend.position = XL_LEGEND_POSITION.BOTTOM

    s = _slide(prs, "Operations: revenue, EBITDA and CFADS", "USD millions per year; P50 generation, 0.4%/yr degradation, opex +2%/yr")
    _chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, yrs, {"Revenue": ops["revenue"], "EBITDA": ops["ebitda"], "CFADS": ops["cfads"]},
           0.4, 1.4, 12.5, 5.5)

    s = _slide(prs, "Debt sculpting: CFADS vs debt service", f"Debt service = CFADS / DSCR each quarter; gearing cap binds so DSCR = {x(m['min_dscr'])}")
    _chart(s, XL_CHART_TYPE.COLUMN_STACKED, yrs, {"Interest": ops["interest_ops"], "Principal": ops["principal"]},
           0.4, 1.4, 6.3, 5.5, title="Debt service (USD m)")
    _chart(s, XL_CHART_TYPE.LINE, yrs, {"CFADS": ops["cfads"], "Debt service": ops["debt_service"]}, 6.8, 1.4, 6.2, 5.5,
           title="CFADS vs debt service (USD m)")

    s = _slide(prs, "Coverage ratios: DSCR, LLCR, PLCR", "Annual DSCR; LLCR / PLCR at start of each year")
    cov = ops[ops["debt_service"] > 0]
    _chart(s, XL_CHART_TYPE.LINE, [str(y) for y in cov.index], {"DSCR": cov["dscr"], "LLCR": cov["llcr"], "PLCR": cov["plcr"]},
           0.4, 1.4, 8.2, 5.5, number_format="0.00x")
    kt = pd.DataFrame({"Value": {"Min DSCR": x(m["min_dscr"]), "Avg DSCR": x(m["avg_dscr"]), "LLCR at COD": x(m["llcr_at_cod"]),
                                 "PLCR at COD": x(m["plcr_at_cod"]), "Lock-up / EoD": f"{x(a.lockup_dscr)} / {x(a.default_dscr)}",
                                 "DSRA at COD": usd(m["dsra_initial"]), "Final maturity": str(m["final_maturity"])}})
    _table(s, kt, 8.9, 1.6, 4.0, 3.6, 12)

    s = _slide(prs, "Debt-sizing engine: target DSCR x tenor", "Debt raised (USD m) with 80% gearing cap | DSCR-only capacity in brackets")
    sz, un = an["sizing"], an["sizing_uncapped"]
    piv = sz.pivot(index="target_dscr", columns="tenor_years", values="debt")
    piv_u = un.pivot(index="target_dscr", columns="tenor_years", values="dscr_capacity")
    tbl = pd.DataFrame({f"{t}y": [f"{piv.loc[d, t]:,.0f} ({piv_u.loc[d, t]:,.0f})" for d in piv.index] for t in piv.columns},
                       index=[f"{d:.2f}x" for d in piv.index]); tbl.index.name = "DSCR"
    _table(s, tbl, 0.5, 1.5, 12.3, 3.6, 12)
    _bullets(s, ["Gearing cap binds at targets below ~1.30x for the 23-year tenor: lower DSCR targets add no debt",
                 "Longer tenor adds capacity at a falling rate; the 23-year base keeps a 2-year PPA tail"], 0.5, 5.4, 12.3, 1.4, 13)

    s = _slide(prs, "Sponsor returns: unlevered vs levered", "Equity cash flows (USD m per year)")
    _chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [str(y) for y in A.index], {"Equity cash flow": A["equity_cf"]}, 0.4, 1.4, 8.2, 5.5)
    rt = pd.DataFrame({"Value": {"Project IRR pre-tax": pct(m["project_irr_pre_tax"], 2), "Project IRR post-tax": pct(m["project_irr_post_tax"], 2),
                                 "Equity IRR": pct(m["equity_irr"], 2), f"Equity NPV @ {pct(a.cost_of_equity, 0)}": usd(m["equity_npv"]),
                                 "Equity multiple": x(m["equity_multiple"]), "Payback (yrs from FC)": f"{m['equity_payback_years_from_fc']:.2f}",
                                 "Avg cash yield": pct(m["avg_cash_yield"])}})
    _table(s, rt, 8.9, 1.6, 4.0, 3.6, 12)

    s = _slide(prs, "Scenario analysis", "Re-sized = debt re-sculpted (pre-close) | Held = base debt held (post-close lender view)")
    cases = sc.loc[["Base", "Upside", "Downside", "Severe downside"]]
    ct = pd.DataFrame({"Re-sized debt": cases["resized_debt"].map(lambda v: f"{v:,.0f}"),
                       "Re-sized eq. IRR": cases["resized_equity_irr"].map(pct),
                       "Held: min DSCR": cases["fixed_min_dscr"].map(x), "Held: LLCR": cases["fixed_llcr_at_cod"].map(x),
                       "Held: eq. IRR": cases["fixed_equity_irr"].map(pct),
                       "Sponsor cure": cases["fixed_sponsor_cure_total"].map(lambda v: f"{v:,.1f}"),
                       "Lock-up qtrs": cases["fixed_lockup_quarters"].map(lambda v: f"{v:.0f}")})
    ct.index.name = "Case"
    _table(s, ct, 0.4, 1.5, 12.5, 2.2, 12)
    _bullets(s, ["Upside: +3% generation, -5% opex, -3% capex, -50bp rates",
                 "Downside: +10% capex, 2Q delay, -5% generation, +10% opex, +100bp, 0.6%/yr degradation",
                 "Severe: +20% capex, 4Q construction + 2Q grid delay, -10% generation, +20% opex, +200bp, 0.8%/yr degradation, 97% availability"],
             0.4, 4.0, 12.5, 2.6, 13)

    s = _slide(prs, "Downside risk ranking (tornado)", "Change in equity IRR, base debt held (percentage points)")
    tt = tor.sort_values("delta_equity_irr", ascending=False)
    _chart(s, XL_CHART_TYPE.BAR_CLUSTERED, list(tt.index), {"Change in equity IRR (pp)": tt["delta_equity_irr"] * 100},
           0.4, 1.4, 8.2, 5.5, number_format="0.0")
    dt = pd.DataFrame({"Min DSCR": tor["min_dscr"].map(x)}); dt.index.name = "Stress"
    _table(s, dt, 8.8, 1.5, 4.2, 4.6, 10)

    s = _slide(prs, "Sensitivity: equity IRR by tariff and capex", "Debt re-sized in each cell")
    t1 = an["sens"]["Equity IRR: tariff (USD/MWh) vs capex overrun"].map(pct); t1.index.name = "Capex"
    _table(s, t1, 0.5, 1.5, 12.3, 3.2, 12)
    t2 = an["sens"]["Min DSCR (base debt held): generation vs opex"].map(x); t2.index.name = "Min DSCR"
    _table(s, t2, 0.5, 4.9, 12.3, 1.9, 11)

    s = _slide(prs, "Financing structure comparison")
    ft = pd.DataFrame({"Debt": st["debt"].map(lambda v: f"{v:,.0f}"), "Gearing": st["gearing"].map(pct),
                       "Min DSCR": st["min_dscr"].map(x), "Equity IRR": st["equity_irr"].map(pct),
                       "Multiple": st["equity_multiple"].map(x), "Payback": st["payback"].map(lambda v: f"{v:.1f}"),
                       "Refi proceeds": st["refi_proceeds"].map(lambda v: f"{v:,.0f}")}); ft.index.name = "Structure"
    _table(s, ft, 0.4, 1.3, 12.5, 3.6, 10)
    _bullets(s, ["Recommend Option A at close, with refinancing (D) as upside once operating history exists",
                 "Option C needs 85% gearing - above the ~72% public KSA portfolio benchmark; only with committed terms",
                 "All-equity returns only the unlevered IRR: leverage is what makes this tariff investable"], 0.4, 5.3, 12.5, 1.6, 13)

    syn = syndicate(a, m["debt"]); g = lender_groups(syn).reset_index()
    grp = syn.groupby("group")["share_of_debt"].sum()
    s = _slide(prs, "Senior debt syndication (illustrative)",
               f"USD {m['debt']:,.0f}m underwritten by {(syn['role'] == 'MLA').sum()} MLAs; {len(syn)} lenders after sell-down | generic lender labels")
    gt = pd.DataFrame({"Role": g["role"], "Lenders": g["lenders"].map(lambda v: f"{v:.0f}"),
                       "Final hold (USD m)": g["final_hold"].map(lambda v: f"{v:,.1f}"), "Share of debt": g["share_of_debt"].map(pct),
                       "Fees (USD m)": g["total_fee"].map(lambda v: f"{v:,.2f}"), "Fee % of hold": g["fee_pct_of_hold"].map(lambda v: pct(v, 2))}).set_index(g["group"].rename("Lender group"))
    _table(s, gt, 0.4, 1.4, 12.5, 2.6, 11)
    _bullets(s, [f"Upfront fee {pct(a.upfront_fee, 2)} (USD {syn['total_fee'].sum():,.2f}m): {pct(a.mla_participation_fee, 2)} on MLA holds, "
                 f"{pct(a.participant_fee, 2)} on participant tickets, remainder is the MLA underwriting fee",
                 f"ECA premium {pct(a.eca_premium, 1)} of the covered tranche (USD {r.uses['ECA premium']:,.2f}m), paid to the ECA and financed",
                 f"Largest single lender {pct(syn['share_of_debt'].max())}; the {grp.idxmax()} group holds {pct(grp.max())} "
                 f"and {'can' if grp.max() > 1 / 3 else 'cannot'} block a two-thirds vote alone",
                 "All tranches pari passu under one common terms agreement and security package"], 0.4, 4.3, 12.5, 2.5, 13)

    s = _slide(prs, "Recommendations")
    _bullets(s, [
        f"LENDERS: support {usd(m['debt'])} senior facility; covenants: lock-up {x(a.lockup_dscr)}, EoD {x(a.default_dscr)}, 6m DSRA, MRA, >= {pct(a.hedge_ratio, 0)} hedged, sponsor overrun commitment",
        "LENDERS: CPs - independent P50/P90 yield report, EPC delay LDs covering debt service, PPA termination and curtailment review",
        f"SPONSOR: approve subject to tariff >= USD {be['Tariff for equity IRR = cost of equity (USD/MWh)']:.2f}/MWh, locked EPC price and a post-COD refinancing plan",
        f"SPONSOR: value levers - refinancing (+{pct(st.loc['D. Base + refinancing in op-year 5', 'equity_irr'] - m['equity_irr'], 2)} IRR), EPC savings, yield optimisation",
    ], 0.5, 1.3, 12.3, 5.5, 16)

    s = _slide(prs, "Methodology and model integrity")
    passed = sum(c["passed"] for c in an["checks"])
    _bullets(s, [
        "Quarterly model from financial close to PPA expiry; annual reporting view; USD millions",
        "Python engine (pandas/NumPy), modular: assumptions, revenue, opex, tax, CFADS, debt, DSRA, waterfall, returns",
        "Debt sized by sculpting to target DSCR, capped by gearing; IDC/fees/DSRA and interest tax-shield circularities solved by iteration",
        "Each stress run two ways: debt re-sized (capacity) and base debt held (lender downside)",
        f"Integrity checks: {passed}/{len(an['checks'])} pass (sources = uses, debt and reserve corkscrews, waterfall reconciliation, repayment by maturity, IRR, DSCR)",
        "Excel export with live formulas on derived lines and Excel-native IRR cross-check",
    ], 0.5, 1.3, 12.3, 5.5, 16)

    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(path))
    return path
