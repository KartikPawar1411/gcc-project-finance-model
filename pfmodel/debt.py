"""Senior debt: interest rates, sculpted sizing, repayment schedule, refinancing and coverage ratios."""
import numpy as np


def rate_schedule(a, tl, refi_idx=None, post_close=False):
    """Quarterly all-in rate = (swapped base + shock + margin + weighted tranche adjustment) x year fraction.

    Pre-close (debt re-sized) the whole shock moves the swap rate; post-close (base debt held)
    only the unhedged share of debt reprices."""
    margin = np.full(tl.n, a.margin_construction)
    for t in np.flatnonzero(tl.ops):
        margin[t] = next(m for to_yr, m in a.margin_steps if tl.op_year[t] <= to_yr)
    if refi_idx is not None:
        margin[refi_idx:] -= a.refi_margin_reduction
    shock = a.rate_shock * (1 - a.hedge_ratio) if post_close else a.rate_shock
    return (a.base_rate + shock + margin + tranche_margin_adj(a)) * tl.yf


def tranche_margin_adj(a):
    return sum(share * adj for _, share, adj in a.tranches)


def tranche_split(a, tl, rate_q, sch):
    """Pari passu tranches drawn and repaid pro-rata; each pays its own margin adjustment."""
    out, wadj = {}, tranche_margin_adj(a)
    for name, share, adj in a.tranches:
        slug = name.split()[0].lower()
        out[f"interest_{slug}"] = share * sch["opening"] * (rate_q + (adj - wadj) * tl.yf)
        out[f"debt_closing_{slug}"] = share * sch["closing"]
    return out


def window(tl, start, tenor_years):
    """Repayment quarters [start, end) - never beyond PPA expiry."""
    return start, min(start + int(round(tenor_years * 4)), tl.ppa_end)


def discount_factors(rate_q, start, end):
    df = np.zeros(len(rate_q))
    df[start:end] = np.cumprod(1 / (1 + rate_q[start:end]))
    return df


def sculpt(cfads, rate_q, start, end, dscr, cap=None):
    """Debt service = CFADS / DSCR in every repayment quarter; debt = PV of that debt service.

    If `cap` (e.g. gearing limit) binds, debt service is scaled down uniformly, so every
    period's DSCR rises above target by the same factor. Returns (debt, capacity, ds).
    """
    ds = np.zeros(len(cfads))
    ds[start:end] = np.maximum(cfads[start:end], 0) / dscr
    capacity = float((ds * discount_factors(rate_q, start, end)).sum())
    debt = capacity if cap is None else min(capacity, cap)
    if capacity > 0:
        ds *= debt / capacity
    return debt, capacity, ds


def schedule(tl, rate_q, draws, ds_target=None, principal_fixed=None, refi_draw=None):
    """Debt corkscrew. Construction interest is capitalised through draws (it is a funded use);
    operating interest is paid from CFADS. Either a debt-service target (sculpted) or a fixed
    principal profile (stress cases with base-case debt) drives repayment."""
    n = tl.n
    refi_draw = np.zeros(n) if refi_draw is None else refi_draw
    opening, interest, principal, closing = (np.zeros(n) for _ in range(4))
    bal = 0.0
    for t in range(n):
        bal += refi_draw[t]
        opening[t] = bal
        interest[t] = bal * rate_q[t]
        if t < tl.cod_idx:
            bal += draws[t]
        else:
            principal[t] = (ds_target[t] - interest[t]) if principal_fixed is None else principal_fixed[t]
            bal -= principal[t]
        closing[t] = bal
    ds = np.where(tl.ops, interest + principal, 0.0)
    return dict(opening=opening, draw=np.where(tl.ops, 0.0, draws), refi_draw=refi_draw,
                interest=interest, principal=principal, closing=closing, debt_service=ds)


def coverage_ratios(tl, cfads, ds, opening, rate_q, maturity_end):
    """DSCR per quarter; LLCR (PV of CFADS to maturity / debt); PLCR (PV of CFADS to PPA end / debt)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        dscr = np.where(ds > 1e-9, cfads / ds, np.nan)
    pv_loan, pv_proj = np.zeros(tl.n + 1), np.zeros(tl.n + 1)
    for t in range(tl.n - 1, -1, -1):
        c = cfads[t] if tl.ops[t] else 0.0
        pv_proj[t] = (c + pv_proj[t + 1]) / (1 + rate_q[t])
        pv_loan[t] = ((c if t < maturity_end else 0.0) + pv_loan[t + 1]) / (1 + rate_q[t])
    live = tl.ops & (opening > 1e-6)
    with np.errstate(divide="ignore", invalid="ignore"):
        llcr = np.where(live, pv_loan[:-1] / opening, np.nan)
        plcr = np.where(live, pv_proj[:-1] / opening, np.nan)
    return dscr, llcr, plcr
