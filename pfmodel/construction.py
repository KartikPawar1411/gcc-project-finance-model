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


def fund_construction(a, tl, spend, debt, dsra_initial, rate_q, wc_initial=0.0):
    """Pro-rata debt/equity funding of all construction-period uses.

    Uses = hard costs + IDC + commitment fees + upfront fee + initial DSRA + initial working capital.
    IDC depends on draws and draws depend on total uses, so the gearing ratio is solved
    by fixed-point iteration (the model's only funding circularity, resolved explicitly).
    """
    c = tl.cod_idx
    cod_cash = dsra_initial + wc_initial
    uses_total = spend.sum() + cod_cash + debt * 0.1
    for it in range(200):
        g = debt / uses_total if uses_total > 0 else 0.0
        bal = 0.0
        idc, cfee, upfront, dsra_f, draws, eq = (np.zeros(tl.n) for _ in range(6))
        upfront[0] = a.upfront_fee * debt
        dsra_f[c - 1] = dsra_initial
        wc_f = np.zeros(tl.n)
        wc_f[c - 1] = wc_initial
        for q in range(c):
            idc[q] = bal * rate_q[q]
            cfee[q] = max(debt - bal, 0.0) * a.commitment_fee / 4
            uses_q = spend[q] + idc[q] + cfee[q] + upfront[q] + dsra_f[q] + wc_f[q]
            draws[q] = uses_q * g
            eq[q] = uses_q - draws[q]
            bal += draws[q]
        new_total = spend.sum() + idc.sum() + cfee.sum() + upfront.sum() + cod_cash
        if abs(new_total - uses_total) < 1e-9:
            break
        uses_total = new_total
    else:
        raise RuntimeError("Construction funding did not converge")
    return dict(spend=spend, idc=idc, commitment_fee=cfee, upfront_fee=upfront, dsra_funding=dsra_f, wc_funding=wc_f,
                debt_draw=draws, equity_contribution=eq, uses_total=new_total, iterations=it + 1)


def sources_and_uses(a, f, debt):
    uses = {
        "EPC contract": a.epc_usd_m * (1 + a.capex_overrun),
        "Contingency": a.epc_usd_m * a.contingency_pct_epc * (1 + a.capex_overrun),
        "Development & owner's costs": a.development_usd_m * (1 + a.capex_overrun),
        "Grid interconnection": a.grid_interconnection_usd_m * (1 + a.capex_overrun),
        "Land & site preparation": a.land_site_prep_usd_m * (1 + a.capex_overrun),
        "Interest during construction": f["idc"].sum(),
        "Upfront fee": f["upfront_fee"].sum(),
        "Commitment fees": f["commitment_fee"].sum(),
        "Initial DSRA funding": f["dsra_funding"].sum(),
        "Initial working capital": f["wc_funding"].sum(),
    }
    sources = {"Senior secured debt": f["debt_draw"].sum(), "Sponsor equity": f["equity_contribution"].sum()}
    return sources, uses
