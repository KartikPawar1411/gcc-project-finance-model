"""Generate the web slide deck and the credit summary / dashboard canvas for Project Rimal from the live model.
Usage: python design/gen_deck.py design/slides   (the canvas goes to design/canvas)"""
import json, sys
from pathlib import Path
from html import escape as e

import numpy as np
from pfmodel.reporting.analysis import build_analysis
from pfmodel.syndication import syndicate, lender_groups

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corp_kit as K  # noqa: E402

ROOT = Path(sys.argv[1]); P = ROOT / "project"; (P / "slides").mkdir(parents=True, exist_ok=True)
an = build_analysis(); r = an["result"]; m = r.metrics; a = r.a; A = r.annual; ops = A[A["revenue"] > 0]
sc, tor, st, be, sens = an["scenarios"], an["tornado"], an["structures"], an["breakevens"], an["sens"]
syn = syndicate(a, m["debt"]); grp = lender_groups(syn).reset_index(); gshare = syn.groupby("group")["share_of_debt"].sum()

def pct(v, d=1): return "n/a" if v is None or not np.isfinite(v) else (f"{v * 100:.{d}f}%".replace("-", "−"))
def xx(v): return "n/a" if v is None or not np.isfinite(v) else f"{v:.2f}x"
def num(v, d=1): return f"{v:,.{d}f}".replace("-", "−")
def pp(v): return f"{v * 100:+.2f} pp".replace("-", "−")

FOOT = "Project model outputs on illustrative assumptions benchmarked to public data (source register) · hypothetical project, not transaction terms"
slides = []

def slide(sid, cls, body, notes=None, foot=True):  # cls/foot kept for call-site compatibility: the kit frames every page
    slides.append({"type": "raw", "id": sid, "body": body, "notes": notes})

def head(eyebrow, title):
    return f'<h2>{e(title)}</h2>\n<p class="subhead">{e(eyebrow)}</p>'

def table(cols, rows, widths=None, cls="t24", hl=None):
    return K._table(cols, [[str(c) for c in r] for r in rows], cls or "t24", [int(w.rstrip("%")) for w in widths] if widths else None, hl)

def card(label, value, sub, i=0):
    return f'<div class="card rise" style="--i:{i}"><p class="label">{e(label)}</p><p class="num">{e(value)}</p><p class="sub">{e(sub)}</p></div>'

# ---------- 1 cover ----------
slides.append({"type": "cover", "id": "cover", "eyebrow": "Project finance model · Kingdom of Saudi Arabia", "title": ["Project Rimal", "Solar PV IPP"],
               "lede": f"{num(a.capacity_mwac, 0)} MWac utility-scale solar · 25-year PPA · debt sizing, credit and returns analysis",
               "tag": "Hypothetical case for training and demonstration · not an actual transaction"})

# ---------- 2 summary ----------
slide("summary", "light", f'''{head("Executive summary", "A gearing-capped, fully contracted deal that clears lenders but not the 8% equity hurdle")}
<div class="cards four">
{card("Total project cost", f"USD {m['total_uses']:,.0f}m", f"USD {m['cost_per_kwac']:,.0f} per kWac", 0)}
{card("Senior debt", f"USD {m['debt']:,.0f}m", f"{pct(m['gearing'], 0)} gearing · cap binds", 1)}
{card("Min DSCR", xx(m['min_dscr']), f"LLCR {xx(m['llcr_at_cod'])} · PLCR {xx(m['plcr_at_cod'])}", 2)}
{card("Equity IRR", pct(m['equity_irr'], 2), f"vs {pct(a.cost_of_equity, 0)} hurdle · {xx(m['equity_multiple'])} multiple", 3)}
</div>
<ul class="points">
<li>Debt still covers 1.00x with a {pct(1 - be['Generation factor for min DSCR = 1.00x (base debt)'])} generation shortfall or a {pct(be['Opex factor for min DSCR = 1.00x (base debt)'] - 1, 0)} opex increase.</li>
<li>Equity needs a tariff of USD {be['Tariff for equity IRR = cost of equity (USD/MWh)']:.2f}/MWh to clear its 8% hurdle; the PPA is USD {a.tariff_usd_mwh:.2f}.</li>
<li>Lenders: support with the covenant package. Sponsor: approve only with a tariff floor, locked EPC price and a refinancing plan.</li>
</ul>''')

# ---------- 3 market ----------
bench = [("Sudair (KSA)", "1,500", "12.39", "25", "PIF press release [S2]"),
         ("Najran (KSA, NREP R6)", "1,400", "~11.0", "25", "SPPC award, Oct-2025 [S5][S24]"),
         ("Ad Darb (KSA, NREP R6)", "600", "13.60", "25", "SPPC award [S5][S23]"),
         ("Samtah (KSA, NREP R6)", "600", "14.90", "25", "SPPC award [S23]"),
         ("Sufun (KSA, NREP R6)", "400", "15.10", "n/a", "SPPC award [S23]"),
         ("Al Dhafra (UAE, EWEC)", "2,000", "13.50", "n/a", "EWEC award [S25]"),
         ("Project Rimal (this model)", "1,500", f"{a.tariff_usd_mwh:.2f}", "25", "Illustrative assumption")]
slide("market", "light", f'''{head("Market context", "Rimal’s tariff sits inside the public Round 6 range")}
{table(["Project", "MWac", "Tariff (USD/MWh)", "PPA years", "Source"], bench, ["30%", "11%", "19%", "13%", "27%"], "t26", hl=6)}
<p class="note">Cost: Sudair ~USD 605/kWac (2021), Haden/Muwayh/Al Khushaybi ~582 (2024), IRENA 2024 global 691; Rimal USD {m['cost_per_kwac']:,.0f}, below all of them, so it needs EPC bids. Debt: ~72–78% of cost and 27.3–28-year tenors on recent KSA deals.</p>''')

# ---------- 4 sources & uses ----------
FIN = ["Interest during construction", "Upfront fee", "ECA premium", "Commitment fees"]
uses = [(k, num(v)) for k, v in r.uses.items() if k not in FIN]
uses.insert(5, ("Financing costs (IDC, fees, ECA premium)", num(sum(r.uses[k] for k in FIN))))
uses += [("Total uses", num(m["total_uses"]))]
dshare = m["debt"] / m["total_uses"]
slide("sources", "light", f'''{head("Sources and uses", f"USD {m['total_uses']:,.0f}m funded 80/20; the gearing cap sets the debt")}
<div class="split">
<div class="col-l">{table(["Use of funds", "USD m"], uses, ["74%", "26%"], "t24 su", hl=len(uses) - 1)}</div>
<div class="col-r">
<p class="label">Sources at financial close</p>
<div class="stack"><div class="seg debt" style="width:{dshare * 100:.1f}%"><p>Senior debt<br>USD {m['debt']:,.1f}m · {pct(dshare, 0)}</p></div><div class="seg eq" style="width:{(1 - dshare) * 100:.1f}%"><p>Equity<br>{pct(1 - dshare, 0)}</p></div></div>
<p class="body">Sponsor equity USD {m['equity']:,.1f}m, drawn pro-rata with debt over the 8-quarter build.</p>
<p class="body">Financing costs in the budget: IDC {num(r.uses['Interest during construction'])}, upfront fee {num(r.uses['Upfront fee'])}, ECA premium {num(r.uses['ECA premium'])} and commitment fees {num(r.uses['Commitment fees'])} (USD m).</p>
</div></div>''')

# ---------- chart helpers ----------
years = [int(y) for y in ops.index]
def line_chart(series, ymax, w=1080, h=440, left=72, top=16):
    pw, ph = w - left - 16, h - top - 48
    X = lambda i: left + pw * i / (len(years) - 1)
    Y = lambda v: top + ph * (1 - v / ymax)
    grid = "".join(f'<line x1="{left}" y1="{Y(v):.1f}" x2="{left + pw}" y2="{Y(v):.1f}" stroke="#D0D7E1" stroke-width="2"/>' for v in range(0, ymax + 1, 20))
    DASH = 'stroke-dasharray="14 10"'
    paths = "".join(f'<polyline fill="none" stroke="{c}" stroke-width="6" {DASH if dash else ""} points="' + " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals)) + '"/>' for vals, c, dash in series)
    svg = f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-label="Line chart">{grid}{paths}</svg>'
    ylab = "".join(f'<p class="axis" style="left:0;top:{Y(v) - 16:.0f}px;width:{left - 12}px;text-align:right">{v}</p>' for v in range(0, ymax + 1, 20))
    xlab = "".join(f'<p class="axis" style="left:{X(i) - 40:.0f}px;top:{h - 36}px;width:80px;text-align:center">{years[i]}</p>' for i in range(0, len(years), 6))
    return f'<div class="chart" style="width:{w}px;height:{h}px">{svg}{ylab}{xlab}</div>'

def legend(items):
    return '<div class="legend">' + "".join(f'<div class="key"><div class="sw {cls}"></div><p>{e(t)}</p></div>' for cls, t in items) + "</div>"

# ---------- 5 operations ----------
slide("operations", "light", f'''{head("Operations", "Revenue declines only with 0.4% a year degradation")}
<div class="split">
<div class="col-l">{legend([("blue", "Revenue"), ("navy", "EBITDA"), ("steel", "CFADS (dashed)")])}
{line_chart([(ops['revenue'].values, '#1F5AA6', False), (ops['ebitda'].values, '#0A2540', False), (ops['cfads'].values, '#7F9CC2', True)], 80)}
<p class="axisnote">USD m per year, P50 generation</p></div>
<div class="col-r stats">
<div class="stat"><p class="num">{m['year1_generation_gwh']:,.0f} GWh</p><p class="sub">Year-1 generation ({a.specific_yield_kwh_kwp:,.0f} kWh/kWp)</p></div>
<div class="stat"><p class="num">USD {m['year1_revenue']:,.1f}m</p><p class="sub">Year-1 revenue at USD {a.tariff_usd_mwh:.2f}/MWh</p></div>
<div class="stat"><p class="num">{pct(m['year1_ebitda'] / m['year1_revenue'], 0)}</p><p class="sub">Year-1 EBITDA margin (USD {m['year1_ebitda']:,.1f}m)</p></div>
<div class="stat"><p class="num">USD {m['year1_cfads']:,.1f}m</p><p class="sub">Year-1 cash flow available for debt service</p></div>
</div></div>''')

# ---------- 6 sculpting ----------
w, h, left, top = 1664, 470, 72, 16
pw, ph = w - left - 16, h - top - 48; n = len(years); bw = pw / n
Y = lambda v: top + ph * (1 - v / 60)
bars = "".join(f'<rect x="{left + i * bw + 4:.1f}" y="{Y(c):.1f}" width="{bw - 8:.1f}" height="{Y(0) - Y(c):.1f}" fill="#C9D7EA"/>'
               + (f'<rect x="{left + i * bw + 14:.1f}" y="{Y(d):.1f}" width="{bw - 28:.1f}" height="{Y(0) - Y(d):.1f}" fill="#0A2540"/>' if d > 0 else "")
               for i, (c, d) in enumerate(zip(ops["cfads"].values, ops["debt_service"].values)))
grid = "".join(f'<line x1="{left}" y1="{Y(v):.1f}" x2="{left + pw}" y2="{Y(v):.1f}" stroke="#D0D7E1" stroke-width="2"/>' for v in range(0, 61, 20))
ylab = "".join(f'<p class="axis" style="left:0;top:{Y(v) - 16:.0f}px;width:{left - 12}px;text-align:right">{v}</p>' for v in range(0, 61, 20))
xlab = "".join(f'<p class="axis" style="left:{left + (i + .5) * bw - 40:.0f}px;top:{h - 36}px;width:80px;text-align:center">{years[i]}</p>' for i in range(0, n, 4))
slide("sculpting", "light", f'''{head("Debt sculpting", f"Debt service tracks CFADS at {xx(m['min_dscr'])} until Dec-2051")}
{legend([("sand", "CFADS"), ("navy", "Senior debt service")])}
<div class="chart" style="width:{w}px;height:{h}px"><svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-label="CFADS and debt service by year">{grid}{bars}</svg>{ylab}{xlab}</div>
<p class="axisnote">USD m per year. Sculpted to a {xx(a.target_dscr)} target; the 80% gearing cap binds, so the DSCR is {xx(m['min_dscr'])}. Two PPA years remain after maturity.</p>''')

# ---------- 7 coverage (dark, big number) ----------
slide("coverage", "dark", f'''{head("Coverage", "Flat cover, with headroom over every covenant")}
<div class="split even">
<div class="col-l big"><p class="hero">{xx(m['min_dscr'])}</p><p class="sub">minimum and average DSCR, every year from COD to {m['final_maturity']:%b-%Y}</p></div>
<div class="col-r">{table(["Measure", "Value"], [("LLCR at COD", xx(m['llcr_at_cod'])), ("PLCR at COD", xx(m['plcr_at_cod'])), ("Distribution lock-up", f"DSCR < {xx(a.lockup_dscr)}"), ("Event of default", f"DSCR < {xx(a.default_dscr)}"), ("DSRA at COD", f"USD {m['dsra_initial']:,.1f}m (6 months)"), ("Tenor from COD", f"{m['debt_tenor_from_cod_years']:.0f} years")], ["55%", "45%"], "t28 onDark")}</div>
</div>''')

# ---------- 8 sizing ----------
sz = an["sizing"]; tenors = sorted(sz["tenor_years"].unique()); dscrs = sorted(sz["target_dscr"].unique())
rows = []
for d in dscrs:
    row = [f"{d:.2f}x"]
    for t in tenors:
        rr = sz[(sz["target_dscr"] == d) & (sz["tenor_years"] == t)].iloc[0]
        row.append(f"{rr['debt']:,.0f} ({rr['dscr_capacity']:,.0f})")
    rows.append(row)
slide("sizing", "light", f'''{head("Debt sizing", "Below a 1.30x target, the gearing cap sets the debt")}
{table(["Target DSCR"] + [f"{t:.0f} years" for t in tenors], rows, ["20%"] + ["16%"] * len(tenors), "t26")}
<p class="note">Debt raised in USD m, with DSCR-only capacity in brackets. Base case: {xx(a.target_dscr)} and {a.debt_tenor_years:.0f} years gives USD {m['debt']:,.0f}m. Longer tenors add capacity at a falling rate; 23 years keeps a 2-year PPA tail.</p>''')

# ---------- 9 returns ----------
def hbar(label, v, vmax, cls, txt, i):
    return f'<div class="hrow rise" style="--i:{i}"><p class="hl-label">{e(label)}</p><div class="track"><div class="bar {cls}" style="width:{max(v, 0) / vmax * 80:.1f}%"></div><p class="bv">{e(txt)}</p></div></div>'
slide("returns", "light", f'''{head("Sponsor returns", f"Leverage lifts {pct(m['project_irr_post_tax'], 2)} to {pct(m['equity_irr'], 2)}, still short of 8%")}
<div class="hbars">
{hbar("Project IRR, pre-tax", m['project_irr_pre_tax'], .1, "blue", pct(m['project_irr_pre_tax'], 2), 0)}
{hbar("Project IRR, post-tax", m['project_irr_post_tax'], .1, "blue", pct(m['project_irr_post_tax'], 2), 1)}
{hbar("Equity IRR, levered", m['equity_irr'], .1, "navy", pct(m['equity_irr'], 2), 2)}
{hbar("Cost of equity (hurdle)", a.cost_of_equity, .1, "amber", pct(a.cost_of_equity, 2) + " hurdle", 3)}
</div>
<div class="cards four">
{card("Equity NPV at 8%", f"USD {num(m['equity_npv'])}m", "negative: below hurdle", 4)}
{card("Equity multiple", xx(m['equity_multiple']), f"USD {m['total_distributions']:,.0f}m distributed", 5)}
{card("Payback", f"{m['equity_payback_years_from_fc']:.2f} yrs", "from financial close", 6)}
{card("Return of capital", f"USD {m['total_capital_return']:,.0f}m", "of distributions, not dividends", 7)}
</div>''')

# ---------- 10 scenarios ----------
rows = []
for s in ["Base", "Upside", "Downside", "Severe downside"]:
    rr = sc.loc[s]
    rows.append((s, num(rr['resized_debt'], 0), pct(rr['resized_equity_irr']), xx(rr['fixed_min_dscr']), pct(rr['fixed_equity_irr']), f"{int(rr['fixed_lockup_quarters'])}", num(rr['fixed_sponsor_cure_total'])))
slide("scenarios", "light", f'''{head("Scenarios", "Downside holds; the severe case needs sponsor cure")}
{table(["Case", "Re-sized debt", "Re-sized equity IRR", "Held: min DSCR", "Held: equity IRR", "Lock-up quarters", "Sponsor cure (USD m)"], rows, ["20%", "13%", "13%", "13%", "13%", "13%", "15%"], "t26")}
<ul class="points small">
<li><b>Re-sized</b> = debt re-sculpted before close. <b>Held</b> = base debt kept, the lender’s view.</li>
<li>Downside: +10% capex, 2-quarter delay, −5% generation, +10% opex, +100 bp, 0.6%/yr degradation.</li>
<li>Severe: +20% capex, 4 + 2 quarters of delay, −10% generation, +20% opex, +200 bp, 0.8%/yr degradation, 97% availability.</li>
</ul>''')

# ---------- 11 tornado ----------
tmax = tor["delta_equity_irr"].abs().max()
rows = "".join(f'<div class="trow"><p class="tl">{e(s)}</p><div class="track"><div class="bar {"amber" if d > 0 else "navy"}" style="width:{abs(d) / tmax * 100:.1f}%"></div></div><p class="tv">{pp(d)} · DSCR {xx(rr["min_dscr"])}</p></div>'
               for s, rr in tor.sort_values("delta_equity_irr").iterrows() for d in [rr["delta_equity_irr"]])
slide("tornado", "light", f'''{head("Risk ranking", "Tariff, capex and yield move equity returns most")}
<div class="trows">{rows}</div>
<p class="note">Change in equity IRR with base debt held, and the resulting minimum DSCR. The one positive bar (paid EPC delay LDs) is marked +.</p>''')

# ---------- 12 sensitivity ----------
t1 = sens["Equity IRR: tariff (USD/MWh) vs capex overrun"]
t2 = sens["Min DSCR (base debt held): generation vs opex"]
r1 = [[str(i)] + [pct(v) for v in t1.loc[i]] for i in t1.index]
r2 = [[i.replace("gen x", "×")] + [f"{v:.2f}x" for v in t2.loc[i]] for i in t2.index]
slide("sensitivity", "light", f'''{head("Sensitivities", "Each USD 0.50/MWh of tariff adds about 1.6 IRR points")}
<div class="split even">
<div><p class="label">Equity IRR · tariff (USD/MWh) across, capex overrun down</p>{table(["Capex"] + [f"{c:.1f}" for c in t1.columns], r1, None, "t24")}</div>
<div><p class="label">Min DSCR, base debt held · opex across, generation down</p>{table(["Gen."] + [c.replace("opex x", "×") for c in t2.columns], r2, None, "t24")}</div>
</div>
<p class="note">Base cell: USD {a.tariff_usd_mwh:.2f}/MWh with no overrun gives {pct(m['equity_irr'])}. DSCR drops below 1.00x at 90% generation with opex 20% higher.</p>''')

# ---------- 13 structures ----------
rows = [(s, num(rr['debt'], 0), pct(rr['gearing']), xx(rr['min_dscr']), pct(rr['equity_irr']), xx(rr['equity_multiple']), f"{rr['payback']:.1f}") for s, rr in st.iterrows()]
slide("structures", "light", f'''{head("Financing structures", "Option A at close, with refinancing as the upside")}
{table(["Structure", "Debt", "Gearing", "Min DSCR", "Equity IRR", "Multiple", "Payback (yrs)"], rows, ["40%", "9%", "10%", "11%", "11%", "9%", "10%"], "t24", hl=0)}
<ul class="points small">
<li>Refinancing in operating year 5 (D) adds {pp(st.iloc[3]['equity_irr'] - st.iloc[0]['equity_irr'])} once there is an operating record.</li>
<li>Option C needs 85% gearing, above the ~72–78% seen on public KSA deals: only with committed terms.</li>
<li>All-equity earns only the unlevered {pct(st.iloc[4]['equity_irr'])}: leverage is what makes this tariff investable.</li>
</ul>''')

# ---------- 14 syndication ----------
rows = [(g["group"], g["role"], f"{g['lenders']:.0f}", num(g['final_hold']), pct(g['share_of_debt']), f"{g['total_fee']:.2f}", pct(g['fee_pct_of_hold'], 2)) for _, g in grp.iterrows()]
slide("syndication", "light", f'''{head("Syndication (illustrative)", f"USD {m['debt']:,.0f}m underwritten by {(syn['role'] == 'MLA').sum()} arrangers, held by {len(syn)} lenders")}
{table(["Lender group", "Role", "Lenders", "Final hold (USD m)", "Share", "Fees (USD m)", "Fee % of hold"], rows, ["33%", "12%", "9%", "13%", "9%", "11%", "13%"], "t24")}
<ul class="points small">
<li>Upfront fee {pct(a.upfront_fee, 2)} (USD {syn['total_fee'].sum():.2f}m): {pct(a.mla_participation_fee, 2)} on arranger holds, {pct(a.participant_fee, 2)} on participant tickets, the rest is the underwriting fee.</li>
<li>ECA premium {pct(a.eca_premium, 1)} of the covered tranche (USD {r.uses['ECA premium']:.2f}m), paid to the ECA and financed.</li>
<li>Largest lender {pct(syn['share_of_debt'].max())}; the commercial bank group holds {pct(gshare.max(), 0)} and can block a two-thirds vote alone. Lender names are generic.</li>
</ul>''')

# ---------- 15 recommendations (accent) ----------
slide("recommendations", "accent", f'''{head("Recommendations", "Support the debt; approve the equity only on conditions")}
<div class="split even">
<div class="rec"><h3>Lenders</h3><ul>
<li>Support the USD {m['debt']:,.1f}m senior facility.</li>
<li>Covenants: lock-up {xx(a.lockup_dscr)}, default {xx(a.default_dscr)}, 6-month DSRA, MRA, ≥ {pct(a.hedge_ratio, 0)} hedged.</li>
<li>Conditions: independent P50/P90 yield report, EPC delay LDs covering debt service, PPA review.</li>
</ul></div>
<div class="rec"><h3>Sponsor</h3><ul>
<li>Approve only with a tariff of at least USD {be['Tariff for equity IRR = cost of equity (USD/MWh)']:.2f}/MWh.</li>
<li>Lock the EPC price: a 15% overrun costs {pp(tor.loc['Construction cost overrun +15%', 'delta_equity_irr'])} of IRR.</li>
<li>Plan a post-COD refinancing ({pp(st.iloc[3]['equity_irr'] - st.iloc[0]['equity_irr'])}).</li>
</ul></div>
</div>''')

# ---------- 16 methodology (dark) ----------
from pfmodel.checks import run_checks
ck = run_checks(r)
slide("method", "dark", f'''{head("Methodology", "One quarterly engine behind every number in this deck")}
<ul class="points onDark">
<li>Quarterly model from financial close to PPA expiry, in USD millions; Python engine with an Excel export.</li>
<li>Debt sculpted to a target DSCR and capped by gearing; IDC, fees, DSRA and tax circularities solved by iteration.</li>
<li>KSA tax: 20% CIT on the foreign share, zakat on the Saudi share, declining-balance depreciation.</li>
<li>Every stress run twice: debt re-sized (capacity) and base debt held (lender downside).</li>
<li>{sum(c['passed'] for c in ck)} of {len(ck)} integrity checks pass, from sources = uses to a balance sheet that balances every quarter.</li>
<li>Sources: public awards and tax guides, each page opened and logged in the source register.</li>
</ul>''')

sections = [("Deal at a glance and market context", "cover"), ("Funding, operations and debt coverage", "sources"),
            ("Debt sizing and sponsor returns", "sizing"), ("Scenarios, risk ranking and sensitivities", "scenarios"),
            ("Financing structure and syndication", "structures"), ("Recommendations and method", "recommendations")]
print(K.deck(ROOT, "Project Rimal Solar PV IPP - Project Finance Deck", slides, FOOT, sections))

# ---------- canvas: credit summary (tear sheet) and dashboard concept, from the same run ----------
fx = lambda v, d=1: f"USD {num(v, d)}m"  # noqa: E731
breakeven = be["Tariff for equity IRR = cost of equity (USD/MWh)"]
gap = breakeven - a.tariff_usd_mwh
fixed = [(s_, sc.loc[s_]) for s_ in ["Base", "Upside", "Downside", "Severe downside"]]
scen_rows = [[s_, xx(rr["fixed_min_dscr"]), pct(rr["fixed_equity_irr"]), f"{int(rr['fixed_lockup_quarters'])}", num(rr["fixed_sponsor_cure_total"])] for s_, rr in fixed]
scen_head = ["Case", "Min DSCR", "Equity IRR", "Lock-up qtrs", "Cure (USD m)"]
cover_txt = (f"Debt still covers 1.00x with a {pct(1 - be['Generation factor for min DSCR = 1.00x (base debt)'])} generation shortfall "
             f"or a {pct(be['Opex factor for min DSCR = 1.00x (base debt)'] - 1, 0)} opex increase.")
top_risks = tor.sort_values("delta_equity_irr").head(6)
stack_debt = [(f"Senior debt {num(m['debt'])} · {pct(dshare, 0)}", round(dshare * 100, 1), K.NAVY), (f"Equity {num(m['equity'])}", round((1 - dshare) * 100, 1), K.LIGHT)]
gcol = [K.NAVY, K.BLUE, K.LIGHT]
short = lambda g_: next((v for k, v in (("commercial", "Commercial"), ("eca", "ECA-covered"), ("islamic", "Islamic")) if k in g_.lower()), g_)  # noqa: E731
stack_syn = [(f"{short(g_)} {pct(v_, 0)}", round(v_ * 100, 1), gcol[i % 3]) for i, (g_, v_) in enumerate(gshare.sort_values(ascending=False).items())]
syn_txt = (f"Upfront fee {pct(a.upfront_fee, 2)} (USD {syn['total_fee'].sum():.2f}m). ECA premium {pct(a.eca_premium, 1)} of the covered tranche "
           f"(USD {r.uses['ECA premium']:.2f}m), financed. Largest single lender {pct(syn['share_of_debt'].max())}. Lender names are generic.")
cond_l = "Independent P50/P90 yield report · EPC delay LDs covering debt service · PPA legal review"
cond_s = f"Tariff of at least USD {breakeven:.2f}/MWh to clear {pct(a.cost_of_equity, 0)} · locked EPC price · post-COD refinancing plan ({pp(st.iloc[3]['equity_irr'] - st.iloc[0]['equity_irr'])})"
onepager = {
    "page_title": "Project Rimal credit summary", "h": 1140, "board": "Credit summary (tear sheet)", "eyebrow": "Project Rimal · Credit summary",
    "title": f"{num(a.capacity_mwac, 0)} MWac solar PV, Saudi Arabia: USD {m['debt']:,.0f}m senior facility",
    "subline": f"25-year PPA at USD {a.tariff_usd_mwh:.2f}/MWh · {a.construction_quarters}-quarter build · sculpted to {xx(a.target_dscr)} over {a.debt_tenor_years:.0f} years, capped at {pct(m['gearing'], 0)} gearing",
    "rec_title": "Recommendation", "rec_lines": [("Lenders:", "support, with the covenant package"), ("Sponsor:", "approve only on conditions")],
    "kpis": [("Total project cost", f"USD {m['total_uses']:,.0f}m", f"USD {m['cost_per_kwac']:,.0f} per kWac"),
             ("Senior debt", f"USD {m['debt']:,.0f}m", f"{pct(m['gearing'], 0)} gearing · cap binds"),
             ("Minimum DSCR", xx(m["min_dscr"]), f"LLCR {xx(m['llcr_at_cod'])} · PLCR {xx(m['plcr_at_cod'])}"),
             ("Equity IRR", pct(m["equity_irr"], 2), f"vs {pct(a.cost_of_equity, 0)} hurdle · {xx(m['equity_multiple'])}"),
             ("Tenor from COD", f"{m['debt_tenor_from_cod_years']:.0f} years", "2-year PPA tail")],
    "left": [{"title": "Sources and uses (USD m)", "stack": stack_debt, "table": (["Use of funds", "USD m"], [list(u) for u in uses]), "total": True},
             {"title": "Covenant package", "table": (["Term", "Level"], [["Distribution lock-up", f"DSCR below {xx(a.lockup_dscr)}"], ["Event of default", f"DSCR below {xx(a.default_dscr)}"],
                                                                         ["Debt service reserve", f"6 months, USD {m['dsra_initial']:,.1f}m at COD"], ["Maintenance reserve", "Funded from CFADS"],
                                                                         ["Interest rate hedging", f"At least {pct(a.hedge_ratio, 0)} of debt"]])},
             {"title": "Year-1 operations (P50)", "text": f"{m['year1_generation_gwh']:,.0f} GWh generated · revenue USD {m['year1_revenue']:,.1f}m · EBITDA USD {m['year1_ebitda']:,.1f}m "
                                                          f"({pct(m['year1_ebitda'] / m['year1_revenue'], 0)} margin) · CFADS USD {m['year1_cfads']:,.1f}m."}],
    "right": [{"title": "Scenarios, base debt held", "table": (scen_head, scen_rows), "text": cover_txt},
              {"title": "Syndication (illustrative)", "stack": stack_syn,
               "table": (["Lender group", "Role", "Lenders", "Hold", "Fees"], [[g["group"], g["role"], f"{g['lenders']:.0f}", num(g["final_hold"]), f"{g['total_fee']:.2f}"] for _, g in grp.iterrows()]),
               "text": syn_txt}],
    "risks_title": "Key risks: change in equity IRR, base debt held",
    "risks": [(s_, pp(rr["delta_equity_irr"]), f"Min DSCR {xx(rr['min_dscr'])}") for s_, rr in top_risks.head(4).iterrows()],
    "boxes": [("Lender conditions", cond_l), ("Sponsor conditions", cond_s)], "foot": FOOT}
ck = run_checks(r)
dash = {
    "page_title": "Project Rimal dashboard concept", "h": 1310, "board": "Model dashboard concept", "brand": "Project Rimal · PF model", "tag": "Hypothetical · illustrative",
    "toggles": ["Base", "Upside", "Downside", "Severe"], "toggle_label": "Scenario",
    "nav": ["Overview", "Assumptions", "Operations", "Debt and coverage", "Returns", "Scenarios", "Sensitivities", "Structures", "Financing and syndication", "Sources and checks"],
    "side_note": ("Model checks", f"{sum(c['passed'] for c in ck)} of {len(ck)} passing", "Balance sheet balances, debt repaid at maturity, sources equal uses"),
    "title": "Overview", "subline": f"{num(a.capacity_mwac, 0)} MWac solar PV · 25-year PPA at USD {a.tariff_usd_mwh:.2f}/MWh · financial close {a.financial_close:%b-%Y} · COD {m['cod_date']:%b-%Y}",
    "alert": (f"Equity IRR {pct(m['equity_irr'], 2)} is {'below' if m['equity_irr'] < a.cost_of_equity else 'above'} the {pct(a.cost_of_equity, 0)} hurdle.",
              f"Break-even tariff USD {breakeven:.2f}/MWh, USD {abs(gap):.2f} {'above' if gap >= 0 else 'below'} the PPA."),
    "kpis": [("Senior debt", f"USD {m['debt']:,.0f}m", f"{pct(m['gearing'], 0)} gearing · cap binds"),
             ("Min DSCR", xx(m["min_dscr"]), f"Target {xx(a.target_dscr)} · lock-up {xx(a.lockup_dscr)}"),
             ("LLCR at COD", xx(m["llcr_at_cod"]), f"PLCR {xx(m['plcr_at_cod'])} at COD"),
             ("Equity IRR", pct(m["equity_irr"], 2), f"Hurdle {pct(a.cost_of_equity, 2)} · {xx(m['equity_multiple'])}"),
             (f"Equity NPV at {pct(a.cost_of_equity, 0)}", fx(m["equity_npv"]), "Below hurdle" if m["equity_npv"] < 0 else "Above hurdle"),
             ("Payback", f"{m['equity_payback_years_from_fc']:.2f} yrs", "From financial close")],
    "chart": {"title": "CFADS and debt service, USD m a year", "sub": f"Sculpted to a flat {xx(m['min_dscr'])} DSCR from COD to the final repayment in {m['final_maturity']:%Y}",
              "labels": [str(y) for y in years], "ticks": [str(y) for y in years[::6]],
              "series": [("Debt service", [float(v) for v in ops["debt_service"].values], K.NAVY),
                         ("CFADS headroom", [max(float(c_ - d_), 0) for c_, d_ in zip(ops["cfads"].values, ops["debt_service"].values)], K.LIGHT)]},
    "rows": [[{"title": "Scenarios, base debt held", "table": (scen_head, scen_rows), "text": f"Lock-up below {xx(a.lockup_dscr)}, default below {xx(a.default_dscr)}. " + cover_txt},
              {"title": "What moves equity IRR (pp, base debt held)", "bars": [(s_, rr["delta_equity_irr"] * 100, pp(rr["delta_equity_irr"])) for s_, rr in top_risks.iterrows()]}],
             [{"title": f"Sources and uses, USD {num(m['total_uses'])}m", "stack": stack_debt, "table": (["Use", "USD m"], [list(u) for u in uses]), "total": True},
              {"title": "Syndication (illustrative)", "stack": stack_syn,
               "table": (["Lender group", "Role", "Lenders", "Hold, USD m", "Fees, USD m"], [[g["group"], g["role"], f"{g['lenders']:.0f}", num(g["final_hold"]), f"{g['total_fee']:.2f}"] for _, g in grp.iterrows()]),
               "text": syn_txt}]],
    "foot": FOOT}
K.canvas(Path(__file__).resolve().parent / "canvas", "Project Rimal - Credit One-Pager and Dashboard Design", onepager, dash)
