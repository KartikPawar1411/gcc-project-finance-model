"""Generates the lender credit memo, sponsor IC memo, financing recommendation and analysis pack
as Markdown. Every number is pulled from the model run, so documents never drift from the model."""
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ..assumptions import SOURCES
from ..syndication import lender_groups, syndicate

DISCLAIMER = ("> **Hypothetical project.** Project Rimal is an illustrative case built for training and demonstration. "
              "Assumptions are benchmarked to public data (see the source register) but are not the terms of any "
              "actual transaction. Not investment advice.")


def pct(v, d=1):
    return "n/a" if v is None or not np.isfinite(v) else f"{v * 100:.{d}f}%"


def x(v):
    return "n/a" if v is None or not np.isfinite(v) else f"{v:.2f}x"


def usd(v, d=1):
    return "n/a" if v is None or not np.isfinite(v) else f"USD {v:,.{d}f}m"


def md_table(df, fmt=None, index=True):
    fmt = fmt or {}
    cols = list(df.columns)
    head = ([df.index.name or ""] if index else []) + [str(c) for c in cols]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for idx, row in df.iterrows():
        cells = [str(idx)] if index else []
        for c in cols:
            v = row[c]
            f = fmt.get(c, fmt.get("*"))
            if f and isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
                cells.append(f(v))
            elif isinstance(v, (float, np.floating)):
                cells.append("n/a" if not np.isfinite(v) else f"{v:,.2f}")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _common(an):
    r = an["result"]; m = r.metrics; a = r.a
    sc = an["scenarios"]; tor = an["tornado"]
    return r, m, a, sc, tor


def _transaction_table(r):
    m, a = r.metrics, r.a
    rows = [("Project", a.project_name), ("Location", a.country),
            ("Capacity", f"{a.capacity_mwac:,.0f} MWac / {a.capacity_mwp:,.0f} MWp"),
            ("Offtaker / contract", f"State procurer (SPPC-style), {a.ppa_term_years}-year BOO PPA, flat USD {a.tariff_usd_mwh:.2f}/MWh"),
            ("Financial close / COD", f"{a.financial_close} / {m['cod_date']}"),
            ("Total project cost", f"{usd(m['total_uses'])} (USD {m['cost_per_kwac']:,.0f}/kWac)"),
            ("Senior debt / equity", f"{usd(m['debt'])} / {usd(m['equity'])} ({pct(m['gearing'])} gearing)"),
            ("Tenor / final maturity", f"{m['debt_tenor_from_cod_years']:.1f} years from COD / {m['final_maturity']}"),
            ("All-in rate (years 1-5)", pct(a.base_rate + a.margin_steps[0][1], 2) + f" (swap {pct(a.base_rate, 2)} + margin)"),
            ("Sizing", f"Sculpted at {x(a.target_dscr)} P50 DSCR, capped at {pct(a.max_gearing, 0)} gearing; binding: {m['binding_constraint']}"),
            ("Min / avg DSCR", f"{x(m['min_dscr'])} / {x(m['avg_dscr'])}"),
            ("LLCR / PLCR at COD", f"{x(m['llcr_at_cod'])} / {x(m['plcr_at_cod'])}"),
            ("DSRA", f"{a.dsra_quarters * 3} months forward debt service ({usd(m['dsra_initial'])} at COD)")]
    return md_table(pd.DataFrame(rows, columns=["Term", "Value"]).set_index("Term"))


def syndication_section(r):
    a, debt = r.a, r.metrics["debt"]
    d = syndicate(a, debt); g = lender_groups(d)
    mla = d[d["role"] == "MLA"]
    if debt <= 0:
        return "No senior debt in this case."
    grp = d.groupby("group")["share_of_debt"].sum(); big = grp.idxmax()
    return f"""The {usd(debt)} senior debt is underwritten by {len(mla)} mandated lead arrangers (MLAs) across the three
tranches and sold down to {len(d) - len(mla)} participant banks, giving {len(d)} lenders at close. Lender names are
generic: bank numbers, holds, tickets and fees are illustrative, not the terms of any transaction.

{md_table(g.reset_index(), {'lenders': lambda v: f'{v:.0f}', 'final_hold': lambda v: f'{v:,.1f}', 'total_fee': lambda v: f'{v:,.2f}',
                'share_of_debt': pct, 'fee_pct_of_hold': lambda v: pct(v, 2)}, index=False)}

- **Fees.** The {pct(a.upfront_fee, 2)} upfront fee ({usd(d['total_fee'].sum(), 2)}) pays {pct(a.mla_participation_fee, 2)} on
  MLA holds and {pct(a.participant_fee, 2)} on participant tickets; the remaining {usd(d['underwriting_fee'].sum(), 2)} is the
  MLAs' underwriting fee, split by commitment. MLAs earn {pct(mla['fee_pct_of_hold'].min(), 2)}-{pct(mla['fee_pct_of_hold'].max(), 2)}
  on their final hold. Commitment fees accrue to each lender pro-rata to its hold.
- **Holds.** {'; '.join(f'{t} MLAs keep {pct(h, 0)} of their underwriting' for t, _g, _n, h, _t in a.syndication)}. The
  largest single lender holds {pct(d['share_of_debt'].max())} of the debt, {'below' if d['share_of_debt'].max() < 1 / 3 else 'above'} the one-third needed to block a
  two-thirds majority vote. By group, the {big} group holds {pct(grp.max())}, so it {'can' if grp.max() > 1 / 3 else 'cannot'}
  block such a vote alone.
- **ECA premium.** The ECA is paid {pct(a.eca_premium, 1)} of the covered tranche upfront ({usd(r.uses['ECA premium'], 2)}). It is
  financed in the construction budget, separate from the lenders' fees above.
- **Intercreditor.** All tranches rank pari passu under a common terms agreement with one security package; the
  Islamic tranche also needs an Ijara agent."""


def lender_memo(an):
    r, m, a, sc, tor = _common(an)
    be = an["breakevens"]
    fx = sc[[c for c in sc.columns if c.startswith("fixed_")]].copy()
    fx.columns = [c.replace("fixed_", "") for c in fx.columns]
    down = fx[["year1_cfads", "min_dscr", "avg_dscr", "llcr_at_cod", "equity_irr", "dsra_draw_quarters",
               "lockup_quarters", "default_quarters", "sponsor_cure_total"]]
    worst = tor.index[0]
    sev = fx.loc["Severe downside"]; dn = fx.loc["Downside"]
    dscr_headroom = m["min_dscr"] / a.lockup_dscr - 1
    return f"""# Lender Credit Assessment Memorandum - {a.project_name}

*Prepared {date.today()} from model run. Senior secured project finance facility.*

{DISCLAIMER}

## 1. Transaction summary

{_transaction_table(r)}

## 2. Recommendation

**Supportive of the senior facility as structured, subject to the conditions in section 10.** The debt is sized
at {pct(m['gearing'])} gearing, which is the binding constraint ({m['binding_constraint']}); the P50 sculpted DSCR
is therefore {x(m['min_dscr'])} in every period rather than the {x(a.target_dscr)} sizing target. This gives
{pct(dscr_headroom)} headroom to the {x(a.lockup_dscr)} distribution lock-up and absorbs a
{pct(1 - be['Generation factor for min DSCR = 1.00x (base debt)'])} fall in generation or a
{pct(be['Opex factor for min DSCR = 1.00x (base debt)'] - 1)} increase in operating costs before debt service is
uncovered from operating cash flow. The combined Downside case (min DSCR {x(dn['min_dscr'])}, LLCR
{x(dn['llcr_at_cod'])}) {'triggers the lock-up in ' + str(int(dn['lockup_quarters'])) + ' quarter(s)' if dn['lockup_quarters'] else 'stays above the lock-up'}
{'and needs ' + usd(dn['sponsor_cure_total']) + ' of sponsor cures' if dn['sponsor_cure_total'] > 0 else 'but is serviced without sponsor support'}.
The Severe downside case {'requires ' + usd(sev['sponsor_cure_total']) + ' of sponsor cures' if sev['sponsor_cure_total'] > 0 else 'is serviced without cures'}
(min DSCR {x(sev['min_dscr'])}, LLCR {x(sev['llcr_at_cod'])}).

## 3. Project viability

* Contracted, single-buyer revenue: {r.a.ppa_term_years}-year PPA with a flat USD tariff of USD {a.tariff_usd_mwh:.2f}/MWh,
  which sits between the public Round 6 awards for Ad Darb (13.60) and Samtah (14.90). The project carries no
  merchant price risk during the loan life.
* Year-1 P50 generation {m['year1_generation_gwh']:,.0f} GWh, revenue {usd(m['year1_revenue'])}, EBITDA
  {usd(m['year1_ebitda'])} ({pct(m['year1_ebitda'] / m['year1_revenue'])} margin) and CFADS {usd(m['year1_cfads'])}.
* Total cost of USD {m['cost_per_kwac']:,.0f}/kWac is **below** the public benchmarks (Sudair ~USD 605/kWac in
  2021; Haden/Muwayh/Al Khushaybi ~USD 582/kW in 2024; IRENA 2024 global average USD 691/kW; recent 15 GW KSA
  solar+wind portfolio ~USD 547/kW). That reflects lower
  module prices since 2023 but is an aggressive assumption: it must be confirmed by EPC bids (see the capex stresses).
* Unlevered post-tax project IRR is {pct(m['project_irr_post_tax'], 2)}: low, consistent with the very competitive
  tariffs in GCC solar tenders. Credit strength comes from contract quality and cost position, not margin.

## 4. PPA counterparty risk

The offtaker is a state-owned single buyer, so the credit is effectively linked to the Kingdom's sovereign credit
standing. The model assumes full and timely payment ({a.receivable_days:.0f} receivable days). Due diligence must
confirm, from the actual PPA: any government support or payment-security arrangement; termination payment
regime (debt coverage on offtaker default and on force majeure); change-in-law and tax-change protection;
deemed-energy compensation for grid curtailment; and the currency mechanism (USD tariff paid in SAR at the 3.75 peg).
These are diligence items, not model outputs.

## 5. Construction risk

* Assumed fixed-price, date-certain EPC of {usd(a.epc_usd_m)} with {pct(a.contingency_pct_epc, 0)} contingency.
* **Cost overrun +15%** (base debt held, overrun equity-funded): min DSCR {x(fx.loc['Construction cost overrun +15%', 'min_dscr'])}
  (lenders unaffected), equity IRR falls to {pct(fx.loc['Construction cost overrun +15%', 'equity_irr'])}. Requires a
  sponsor equity commitment for overruns (standby equity / contingent equity LC).
* **Construction delay +2 quarters** (contractor delay, EPC delay LDs of {usd(a.delay_ld_usd_m_per_q)} per quarter,
  capped at {pct(a.ld_cap_pct_epc, 0)} of EPC, received at COD): min DSCR {x(fx.loc['Construction delay +2 quarters (EPC LDs paid)', 'min_dscr'])}, equity IRR
  {pct(fx.loc['Construction delay +2 quarters (EPC LDs paid)', 'equity_irr'])}. **Grid / COD delay +2 quarters** (no LDs, as the EPC contractor is not liable):
  min DSCR {x(fx.loc['Delayed COD (grid) +2 quarters', 'min_dscr'])}, equity IRR
  {pct(fx.loc['Delayed COD (grid) +2 quarters', 'equity_irr'])}. Because the PPA term runs from scheduled COD, every
  quarter of delay is revenue lost at the end of the term; LDs arrive at COD, so in present-value terms they can more than
  offset it. The real protection depends on the LD rate and cap in the EPC contract and on any deemed-COD relief in the PPA.

## 6. Operating risk

O&M cost is {usd(a.om_usd_per_kwac * a.capacity_mwac / 1000)} p.a. (USD {a.om_usd_per_kwac}/kWac), total opex
{usd(r.annual['total_opex'][r.annual['total_opex'] > 0].iloc[0])} in year 1, inflating at {pct(a.opex_inflation)}.
A +20% opex shock gives a min DSCR of {x(fx.loc['Higher opex +20%', 'min_dscr'])}. Inverter replacement
({usd(a.inverter_replacement_usd_m)} real, years {a.inverter_replacement_years}) is pre-funded through a maintenance
reserve account, which keeps the sculpted repayment profile smooth.

## 7. Resource and generation risk

The P50 specific yield of {a.specific_yield_kwh_kwp:,.0f} kWh/kWp is **not site-specific** and is the single largest
uncertainty in this model (equal to the tariff in elasticity). Lenders should require an independent energy yield
assessment and size on the lower of P50 at {x(a.target_dscr)} and P90 (1-year) at ~1.00-1.05x.

* P90-type generation (-7%): min DSCR {x(fx.loc['Lower generation -7% (P90-type)', 'min_dscr'])}.
* Degradation 0.8%/yr (vs {pct(a.degradation)}): min DSCR {x(fx.loc['Higher degradation 0.8%/yr', 'min_dscr'])} - degradation
  compounds into the back end of the loan life.
* Availability 97%: min DSCR {x(fx.loc['Lower availability 97%', 'min_dscr'])}.

## 8. Debt repayment capacity

* Debt service is sculpted to CFADS, so the DSCR is flat at {x(m['min_dscr'])}; average annual debt service is
  {usd(m['avg_annual_debt_service'])}.
* LLCR at COD {x(m['llcr_at_cod'])}; PLCR {x(m['plcr_at_cod'])}. The PLCR/LLCR gap reflects a
  {a.ppa_term_years - m['debt_tenor_from_cod_years']:.0f}-year contracted tail after final maturity ({m['final_maturity']}),
  available to absorb a restructuring.
* Break-evens (base debt held, min DSCR = 1.00x): generation factor
  {be['Generation factor for min DSCR = 1.00x (base debt)']:.3f}, opex factor
  {be['Opex factor for min DSCR = 1.00x (base debt)']:.2f}, tariff USD
  {be['Tariff for min DSCR = 1.00x (base debt, USD/MWh)']:.2f}/MWh.
* Interest rate: {pct(a.hedge_ratio, 0)} of the debt is swapped, so a +150 bp post-close move only lowers the min DSCR to
  {x(fx.loc['Higher interest rates +150 bp', 'min_dscr'])}. Before close the same move cuts DSCR-based debt capacity by
  {usd(-an['tornado'].loc['Higher interest rates +150 bp', 'delta_debt_capacity'])}.

## 9. Key downside scenarios (base-case debt held)

{md_table(down, {'year1_cfads': lambda v: f'{v:,.1f}', 'min_dscr': x, 'avg_dscr': x, 'llcr_at_cod': x,
                 'equity_irr': pct, 'sponsor_cure_total': lambda v: f'{v:,.1f}',
                 'dsra_draw_quarters': lambda v: f'{v:.0f}', 'lockup_quarters': lambda v: f'{v:.0f}',
                 'default_quarters': lambda v: f'{v:.0f}'})}

The largest single downside to coverage is **{tor['delta_min_dscr'].idxmin()}**; the largest to equity value is
**{worst}**. Severe downside combines all stresses at once and is a solvency test, not a forecast.

## 10. Covenant package and conditions

| Covenant / condition | Proposed level | Rationale |
|---|---|---|
| Distribution lock-up | Trailing 12m DSCR < {x(a.lockup_dscr)} | {pct(dscr_headroom)} headroom in base case |
| Event of default | Trailing 12m DSCR < {x(a.default_dscr)} | Tested in Downside / Severe cases |
| DSRA | {a.dsra_quarters * 3} months forward debt service, cash or LC | Funded at COD from construction budget |
| MRA | Inverter replacement fully pre-funded by year {min(a.inverter_replacement_years) - 1} | Smooths CFADS |
| Hedging | >= {pct(a.hedge_ratio, 0)} of debt swapped at close | Rate shock materially reduces capacity pre-close |
| Gearing | Max {pct(a.max_gearing, 0)} at COD | Currently the binding constraint |
| Sponsor support | Overrun and delay equity commitment until COD | Construction stresses fall on equity |
| CPs | Independent energy yield (P50/P90), EPC LDs >= debt service, PPA review | Section 7 and 4 |

## 11. Syndication (illustrative)

{syndication_section(r)}

## 12. Basis of preparation and limitations

Quarterly model, FC to PPA expiry, USD millions. Debt sized by sculpting to target DSCR subject to a gearing cap;
circularities (IDC/fees/DSRA and interest tax shield) solved by iteration to < 1e-8. CIT uses
{a.tax_depreciation_method} tax depreciation with the 25% loss-utilisation cap; zakat uses a simplified balance-sheet base
(net profit + opening net current assets); tax is paid {'in Q2 of the following year' if a.tax_payment_lag else 'as it accrues'}.
Interest accrues on a {a.day_count.upper()} basis. {'No merchant tail after PPA expiry.' if not a.merchant_tail_years else
f'A {a.merchant_tail_years}-year merchant tail at USD {a.merchant_price_usd_mwh:.2f}/MWh follows PPA expiry (not counted in debt sizing).'}
The balance sheet balances in every quarter (max difference {m['max_bs_diff']:.1e}). All
{sum(c['passed'] for c in an['checks'])}/{len(an['checks'])} model integrity checks pass.
"""


def sponsor_memo(an):
    r, m, a, sc, tor = _common(an)
    be, st = an["breakevens"], an["structures"]
    rs = sc[[c for c in sc.columns if c.startswith("resized_")]].copy()
    rs.columns = [c.replace("resized_", "") for c in rs.columns]
    cases = rs.loc[["Base", "Upside", "Downside", "Severe downside"], ["total_uses", "debt", "gearing", "equity_irr",
                                                                       "project_irr_post_tax", "equity_multiple"]]
    hurdle = a.cost_of_equity
    meets = m["equity_irr"] >= hurdle
    refi = st.loc["D. Base + refinancing in op-year 5"]
    aggr = st.loc["C. Aggressive: 1.15x / 24y / 85% cap"]
    tor_tbl = tor[["delta_equity_irr", "equity_irr", "delta_min_dscr"]]
    return f"""# Sponsor Investment Committee Memorandum - {a.project_name}

*Prepared {date.today()} from model run.*

{DISCLAIMER}

## 1. Recommendation

**{'Approve' if meets else 'Approve only with conditions'}.** The base case delivers a levered post-tax equity IRR of
**{pct(m['equity_irr'], 2)}** against an {pct(hurdle, 0)} cost of equity (NPV {usd(m['equity_npv'])}), a
{x(m['equity_multiple'])} multiple and an average cash yield of {pct(m['avg_cash_yield'])} on invested equity.
{'Returns clear the hurdle with limited cushion.' if meets else 'The base case sits at the hurdle, so value depends on execution.'}
Conditions: (i) bid tariff no lower than **USD {be['Tariff for equity IRR = cost of equity (USD/MWh)']:.2f}/MWh** (the
tariff at which equity IRR equals the cost of equity); (ii) EPC price locked before bid; (iii) a refinancing plan
after COD, which lifts the equity IRR to {pct(refi['equity_irr'], 2)} in the model.

## 2. Returns: unlevered vs levered

| Metric | Value |
|---|---|
| Project IRR, pre-tax (unlevered) | {pct(m['project_irr_pre_tax'], 2)} |
| Project IRR, post-tax (unlevered) | {pct(m['project_irr_post_tax'], 2)} |
| Equity IRR, post-tax (levered) | {pct(m['equity_irr'], 2)} |
| Equity NPV @ {pct(hurdle, 0)} | {usd(m['equity_npv'])} |
| Equity multiple | {x(m['equity_multiple'])} |
| Payback from financial close | {m['equity_payback_years_from_fc']:.2f} years |
| Total distributions | {usd(m['total_distributions'])} on {usd(m['equity'])} invested |

Leverage adds {pct(m['equity_irr'] - m['project_irr_post_tax'], 2)} of IRR because the after-tax cost of debt
(~{pct((a.base_rate + a.margin_steps[0][1]) * (1 - a.foreign_ownership * a.cit_rate - (1 - a.foreign_ownership) * a.zakat_rate), 2)})
is below the unlevered post-tax return ({pct(m['project_irr_post_tax'], 2)}). The spread is narrow, so the levered
return is very sensitive to anything that moves either side of it.

## 3. Capital structure

{md_table(pd.DataFrame({'USD m': {**r.uses, 'Total uses': m['total_uses']}}), {'*': lambda v: f'{v:,.1f}'})}

{md_table(pd.DataFrame({'USD m': {**r.sources, 'Total sources': sum(r.sources.values())}}), {'*': lambda v: f'{v:,.1f}'})}

Debt : equity {m['debt_to_equity']:.2f} : 1. The {pct(a.max_gearing, 0)} gearing cap binds before the {x(a.target_dscr)}
DSCR target: CFADS would support {usd(m['dscr_debt_capacity'])} of debt, {usd(m['dscr_debt_capacity'] - m['debt'])} more
than is raised.

Of {usd(m['total_distributions'])} distributed over the life, {usd(m['total_dividends'])} can be paid as dividends
out of retained earnings and {usd(m['total_capital_return'])} has to go back as a return of capital, because book
depreciation and early interest hold accounting profit below cash flow. The shareholder agreement needs a
capital-reduction route or shareholder loans so that this cash is not trapped.

## 4. Scenario returns (debt re-sized to each case)

{md_table(cases, {'total_uses': lambda v: f'{v:,.1f}', 'debt': lambda v: f'{v:,.1f}', 'gearing': pct,
                  'equity_irr': pct, 'project_irr_post_tax': pct, 'equity_multiple': x})}

## 5. Financial risks (ranked by equity IRR impact, base debt held)

{md_table(tor_tbl, {'delta_equity_irr': lambda v: f'{v * 100:+.2f} pp', 'equity_irr': pct,
                    'delta_min_dscr': lambda v: f'{v:+.2f}x'})}

Revenue-side risks dominate: tariff and specific yield move equity IRR by the same amount (both scale revenue).
A {pct(be['Capex overrun for equity IRR = 0%'])} capex overrun would take the equity IRR to zero.

## 6. Value creation levers

* **Refinancing** after 4 operating years at a {a.refi_margin_reduction * 1e4:.0f} bp lower margin, re-sculpted at
  {x(a.refi_dscr)}: {usd(refi['refi_proceeds'])} of proceeds, equity IRR {pct(refi['equity_irr'], 2)}, payback
  {refi['payback']:.2f} years.
* **Higher leverage** (1.15x / 24 years / 85% cap): equity IRR {pct(aggr['equity_irr'], 2)} - only if lenders accept it.
* **Capex and yield**: each 5% EPC saving is worth ~{pct(abs(an['elasticity'].set_index('input').loc['epc_usd_m', 'high']) / 2, 2)}
  of IRR; each 1% of extra yield is worth about as much as 1% of tariff.
* **Post-PPA value**: a 5-year extension or merchant tail at USD {a.merchant_price_usd_mwh:.2f}/MWh lifts the equity IRR
  to {pct(an['levers']['merchant_tail']['equity_irr'], 2)}. The base case gives it no value, because KSA has no merchant
  market and an extension is not contracted.
* **Tax depreciation**: the base uses declining balance at {pct(a.tax_depreciation_rate, 0)}, which front-loads losses
  that the 25% utilisation cap then defers; straight-line would give {pct(an['levers']['straight_line_tax']['equity_irr'], 2)}.
  The asset-group allocation needs tax advice.
* **Outside the model**: development premium and EPC/O&M margins for integrated sponsors.

## 7. Financing recommendation

See *financing_structure_recommendation.md*. In short: take the base senior package at close and plan a
refinancing; do not bid on the aggressive structure unless lenders commit to it.
"""


def financing_recommendation(an):
    r, m, a, sc, tor = _common(an)
    st = an["structures"]
    tbl = st[["debt", "equity", "gearing", "binding", "min_dscr", "tenor", "equity_irr", "equity_multiple",
              "equity_npv", "payback", "refi_proceeds"]]
    best = st["equity_irr"].idxmax()
    return f"""# Financing Structure Recommendation - {a.project_name}

{DISCLAIMER}

## Options compared

{md_table(tbl, {'debt': lambda v: f'{v:,.1f}', 'equity': lambda v: f'{v:,.1f}', 'gearing': pct, 'min_dscr': x,
                'tenor': lambda v: f'{v:.1f}', 'equity_irr': pct, 'equity_multiple': x,
                'equity_npv': lambda v: f'{v:,.1f}', 'payback': lambda v: f'{v:.2f}',
                'refi_proceeds': lambda v: f'{v:,.1f}'})}

## Recommendation

1. **At financial close: senior secured, sculpted debt at {x(a.target_dscr)} P50 / {a.debt_tenor_years:.0f}-year
   tenor / {pct(a.max_gearing, 0)} gearing cap (Option A).** It raises {usd(m['debt'])}, keeps a
   {a.ppa_term_years - m['debt_tenor_from_cod_years']:.0f}-year PPA tail, and leaves the DSCR at {x(m['min_dscr'])},
   which lenders will see as conservative for a contracted asset.
2. **Plan a refinancing (Option D)** once the plant has an operating record: re-sculpting at {x(a.refi_dscr)} with a
   lower margin releases {usd(st.loc['D. Base + refinancing in op-year 5', 'refi_proceeds'])} to equity.
   Refinancing is an upside, not a base-case assumption for the bid.
3. **Option C** returns {pct(st.loc['C. Aggressive: 1.15x / 24y / 85% cap', 'equity_irr'], 2)} (highest in the table: {best}). It relies on 85% gearing
   and a 1-year tail, which the public KSA deal data (~72% debt on the 15 GW portfolio) does not support. Use it only
   with committed lender terms.
4. **Option B** (conservative) costs {pct(st.loc['A. Base: sculpted 1.20x / 23y / 80% cap', 'equity_irr'] - st.loc['B. Conservative: 1.30x / 20y / 75% cap', 'equity_irr'], 2)}
   of IRR. It is the fallback if the energy yield assessment comes in below P50.
5. **All-equity (Option E)** returns the unlevered {pct(st.loc['E. All sponsor equity (no debt)', 'equity_irr'], 2)}:
   project finance leverage is what makes the bid investable at this tariff.
"""


def analysis_pack(an):
    r, m, a, sc, tor = _common(an)
    A = r.annual
    ops = A[A["revenue"] > 0]
    cov = ops[["revenue", "ebitda", "cfads", "interest_ops", "principal", "debt_service", "dscr", "llcr", "plcr",
               "debt_closing", "dsra_close", "distribution"]]
    f1 = lambda v: f"{v:,.1f}"
    sizing = an["sizing"].copy()
    unc = an["sizing_uncapped"].copy()
    sens_md = "\n\n".join(f"### {t}\n\n" + md_table(df, {"*": (pct if "IRR" in t else x if t.startswith("Min DSCR") else f1)})
                          for t, df in an["sens"].items())
    be = pd.DataFrame({"Value": an["breakevens"]})
    fin = ops[["profit_before_tax", "cit", "zakat", "tax_paid", "net_income", "dividends", "capital_return",
               "total_assets", "debt_closing", "share_capital", "retained_earnings", "bs_check"]]
    tr = pd.DataFrame([{"tranche": n, "share": s, "margin_adj_bp": adj * 1e4,
                        "debt": s * m["debt"], "interest_ops": A[f"interest_{n.split()[0].lower()}"][A["revenue"] > 0].sum()}
                       for n, s, adj in a.tranches]).set_index("tranche")
    return f"""# Analysis Pack - {a.project_name}

{DISCLAIMER}

## 1. Sources and uses (USD m)

{md_table(pd.DataFrame({'USD m': {**r.uses, 'TOTAL USES': m['total_uses']}}), {'*': f1})}

{md_table(pd.DataFrame({'USD m': {**r.sources, 'TOTAL SOURCES': sum(r.sources.values())}}), {'*': f1})}

## 2. Debt sizing and sculpting

Method: CFADS_t / target DSCR gives the debt service each quarter in the {a.debt_tenor_years:.0f}-year repayment
window; the present value of that debt service at the all-in debt rate is the DSCR-based capacity
({usd(m['dscr_debt_capacity'])}). Debt raised = min(capacity, {pct(a.max_gearing, 0)} x total uses) =
**{usd(m['debt'])}** (binding: {m['binding_constraint']}). Where the cap binds, debt service is scaled down
uniformly, so the DSCR is flat at {x(m['min_dscr'])}.

### Sizing engine - with {pct(a.max_gearing, 0)} gearing cap

{md_table(sizing, {'debt': f1, 'dscr_capacity': f1, 'gearing': pct, 'min_dscr': x, 'llcr_at_cod': x,
                   'avg_debt_service': f1, 'equity': f1, 'equity_irr': pct, 'target_dscr': x,
                   'tenor_years': lambda v: f'{v:.0f}'}, index=False)}

### Sizing engine - DSCR only (no gearing cap)

{md_table(unc, {'debt': f1, 'dscr_capacity': f1, 'gearing': pct, 'min_dscr': x, 'llcr_at_cod': x,
                'avg_debt_service': f1, 'equity': f1, 'equity_irr': pct, 'target_dscr': x,
                'tenor_years': lambda v: f'{v:.0f}'}, index=False)}

## 3. DSCR and LLCR analysis (annual, operations)

{md_table(cov, {**{c: f1 for c in cov.columns}, 'dscr': x, 'llcr': x, 'plcr': x})}

## 4. Sponsor equity returns

| Metric | Value |
|---|---|
| Project IRR pre-tax / post-tax | {pct(m['project_irr_pre_tax'], 2)} / {pct(m['project_irr_post_tax'], 2)} |
| Equity IRR | {pct(m['equity_irr'], 2)} |
| Equity NPV @ {pct(a.cost_of_equity, 0)} | {usd(m['equity_npv'])} |
| Equity multiple | {x(m['equity_multiple'])} |
| Payback (years from FC) | {m['equity_payback_years_from_fc']:.2f} |
| Average cash-on-cash yield | {pct(m['avg_cash_yield'])} |

### Tax, dividend capacity and balance sheet (annual, operations)

{md_table(fin, {'*': f1, 'bs_check': lambda v: f'{v:.1e}'})}

CIT {usd(m['cit_total'])} and zakat {usd(m['zakat_total'])} over the project life. Distributions are paid as
dividends only out of retained earnings; the excess ({usd(m['total_capital_return'])} of {usd(m['total_distributions'])})
is classified as a return of share capital (or shareholder-loan repayment), so it needs a capital-reduction
mechanism in the shareholder agreement.

### Senior debt tranches (pari passu, drawn and repaid pro-rata)

{md_table(tr, {'share': pct, 'margin_adj_bp': lambda v: f'{v:+.0f}', 'debt': f1, 'interest_ops': f1})}

## 5. Scenario analysis

{md_table(sc.drop(columns=['group'])[['resized_debt', 'resized_dscr_debt_capacity', 'resized_equity_irr', 'fixed_year1_cfads',
                                       'fixed_min_dscr', 'fixed_llcr_at_cod', 'fixed_equity_irr', 'fixed_sponsor_cure_total']],
          {'resized_debt': f1, 'resized_dscr_debt_capacity': f1, 'resized_equity_irr': pct, 'fixed_year1_cfads': f1,
           'fixed_min_dscr': x, 'fixed_llcr_at_cod': x, 'fixed_equity_irr': pct, 'fixed_sponsor_cure_total': f1})}

*resized_* = debt re-sculpted to the stressed case (pre-close view, shows maximum debt capacity);
*fixed_* = base-case debt package held (post-close lender view).

## 6. Two-variable sensitivities

{sens_md}

## 7. Break-even analysis

{md_table(be, {'*': lambda v: f'{v:,.3f}'})}

## 8. Greatest downside risks

{md_table(tor, {'delta_equity_irr': lambda v: f'{v * 100:+.2f} pp', 'delta_min_dscr': lambda v: f'{v:+.3f}x',
                'min_dscr': x, 'equity_irr': pct, 'delta_debt_capacity': f1})}
"""


def write_all(an, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    docs = {"lender_credit_memo.md": lender_memo(an), "sponsor_ic_memo.md": sponsor_memo(an),
            "financing_structure_recommendation.md": financing_recommendation(an), "analysis_pack.md": analysis_pack(an)}
    for name, text in docs.items():
        (out / name).write_text(text, encoding="utf-8")
    return [out / n for n in docs]
