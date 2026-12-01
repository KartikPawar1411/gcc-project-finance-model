"""Orchestrator: links every schedule into one quarterly model and an annual reporting view.

Circularities (debt size <-> IDC/fees/DSRA, debt size <-> interest tax shield <-> CFADS) are
solved by explicit fixed-point iteration with a convergence test - no hidden circular refs.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import construction, debt as dm, opex as ox, returns as rt, revenue as rv
from .assumptions import BASE, Assumptions
from .cfads import cfads as calc_cfads
from .dsra import dsra_target
from .tax import depreciation, tax
from .timeline import build_timeline
from .waterfall import run_waterfall


@dataclass
class FixedDebt:
    """A debt package held constant across a stress case (amount + principal profile from COD)."""
    amount: float
    principal_frac: np.ndarray   # share of amount repaid in quarter k = 0, 1, ... after the base COD
    cod_idx: int                 # base-case COD index the profile is anchored to


@dataclass
class Result:
    a: Assumptions
    q: pd.DataFrame
    annual: pd.DataFrame
    sources: dict
    uses: dict
    metrics: dict
    fixed_debt: FixedDebt
    iterations: int
    extra: dict = field(default_factory=dict)


def run_model(a: Assumptions = BASE, fixed_debt: FixedDebt | None = None, max_iter=200, tol=1e-8) -> Result:
    tl = build_timeline(a)
    c = tl.cod_idx

    # --- Operations (independent of financing) ---------------------------------------
    gen = rv.generation_gwh(a, tl)
    tariff = rv.tariff(a, tl) * tl.ops
    revenue = rv.revenue_usd_m(gen, tariff)
    opex_lines = ox.opex(a, tl)
    total_opex = sum(opex_lines.values())
    ebitda = revenue - total_opex
    wc_bal, d_wc = ox.working_capital(a, tl, revenue, total_opex)
    # Receivables built in the first operating quarter are funded at COD from sources (not CFADS)
    wc_initial = max(d_wc[c], 0.0) if c < tl.n else 0.0
    d_wc_cfads = d_wc.copy()
    if c < tl.n:
        d_wc_cfads[c] -= wc_initial
    sustaining, inverter, mra = ox.maintenance_capex(a, tl)
    maint = sustaining + mra                      # CFADS charge
    spend = construction.capex_schedule(a, tl)

    # --- Unlevered project view --------------------------------------------------------
    _, tax_unlev = tax(a, tl, ebitda, np.zeros(tl.n), depreciation(a, tl, spend.sum()))
    cfads_unlev = calc_cfads(ebitda, tax_unlev, d_wc, maint)

    # --- Financing loop ---------------------------------------------------------------------
    refi_idx = c + (a.refi_year - 1) * 4 if (a.refinance and fixed_debt is None) else None
    post_close = fixed_debt is not None
    rate_orig = dm.rate_schedule(a, tl, post_close=post_close)
    rate_q = dm.rate_schedule(a, tl, refi_idx, post_close=post_close)
    start, end = dm.window(tl, c, a.debt_tenor_years)

    debt = 0.6 * spend.sum() if fixed_debt is None else fixed_debt.amount
    dsra_init, interest_ops = 0.0, np.zeros(tl.n)
    capacity, refi = np.nan, dict(done=False, proceeds=np.zeros(tl.n), draw=np.zeros(tl.n))
    for it in range(1, max_iter + 1):
        f = construction.fund_construction(a, tl, spend, debt, dsra_init, rate_q, wc_initial)
        dep = depreciation(a, tl, f["uses_total"] - dsra_init - wc_initial)
        taxable, tax_paid = tax(a, tl, ebitda, interest_ops, dep)
        cf = calc_cfads(ebitda, tax_paid, d_wc_cfads, maint)

        if fixed_debt is None:
            new_debt, capacity, ds_target = dm.sculpt(cf, rate_orig, start, end, a.target_dscr,
                                                     cap=a.max_gearing * f["uses_total"])
            sch = dm.schedule(tl, rate_q, f["debt_draw"], ds_target=ds_target)
            refi = dict(done=False, proceeds=np.zeros(tl.n), draw=np.zeros(tl.n))
            if refi_idx is not None and refi_idx < end:
                bal = sch["opening"][refi_idx]
                r_start, r_end = dm.window(tl, refi_idx, a.refi_tenor_years)
                new_amt, _, ds_refi = dm.sculpt(cf, rate_q, r_start, r_end, a.refi_dscr)
                net = new_amt - bal - a.refi_fee * new_amt
                if net > 0:
                    ds_target = np.where(np.arange(tl.n) >= refi_idx, ds_refi, ds_target)
                    refi["draw"][refi_idx] = new_amt - bal
                    refi["proceeds"][refi_idx] = net
                    refi.update(done=True, amount=new_amt, balance_refinanced=bal, fee=a.refi_fee * new_amt,
                                maturity_idx=r_end - 1)
                    sch = dm.schedule(tl, rate_q, f["debt_draw"], ds_target=ds_target, refi_draw=refi["draw"])
        else:
            new_debt = fixed_debt.amount
            # A late COD shifts the repayment calendar by whole years (keeps seasonal alignment);
            # any principal pushed past PPA expiry becomes a balloon in the final quarter.
            shift = int(np.ceil(max(c - fixed_debt.cod_idx, 0) / 4) * 4)
            k = np.arange(tl.n) - (fixed_debt.cod_idx + shift)
            pf = fixed_debt.principal_frac
            frac = np.where((k >= 0) & (k < len(pf)), pf[np.clip(k, 0, len(pf) - 1)], 0.0)
            frac[-1] += 1.0 - frac.sum()
            sch = dm.schedule(tl, rate_q, f["debt_draw"], principal_fixed=frac * new_debt)

        new_dsra = dsra_target(sch["debt_service"], a.dsra_quarters)[c - 1]
        new_int = np.where(tl.ops, sch["interest"], 0.0)
        delta = max(abs(new_debt - debt), abs(new_dsra - dsra_init), np.abs(new_int - interest_ops).max())
        debt, dsra_init, interest_ops = new_debt, new_dsra, new_int
        if delta < tol:
            break
    else:
        raise RuntimeError(f"Financing loop did not converge (delta={delta:.2e})")

    ds = sch["debt_service"]
    target = dsra_target(ds, a.dsra_quarters)
    wf = run_waterfall(a, tl, cf, ds, target, dsra_init, refi["proceeds"])
    maturity_end = refi.get("maturity_idx", end - 1) + 1
    dscr, llcr, plcr = dm.coverage_ratios(tl, cf, ds, sch["opening"], rate_q, maturity_end)

    equity_cf = -f["equity_contribution"] + wf["distribution"] - wf["sponsor_cure"]
    project_cf_post_tax = -spend + cfads_unlev
    project_cf_pre_tax = -spend + ebitda - d_wc - maint

    q = pd.DataFrame({
        "date": tl.dates, "year": tl.year, "phase": np.where(tl.ops, "Operations", "Construction"),
        "op_year": tl.op_year,
        "generation_gwh": gen, "tariff_usd_mwh": tariff, "revenue": revenue,
        **{f"opex_{k.lower().replace(' ', '_').replace('&', 'and')}": v for k, v in opex_lines.items()},
        "total_opex": total_opex, "ebitda": ebitda,
        "working_capital": wc_bal, "change_in_wc": d_wc_cfads, "initial_wc_funding": f["wc_funding"], "sustaining_capex": sustaining,
        "inverter_replacement": inverter, "mra_contribution": mra, "mra_balance": np.cumsum(mra - inverter),
        "maintenance_capex": maint,
        "tax_depreciation": dep, "interest_ops": interest_ops, "taxable_income": taxable, "tax_paid": tax_paid,
        "cfads": cf,
        "capex_spend": spend, "idc": f["idc"], "commitment_fee": f["commitment_fee"],
        "upfront_fee": f["upfront_fee"], "dsra_initial_funding": f["dsra_funding"],
        "debt_draw": f["debt_draw"], "equity_contribution": f["equity_contribution"],
        "rate_all_in_annual": rate_q * 4,
        "debt_opening": sch["opening"], "refi_draw": sch["refi_draw"], "debt_drawdown": sch["draw"],
        "interest": sch["interest"], "principal": sch["principal"], "debt_closing": sch["closing"],
        "debt_service": ds, "dscr": dscr, "llcr": llcr, "plcr": plcr,
        "dsra_target": target, **{k: v for k, v in wf.items()},
        "refi_proceeds": refi["proceeds"],
        "equity_cf": equity_cf, "project_cf_pre_tax": project_cf_pre_tax,
        "project_cf_post_tax": project_cf_post_tax, "cfads_unlevered": cfads_unlev,
    })

    sources, uses = construction.sources_and_uses(a, f, debt)
    total_uses = sum(uses.values())
    eq = rt.summary(equity_cf, a.cost_of_equity)
    prj = rt.summary(project_cf_post_tax, a.cost_of_equity)
    ops_ds = tl.ops & (ds > 1e-9)
    annual = annualise(q)
    ann_ops = annual[annual["debt_service"] > 1e-9]
    equity_in = f["equity_contribution"].sum() + wf["sponsor_cure"].sum()
    first_ops_year = annual.loc[annual["revenue"] > 0].index[0]

    metrics = {
        "total_uses": total_uses, "debt": debt, "equity": sources["Sponsor equity"],
        "gearing": debt / total_uses,
        "debt_to_equity": debt / sources["Sponsor equity"],
        "dscr_debt_capacity": capacity,
        "binding_constraint": ("Fixed (stress)" if fixed_debt is not None
                               else "DSCR" if capacity <= a.max_gearing * total_uses + 1e-6 else "Gearing"),
        "min_dscr": np.nanmin(dscr[ops_ds]) if ops_ds.any() else np.nan,
        "avg_dscr": np.nanmean(dscr[ops_ds]) if ops_ds.any() else np.nan,
        "min_annual_dscr": ann_ops["dscr"].min() if len(ann_ops) else np.nan,
        "avg_annual_dscr": ann_ops["dscr"].mean() if len(ann_ops) else np.nan,
        "llcr_at_cod": llcr[c] if c < tl.n else np.nan,
        "min_llcr": np.nanmin(llcr) if np.isfinite(llcr).any() else np.nan,
        "plcr_at_cod": plcr[c] if c < tl.n else np.nan,
        "dsra_initial": dsra_init,
        "avg_annual_debt_service": ann_ops["debt_service"].mean() if len(ann_ops) else 0.0,
        "total_interest_ops": sch["interest"][tl.ops].sum(),
        "final_maturity": tl.dates[np.flatnonzero(ds > 1e-9)[-1]].date() if ops_ds.any() else None,
        "debt_tenor_from_cod_years": (np.flatnonzero(ds > 1e-9)[-1] - c + 1) / 4 if ops_ds.any() else 0.0,
        "cod_date": (tl.dates[c] - pd.offsets.QuarterBegin(startingMonth=1)).date() if c < tl.n else None,
        "project_irr_pre_tax": rt.irr_annual(project_cf_pre_tax),
        "project_irr_post_tax": prj["irr"], "project_npv": prj["npv"],
        "equity_irr": eq["irr"], "equity_npv": eq["npv"], "equity_multiple": eq["multiple"],
        "equity_payback_years_from_fc": eq["payback_years"],
        "avg_cash_yield": (annual.loc[annual["revenue"] > 0, "distribution"].mean() / equity_in) if equity_in else np.nan,
        "total_distributions": wf["distribution"].sum(),
        "lockup_quarters": int(wf["lockup_active"].sum()),
        "dsra_draw_quarters": int((wf["dsra_draw"] > 1e-9).sum()),
        "sponsor_cure_total": wf["sponsor_cure"].sum(),
        "default_quarters": int(((wf["dscr_ttm"] < a.default_dscr) & (wf["dscr_ttm"] > 0) & ops_ds).sum()),
        "year1_generation_gwh": annual.loc[first_ops_year, "generation_gwh"],
        "year1_revenue": annual.loc[first_ops_year, "revenue"],
        "year1_ebitda": annual.loc[first_ops_year, "ebitda"],
        "year1_cfads": annual.loc[first_ops_year, "cfads"],
        "refinanced": refi["done"],
        "refi_proceeds": refi["proceeds"].sum(),
        "cost_per_kwac": total_uses / a.capacity_mwac * 1000,
    }
    principal_frac = sch["principal"][c:] / debt if debt else np.zeros(tl.n - c)
    return Result(a, q, annual, sources, uses, metrics, FixedDebt(debt, principal_frac, c), it,
                  extra=dict(timeline=tl, refi=refi, rate_q=rate_q, maturity_end=maturity_end))


FLOW_COLS_EXCLUDE = {"op_year", "tariff_usd_mwh", "rate_all_in_annual", "dscr", "llcr", "plcr", "dscr_ttm",
                     "lockup_active", "working_capital", "debt_opening", "debt_closing", "dsra_open", "dsra_close",
                     "lockup_open", "lockup_close", "dsra_target", "mra_balance"}


def annualise(q: pd.DataFrame) -> pd.DataFrame:
    flows = [c for c in q.columns if c not in FLOW_COLS_EXCLUDE | {"date", "year", "phase"}]
    g = q.groupby("year")
    ann = g[flows].sum()
    ann["debt_opening"] = g["debt_opening"].first() - g["refi_draw"].first()   # = prior year closing
    for col in ["debt_closing", "dsra_close", "lockup_close", "working_capital", "dsra_target", "mra_balance"]:
        ann[col] = g[col].last()
    with np.errstate(divide="ignore", invalid="ignore"):   # realised average tariff
        ann["tariff_usd_mwh"] = np.where(ann["generation_gwh"] > 0, ann["revenue"] / ann["generation_gwh"] * 1000, 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        ann["dscr"] = np.where(ann["debt_service"] > 1e-9, ann["cfads"] / ann["debt_service"], np.nan)
    ann["llcr"] = g["llcr"].first()
    ann["plcr"] = g["plcr"].first()
    return ann
