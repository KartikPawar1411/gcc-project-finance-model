"""Operating expenditure, maintenance capex and working capital."""
import numpy as np


def inflation_index(a, tl):
    return (1 + a.opex_inflation) ** (tl.year - a.financial_close.year)


def opex(a, tl):
    infl = inflation_index(a, tl) * a.opex_factor * tl.ops / 4
    return {
        "O&M": a.om_usd_per_kwac * a.capacity_mwac / 1000 * infl,
        "Insurance": a.insurance_pct_epc * a.epc_usd_m * infl,
        "Land lease": a.land_lease_usd_m * infl,
        "SPV admin": a.spv_admin_usd_m * infl,
    }


def maintenance_capex(a, tl):
    """Returns (sustaining capex, inverter replacement spend, MRA contribution).

    Inverter replacement is pre-funded by a maintenance reserve account: its nominal cost is
    accrued evenly over the operating quarters before the first replacement year, so CFADS
    carries a smooth charge instead of a spike (which would force negative principal in a
    sculpted profile)."""
    infl = inflation_index(a, tl) * tl.ops
    sustaining = a.sustaining_capex_usd_per_kwac * a.capacity_mwac / 1000 / 4 * infl
    yrs = a.inverter_replacement_years
    inverter = np.zeros(tl.n)
    for y in yrs:
        inverter += np.where(tl.op_year == y, a.inverter_replacement_usd_m / len(yrs) / 4 * infl, 0.0)
    accrual = tl.ops & (tl.op_year < min(yrs))
    mra = np.where(accrual, inverter.sum() / accrual.sum(), 0.0) if accrual.any() else inverter.copy()
    return sustaining, inverter, mra


def working_capital(a, tl, revenue, total_opex):
    """Receivables less payables; balances unwind in the final quarter (collected at PPA expiry)."""
    bal = revenue * a.receivable_days / 91.25 - total_opex * a.payable_days / 91.25
    bal[-1] = 0.0
    return bal, np.diff(bal, prepend=0.0)
