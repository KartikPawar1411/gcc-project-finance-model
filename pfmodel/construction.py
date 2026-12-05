"""Construction schedule, capital expenditure and construction funding (sources & uses)."""
import numpy as np


def capex_schedule(a, tl):
    """Hard-cost spend per quarter. A construction delay stretches the S-curve over more quarters."""
    prof = np.asarray(a.capex_profile, float)
    cum = np.concatenate([[0.0], np.cumsum(prof) / prof.sum()])
    cum_new = np.interp(np.linspace(0, 1, tl.build_q + 1), np.linspace(0, 1, len(prof) + 1), cum)
    spend = np.zeros(tl.n)
    spend[:tl.build_q] = a.hard_cost_usd_m * np.diff(cum_new)
    return spend


def delay_lds(a):
    """EPC delay liquidated damages for the contractor's construction delay (not grid/COD delay), capped."""
    return min(a.delay_ld_usd_m_per_q * max(a.construction_delay_q, 0), a.ld_cap_pct_epc * a.epc_usd_m)


def eca_share(a):
    """Share of senior debt under ECA cover (tranches named "ECA...")."""
    return sum(s for n, s, _ in a.tranches if n.startswith("ECA"))


def fund_construction(a, tl, spend, debt, dsra_initial, rate_q, wc_initial=0.0):
    """Debt/equity funding of all construction-period uses.

    Uses = hard costs + IDC + commitment fees + upfront fee + ECA premium + initial DSRA + initial working capital,
    less EPC delay LDs received in the last construction quarter. Funding order follows
    `a.equity_funding`: pro-rata at the solved gearing, equity first ("upfront") or debt first
    ("backended"). IDC depends on draws and draws depend on total uses, so total funded uses are
    solved by fixed-point iteration (resolved explicitly, no hidden circularity).
    """
    c = tl.cod_idx
    cod_cash = dsra_initial + wc_initial
    lds = delay_lds(a)
    uses_total = spend.sum() + cod_cash + debt * 0.1
    for it in range(200):
        g = debt / uses_total if uses_total > 0 else 0.0
        equity_target = uses_total - debt
        bal = eq_cum = 0.0
        idc, cfee, upfront, eca, dsra_f, wc_f, ld, draws, eq = (np.zeros(tl.n) for _ in range(9))
        upfront[0] = a.upfront_fee * debt
        eca[0] = a.eca_premium * eca_share(a) * debt        # paid to the ECA at close, financed in the budget
        dsra_f[c - 1], wc_f[c - 1], ld[c - 1] = dsra_initial, wc_initial, lds
        for q in range(c):
            idc[q] = bal * rate_q[q]
            cfee[q] = max(debt - bal, 0.0) * a.commitment_fee * tl.yf[q]
            uses_q = spend[q] + idc[q] + cfee[q] + upfront[q] + eca[q] + dsra_f[q] + wc_f[q] - ld[q]
            if a.equity_funding == "upfront":
                eq[q] = min(uses_q, max(equity_target - eq_cum, 0.0))
                draws[q] = uses_q - eq[q]
            elif a.equity_funding == "backended":
                draws[q] = min(uses_q, max(debt - bal, 0.0))
                eq[q] = uses_q - draws[q]
            else:
                draws[q] = uses_q * g
                eq[q] = uses_q - draws[q]
            bal += draws[q]
            eq_cum += eq[q]
        new_total = spend.sum() + idc.sum() + cfee.sum() + upfront.sum() + eca.sum() + cod_cash - lds
        if abs(new_total - uses_total) < 1e-9:
            break
        uses_total = new_total
    else:
        raise RuntimeError("Construction funding did not converge")
    return dict(spend=spend, idc=idc, commitment_fee=cfee, upfront_fee=upfront, eca_premium=eca, dsra_funding=dsra_f, wc_funding=wc_f,
                delay_lds=ld, debt_draw=draws, equity_contribution=eq, uses_total=new_total, iterations=it + 1)


def sources_and_uses(a, f, debt):
    uses = {
        "EPC contract": a.epc_usd_m * (1 + a.capex_overrun),
        "Contingency": a.epc_usd_m * a.contingency_pct_epc * (1 + a.capex_overrun),
        "Development & owner's costs": a.development_usd_m * (1 + a.capex_overrun),
        "Grid interconnection": a.grid_interconnection_usd_m * (1 + a.capex_overrun),
        "Land & site preparation": a.land_site_prep_usd_m * (1 + a.capex_overrun),
        "Interest during construction": f["idc"].sum(),
        "Upfront fee": f["upfront_fee"].sum(),
        "ECA premium": f["eca_premium"].sum(),
        "Commitment fees": f["commitment_fee"].sum(),
        "Initial DSRA funding": f["dsra_funding"].sum(),
        "Initial working capital": f["wc_funding"].sum(),
    }
    sources = {"Senior secured debt": f["debt_draw"].sum(), "Sponsor equity": f["equity_contribution"].sum()}
    if f["delay_lds"].sum() > 0:
        sources["EPC delay liquidated damages"] = f["delay_lds"].sum()
    return sources, uses
