"""Generate the web slide deck files for Project Rimal from the live model. Usage: python design/gen_deck.py design/slides"""
import json, sys
from pathlib import Path
from html import escape as e

import numpy as np
from pfmodel.reporting.analysis import build_analysis
from pfmodel.syndication import syndicate, lender_groups

ROOT = Path(sys.argv[1]); P = ROOT / "project"; (P / "slides").mkdir(parents=True, exist_ok=True)
an = build_analysis(); r = an["result"]; m = r.metrics; a = r.a; A = r.annual; ops = A[A["revenue"] > 0]
sc, tor, st, be, sens = an["scenarios"], an["tornado"], an["structures"], an["breakevens"], an["sens"]
syn = syndicate(a, m["debt"]); grp = lender_groups(syn).reset_index(); gshare = syn.groupby("group")["share_of_debt"].sum()

def pct(v, d=1): return "n/a" if v is None or not np.isfinite(v) else (f"{v * 100:.{d}f}%".replace("-", "−"))
def xx(v): return "n/a" if v is None or not np.isfinite(v) else f"{v:.2f}x"
def num(v, d=1): return f"{v:,.{d}f}".replace("-", "−")
def pp(v): return f"{v * 100:+.2f} pp".replace("-", "−")

FOOT = '<div class="foot"><p>Hypothetical project · illustrative assumptions benchmarked to public data, not transaction terms</p><p class="pg"></p></div>'
slides = {}

def slide(sid, cls, body, notes=None, foot=True):
    slides[sid] = f'<section id="{sid}" class="{cls}">\n{body}\n{FOOT if foot else ""}' + (f"\n<aside>{e(notes)}</aside>" if notes else "") + "\n</section>\n"

def head(eyebrow, title):
    return f'<p class="eyebrow">{e(eyebrow)}</p>\n<h2>{e(title)}</h2>'

def table(cols, rows, widths=None, cls="", hl=None):
    th = "".join("<th" + (f' style="width:{widths[i]}"' if widths else "") + f">{e(c)}</th>" for i, c in enumerate(cols))
    out = [f'<table class="{cls}">', f"<tr>{th}</tr>"]
    for i, row in enumerate(rows):
        attr = ' class="hl"' if hl is not None and i == hl else ""
        out.append(f"<tr{attr}>" + "".join(f"<td>{e(str(c))}</td>" for c in row) + "</tr>")
    return "\n".join(out + ["</table>"])

def card(label, value, sub, i=0):
    return f'<div class="card rise" style="--i:{i}"><p class="label">{e(label)}</p><p class="num">{e(value)}</p><p class="sub">{e(sub)}</p></div>'

# ---------- 1 cover ----------
slide("cover", "dark cover", f'''<div class="band" aria-hidden="true"></div>
<div class="rule" aria-hidden="true"></div>
<p class="eyebrow">Project finance model · Kingdom of Saudi Arabia</p>
<h1>Project Rimal<br>Solar PV IPP</h1>
<p class="lede">{num(a.capacity_mwac, 0)} MWac utility-scale solar · 25-year PPA · debt sizing, credit and returns analysis</p>
<p class="pill">Hypothetical case for training and demonstration · not an actual transaction</p>''', foot=False)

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
<div class="col-l">{legend([("amber", "Revenue"), ("navy", "EBITDA"), ("blue dash", "CFADS (dashed)")])}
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
    return f'<div class="hrow rise" style="--i:{i}"><p class="hl-label">{e(label)}</p><div class="track"><div class="bar {cls}" style="width:{max(v, 0) / vmax * 100:.1f}%"></div></div><p class="hval">{e(txt)}</p></div>'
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

order = list(slides)
sections = {"s1": {"description": "Deal at a glance and market context", "start": "cover"},
            "s2": {"description": "Funding, operations and debt coverage", "start": "sources"},
            "s3": {"description": "Debt sizing and sponsor returns", "start": "sizing"},
            "s4": {"description": "Scenarios, risk ranking and sensitivities", "start": "scenarios"},
            "s5": {"description": "Financing structure and syndication", "start": "structures"},
            "s6": {"description": "Recommendations and method", "start": "recommendations"}}
deck = {"v": 5, "createdOnFiles": {"v": 1, "at": "2026-12-05T11:07:56Z"}, "lists": "css", "format": {"v": 1, "shared": ["project/deck.css"]},
        "title": "Project Rimal Solar PV IPP - Project Finance Deck", "order": order, "cover": "cover", "sections": sections,
        "faces": {"plex": {"family": "IBM Plex Sans", "href": "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap"}},
        "designSystems": []}
(P / "deck.json").write_text(json.dumps(deck, ensure_ascii=False, indent=1), encoding="utf-8")
for sid, html in slides.items():
    (P / "slides" / f"{sid}.html").write_text(html, encoding="utf-8")
print(order)
