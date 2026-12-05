"""Interactive project finance dashboard.   streamlit run app/dashboard.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pfmodel.assumptions import BASE, SOURCES, register_rows
from pfmodel.checks import run_checks
from pfmodel.financing import compare_structures
from pfmodel.model import run_model
from pfmodel.syndication import lender_groups, syndicate
from pfmodel.reporting.excel import export_excel
from pfmodel.scenarios import scenario_table, tornado
from pfmodel.sensitivity import debt_sizing_engine, standard_tables

st.set_page_config(page_title="GCC Solar PF Model", layout="wide")
NAVY, TEAL, LIGHT, RED = "#1F3864", "#2E75B6", "#A9C4E0", "#C0392B"

# ---------------- inputs ----------------
sb = st.sidebar
sb.title("Assumptions")
sb.caption("Hypothetical project. Defaults = base case; see Data tab for sources and classification.")
with sb.expander("Revenue & generation", True):
    tariff = st.number_input("PPA tariff (USD/MWh)", 8.0, 30.0, BASE.tariff_usd_mwh, 0.25)
    yld = st.number_input("P50 specific yield (kWh/kWp)", 1500.0, 3000.0, BASE.specific_yield_kwh_kwp, 25.0)
    avail = st.slider("Availability", 0.90, 1.00, BASE.availability, 0.005)
    degr = st.slider("Degradation (%/yr)", 0.0, 1.5, BASE.degradation * 100, 0.05) / 100
with sb.expander("Costs"):
    epc = st.number_input("EPC (USD m)", 300.0, 900.0, BASE.epc_usd_m, 10.0)
    om = st.number_input("O&M (USD/kWac/yr)", 1.0, 15.0, BASE.om_usd_per_kwac, 0.25)
    infl = st.slider("Opex inflation (%)", 0.0, 5.0, BASE.opex_inflation * 100, 0.25) / 100
with sb.expander("Financing", True):
    base_rate = st.slider("Swap rate (%)", 1.0, 7.0, BASE.base_rate * 100, 0.05) / 100
    m_shift = st.slider("Margin shift vs base (bp)", -75, 150, 0, 5) / 1e4
    dscr = st.slider("Target DSCR (x)", 1.05, 1.60, BASE.target_dscr, 0.01)
    tenor = st.slider("Tenor from COD (years)", 12.0, 25.0, BASE.debt_tenor_years, 0.5)
    gear = st.slider("Max gearing", 0.0, 0.90, BASE.max_gearing, 0.01)
    hedge = st.slider("Hedge ratio", 0.0, 1.0, BASE.hedge_ratio, 0.05)
    refi = st.checkbox("Refinance in operating year 5", BASE.refinance)
with sb.expander("Tax, funding and contract terms"):
    dep_m = st.selectbox("Tax depreciation", ["declining", "straight"], 0)
    lag = st.checkbox("Pay tax in Q2 of following year", BASE.tax_payment_lag)
    dc = st.selectbox("Day count", ["act/360", "30/360"], 0)
    eqf = st.selectbox("Equity funding", ["pro_rata", "upfront", "backended"], 0)
    tail = st.slider("Merchant tail after PPA (years)", 0, 10, BASE.merchant_tail_years)
    mprice = st.number_input("Post-PPA price (USD/MWh)", 0.0, 40.0, BASE.merchant_price_usd_mwh, 0.25)
    curt = st.slider("Grid curtailment (%)", 0.0, 15.0, BASE.curtailment_pct * 100, 0.5) / 100
    deemed = st.slider("Curtailment paid as deemed energy (%)", 0, 100, int(BASE.deemed_energy_share * 100), 5) / 100
    ld = st.number_input("EPC delay LDs (USD m per quarter)", 0.0, 30.0, BASE.delay_ld_usd_m_per_q, 0.5)
with sb.expander("Stress levers"):
    overrun = st.slider("Capex overrun (%)", -20, 40, 0, 1) / 100
    delay = st.slider("Construction delay (quarters)", 0, 6, 0)
    cod_delay = st.slider("Grid / COD delay (quarters)", 0, 6, 0)
    genf = st.slider("Generation factor", 0.80, 1.10, 1.0, 0.01)
    opf = st.slider("Opex factor", 0.80, 1.50, 1.0, 0.01)

a = BASE.with_(tariff_usd_mwh=tariff, specific_yield_kwh_kwp=yld, availability=avail, degradation=degr, epc_usd_m=epc,
               om_usd_per_kwac=om, opex_inflation=infl, base_rate=base_rate,
               margin_construction=BASE.margin_construction + m_shift,
               margin_steps=tuple((t, v + m_shift) for t, v in BASE.margin_steps), target_dscr=dscr,
               debt_tenor_years=tenor, max_gearing=gear, hedge_ratio=hedge, refinance=refi, capex_overrun=overrun,
               construction_delay_q=delay, cod_delay_q=cod_delay, generation_factor=genf, opex_factor=opf,
               tax_depreciation_method=dep_m, tax_payment_lag=lag, day_count=dc, equity_funding=eqf,
               merchant_tail_years=tail, merchant_price_usd_mwh=mprice, curtailment_pct=curt, deemed_energy_share=deemed,
               delay_ld_usd_m_per_q=ld)


@st.cache_data(show_spinner=False)
def model(a):
    return run_model(a)


@st.cache_data(show_spinner="Running scenarios...")
def heavy(a):
    return dict(scen=scenario_table(base=a), tor=tornado(a), sens=standard_tables(a),
                sizing=debt_sizing_engine(base=a), structures=compare_structures(a))


r = model(a)
m, q, A = r.metrics, r.q, r.annual
ops = A[A["revenue"] > 0]
cov = ops[ops["debt_service"] > 1e-9]
yrs = [str(y) for y in ops.index]


def fig_layout(fig, title, yfmt=None):
    fig.update_layout(title=title, height=420, margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.15),
                      plot_bgcolor="rgba(0,0,0,0)")
    if yfmt:
        fig.update_yaxes(tickformat=yfmt)
    return fig


st.title(a.project_name)
st.caption(f"{a.capacity_mwac:,.0f} MWac / {a.capacity_mwp:,.0f} MWp solar PV | {a.country} | {a.ppa_term_years}-year PPA | "
           "illustrative assumptions benchmarked to public data - not transaction terms")

checks = run_checks(r)
n_fail = sum(not c["passed"] for c in checks)
if n_fail:
    st.error(f"{n_fail} model integrity check(s) failing - see Checks tab")

k = st.columns(6)
k[0].metric("Total cost", f"USD {m['total_uses']:,.0f}m", f"{m['cost_per_kwac']:,.0f} USD/kWac", delta_color="off")
k[1].metric("Senior debt", f"USD {m['debt']:,.0f}m", f"{m['gearing']:.1%} gearing ({m['binding_constraint']})", delta_color="off")
k[2].metric("Min DSCR", f"{m['min_dscr']:.2f}x" if pd.notna(m["min_dscr"]) else "n/a", f"LLCR {m['llcr_at_cod']:.2f}x" if pd.notna(m["llcr_at_cod"]) else "", delta_color="off")
k[3].metric("Project IRR (post-tax)", f"{m['project_irr_post_tax']:.2%}")
k[4].metric("Equity IRR", f"{m['equity_irr']:.2%}" if pd.notna(m["equity_irr"]) else "n/a",
            f"{(m['equity_irr'] - a.cost_of_equity) * 100:+.2f}pp vs {a.cost_of_equity:.0%} hurdle" if pd.notna(m["equity_irr"]) else "")
k[5].metric("Equity multiple", f"{m['equity_multiple']:.2f}x", f"payback {m['equity_payback_years_from_fc']:.1f} yrs", delta_color="off")

tabs = st.tabs(["Sources & uses", "Operations", "Debt & coverage", "Returns", "Financial statements", "Scenarios",
                "Sensitivities", "Debt sizing", "Financing", "Checks", "Data & export"])

with tabs[0]:
    c1, c2 = st.columns(2)
    su = pd.DataFrame({"USD m": {**r.uses, "TOTAL USES": m["total_uses"]}})
    su["%"] = su["USD m"] / m["total_uses"]
    c1.dataframe(su.style.format({"USD m": "{:,.1f}", "%": "{:.1%}"}), width="stretch")
    so = pd.DataFrame({"USD m": {**r.sources, "TOTAL SOURCES": sum(r.sources.values())}})
    so["%"] = so["USD m"] / m["total_uses"]
    c2.dataframe(so.style.format({"USD m": "{:,.1f}", "%": "{:.1%}"}), width="stretch")
    c2.markdown(f"**Debt : equity** {m['debt_to_equity']:.2f}x &nbsp;|&nbsp; **DSCR-based capacity** USD {m['dscr_debt_capacity']:,.1f}m "
                f"&nbsp;|&nbsp; **Binding** {m['binding_constraint']}")
    con = q[q["phase"] == "Construction"]
    fig = go.Figure([go.Bar(x=con["date"], y=con["debt_draw"], name="Debt draw", marker_color=NAVY),
                     go.Bar(x=con["date"], y=con["equity_contribution"], name="Equity", marker_color=LIGHT)])
    fig.update_layout(barmode="stack")
    st.plotly_chart(fig_layout(fig, "Construction funding by quarter (USD m)"), width="stretch")

with tabs[1]:
    fig = go.Figure([go.Bar(x=yrs, y=ops["revenue"], name="Revenue", marker_color=LIGHT),
                     go.Bar(x=yrs, y=ops["ebitda"], name="EBITDA", marker_color=TEAL),
                     go.Bar(x=yrs, y=ops["cfads"], name="CFADS", marker_color=NAVY)])
    st.plotly_chart(fig_layout(fig, "Revenue, EBITDA and CFADS (USD m)"), width="stretch")
    c1, c2 = st.columns(2)
    c1.plotly_chart(fig_layout(go.Figure(go.Scatter(x=yrs, y=ops["generation_gwh"], line_color=NAVY)), "Generation (GWh)"), width="stretch")
    opex_cols = [c for c in ops.columns if c.startswith("opex_")]
    fig = go.Figure([go.Bar(x=yrs, y=ops[c], name=c.replace("opex_", "")) for c in opex_cols] +
                    [go.Bar(x=yrs, y=ops["tax_paid"], name="tax"), go.Bar(x=yrs, y=ops["maintenance_capex"], name="maint. capex + MRA")])
    fig.update_layout(barmode="stack")
    c2.plotly_chart(fig_layout(fig, "Cash costs (USD m)"), width="stretch")

with tabs[2]:
    c1, c2 = st.columns(2)
    fig = go.Figure([go.Bar(x=yrs, y=ops["interest_ops"], name="Interest", marker_color=TEAL),
                     go.Bar(x=yrs, y=ops["principal"], name="Principal", marker_color=NAVY),
                     go.Scatter(x=yrs, y=ops["cfads"], name="CFADS", line=dict(color=RED, width=3))])
    fig.update_layout(barmode="stack")
    c1.plotly_chart(fig_layout(fig, "Sculpted debt service vs CFADS (USD m)"), width="stretch")
    cy = [str(y) for y in cov.index]
    fig = go.Figure([go.Scatter(x=cy, y=cov["dscr"], name="DSCR", line=dict(color=NAVY, width=3)),
                     go.Scatter(x=cy, y=cov["llcr"], name="LLCR", line=dict(color=TEAL)),
                     go.Scatter(x=cy, y=cov["plcr"], name="PLCR", line=dict(color=LIGHT)),
                     go.Scatter(x=cy, y=[a.lockup_dscr] * len(cy), name="Lock-up", line=dict(color=RED, dash="dash"))])
    fig.update_yaxes(range=[0.8, max(2.0, float(cov["dscr"].max()) + 0.3) if len(cov) else 2.0])  # LLCR/PLCR -> inf as debt -> 0
    c2.plotly_chart(fig_layout(fig, "Coverage ratios (x)"), width="stretch")
    fig = go.Figure([go.Scatter(x=[str(y) for y in A.index], y=A["debt_closing"], name="Senior debt", fill="tozeroy", line_color=NAVY),
                     go.Scatter(x=[str(y) for y in A.index], y=A["dsra_close"], name="DSRA", line_color=RED)])
    st.plotly_chart(fig_layout(fig, "Debt and DSRA balances (USD m, year end)"), width="stretch")
    st.dataframe(cov[["cfads", "interest_ops", "principal", "debt_service", "dscr", "llcr", "plcr", "debt_closing", "dsra_close"]]
                 .style.format("{:,.2f}"), width="stretch")

with tabs[3]:
    c1, c2 = st.columns([2, 1])
    fig = go.Figure([go.Bar(x=[str(y) for y in A.index], y=A["equity_cf"], name="Equity CF", marker_color=NAVY),
                     go.Scatter(x=[str(y) for y in A.index], y=A["equity_cf"].cumsum(), name="Cumulative", line_color=RED)])
    c1.plotly_chart(fig_layout(fig, "Sponsor equity cash flows (USD m)"), width="stretch")
    rt = pd.DataFrame({"Unlevered project": [m["project_irr_pre_tax"], m["project_irr_post_tax"], m["project_npv"]],
                       "Levered equity": [float("nan"), m["equity_irr"], m["equity_npv"]]},
                      index=["IRR pre-tax", "IRR post-tax", f"NPV @ {a.cost_of_equity:.0%} (USD m)"])
    c2.dataframe(rt.style.format("{:,.4f}", na_rep="-"), width="stretch")
    c2.markdown(f"- Equity multiple **{m['equity_multiple']:.2f}x**\n- Payback **{m['equity_payback_years_from_fc']:.2f}** yrs from FC\n"
                f"- Average cash yield **{m['avg_cash_yield']:.1%}**\n- Total distributions **USD {m['total_distributions']:,.1f}m**"
                + (f"\n- Refinancing proceeds **USD {m['refi_proceeds']:,.1f}m**" if m["refinanced"] else ""))
    st.plotly_chart(fig_layout(go.Figure(go.Bar(x=[str(y) for y in ops.index], y=ops["distribution"] / m["equity"],
                                                marker_color=TEAL)), "Cash-on-cash yield on equity", ".0%"), width="stretch")

with tabs[4]:
    c1, c2 = st.columns(2)
    ay = [str(y) for y in A.index]
    fig = go.Figure([go.Bar(x=ay, y=A["net_income"], name="Net income", marker_color=TEAL),
                     go.Bar(x=ay, y=A["dividends"], name="Dividends", marker_color=NAVY),
                     go.Bar(x=ay, y=A["capital_return"], name="Return of capital", marker_color=LIGHT)])
    c1.plotly_chart(fig_layout(fig, "Net income and distributions (USD m)"), width="stretch")
    fig = go.Figure([go.Scatter(x=ay, y=A[c], name=n, stackgroup="a") for c, n in
                     [("ppe_net", "PP&E"), ("working_capital", "Working capital"), ("cash_and_reserves", "Cash & reserves")]] +
                    [go.Scatter(x=ay, y=A["debt_closing"], name="Senior debt", line=dict(color=RED, width=3))])
    c2.plotly_chart(fig_layout(fig, "Balance sheet: assets vs senior debt (USD m, year end)"), width="stretch")
    st.caption(f"CIT USD {m['cit_total']:,.1f}m and zakat USD {m['zakat_total']:,.1f}m over the life. Balance sheet "
               f"max difference {m['max_bs_diff']:.1e}.")
    st.dataframe(A[["revenue", "ebitda", "maintenance_expense", "book_depreciation", "interest_ops", "profit_before_tax",
                    "cit", "zakat", "tax_accrued", "tax_paid", "net_income", "dividends", "capital_return", "ppe_net",
                    "cash_and_reserves", "debt_closing", "tax_payable", "share_capital", "retained_earnings", "bs_check"]]
                 .style.format("{:,.2f}"), width="stretch")
    trc = [c for c in A.columns if c.startswith("interest_") and c != "interest_ops"]
    st.markdown("**Senior tranches** (pari passu, pro-rata): " + ", ".join(
        f"{n} {s:.0%} ({adj * 1e4:+.0f} bp)" for n, s, adj in a.tranches))
    st.dataframe(A.loc[A["debt_closing"] > 1e-6, trc + [c for c in A.columns if c.startswith("debt_closing_")]]
                 .style.format("{:,.2f}"), width="stretch")

with tabs[5]:
    h = heavy(a)
    sc = h["scen"]
    st.markdown("**Re-sized** = debt re-sculpted to the stressed case (pre-close, max debt capacity). "
                "**Held** = current debt package held (post-close lender view).")
    show = sc[["resized_debt", "resized_dscr_debt_capacity", "resized_equity_irr", "fixed_year1_cfads", "fixed_min_dscr",
               "fixed_llcr_at_cod", "fixed_equity_irr", "fixed_lockup_quarters", "fixed_sponsor_cure_total"]]
    st.dataframe(show.style.format({c: "{:.2%}" if "irr" in c else "{:.2f}" for c in show.columns}), width="stretch")
    tor = h["tor"].sort_values("delta_equity_irr", ascending=False)
    c1, c2 = st.columns(2)
    c1.plotly_chart(fig_layout(go.Figure(go.Bar(y=tor.index, x=tor["delta_equity_irr"] * 100, orientation="h", marker_color=NAVY)),
                               "Tornado: change in equity IRR (pp), debt held"), width="stretch")
    c2.plotly_chart(fig_layout(go.Figure(go.Bar(y=tor.index, x=tor["min_dscr"], orientation="h", marker_color=TEAL)),
                               "Min DSCR under each stress (x), debt held"), width="stretch")

with tabs[6]:
    h = heavy(a)
    name = st.selectbox("Table", list(h["sens"]))
    t = h["sens"][name]
    pct_fmt = "IRR" in name
    fig = go.Figure(go.Heatmap(z=t.values, x=[str(c) for c in t.columns], y=[str(i) for i in t.index], colorscale="RdYlGn",
                               text=[[f"{v:.1%}" if pct_fmt else f"{v:,.2f}" for v in row] for row in t.values],
                               texttemplate="%{text}"))
    st.plotly_chart(fig_layout(fig, name), width="stretch")

with tabs[7]:
    h = heavy(a)
    sz = h["sizing"]
    piv = sz.pivot(index="target_dscr", columns="tenor_years", values="debt")
    fig = go.Figure(go.Heatmap(z=piv.values, x=[f"{c}y" for c in piv.columns], y=[f"{i:.2f}x" for i in piv.index],
                               colorscale="Blues", texttemplate="%{z:,.0f}"))
    st.plotly_chart(fig_layout(fig, "Debt raised (USD m) by target DSCR and tenor"), width="stretch")
    st.dataframe(sz.style.format({"debt": "{:,.1f}", "dscr_capacity": "{:,.1f}", "gearing": "{:.1%}", "min_dscr": "{:.2f}",
                                  "llcr_at_cod": "{:.2f}", "avg_debt_service": "{:,.1f}", "equity": "{:,.1f}", "equity_irr": "{:.2%}"}),
                 width="stretch")

with tabs[8]:
    h = heavy(a)
    st.dataframe(h["structures"].style.format({"debt": "{:,.1f}", "equity": "{:,.1f}", "gearing": "{:.1%}", "min_dscr": "{:.2f}",
                                               "llcr_at_cod": "{:.2f}", "tenor": "{:.1f}", "equity_irr": "{:.2%}",
                                               "equity_multiple": "{:.2f}", "equity_npv": "{:,.1f}", "payback": "{:.2f}",
                                               "refi_proceeds": "{:,.1f}"}, na_rep="-"), width="stretch")
    st.markdown("**Syndication** (illustrative lender groups and fees, not transaction terms)")
    syn = syndicate(a, m["debt"])
    st.dataframe(lender_groups(syn).style.format({"final_hold": "{:,.1f}", "total_fee": "{:,.2f}", "share_of_debt": "{:.1%}",
                                                  "fee_pct_of_hold": "{:.2%}"}), width="stretch")
    st.caption(f"Upfront fee USD {syn['total_fee'].sum():,.2f}m to lenders; ECA premium USD {r.uses['ECA premium']:,.2f}m "
               "to the ECA, financed in the construction budget.")

with tabs[9]:
    st.dataframe(pd.DataFrame(checks), width="stretch")

with tabs[10]:
    st.subheader("Assumption register")
    st.dataframe(pd.DataFrame(register_rows(a)), width="stretch")
    st.subheader("Data source register")
    st.dataframe(pd.DataFrame(SOURCES, columns=["id", "title", "publisher", "url", "supports", "verification"]), width="stretch")
    if st.button("Build Excel model for current inputs"):
        h = heavy(a)
        with tempfile.TemporaryDirectory() as d:
            p = export_excel(r, Path(d) / "model.xlsx", h["scen"], h["sens"], h["sizing"], h["structures"], h["tor"])
            st.download_button("Download Excel", p.read_bytes(), "gcc_solar_pf_model.xlsx")
    st.download_button("Download quarterly model (CSV)", q.to_csv(index=False).encode(), "quarterly_model.csv")
