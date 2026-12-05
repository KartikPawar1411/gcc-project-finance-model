"""Return metrics on quarterly cash flows (annualised by compounding)."""
import numpy as np


def npv(rate_q, cfs):
    return float(np.sum(np.asarray(cfs) / (1 + rate_q) ** np.arange(len(cfs))))


def irr_quarterly(cfs):
    """Periodic IRR by bisection on NPV; NaN if cash flows do not change sign or no root in range."""
    cfs = np.asarray(cfs, float)
    if not (np.any(cfs < 0) and np.any(cfs > 0)):
        return np.nan
    lo, hi = -0.9, 0.5
    f_lo, f_hi = npv(lo, cfs), npv(hi, cfs)
    if f_lo * f_hi > 0:
        return np.nan
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid, cfs)
        if f_lo * f_mid <= 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def irr_annual(cfs):
    r = irr_quarterly(cfs)
    return (1 + r) ** 4 - 1 if not np.isnan(r) else np.nan


def payback_years(cfs):
    """Years from first cash flow until cumulative cash flow turns non-negative (quarter granularity)."""
    cum = np.cumsum(cfs)
    neg = np.flatnonzero(cum < 0)      # leading zero quarters (e.g. back-ended equity) are not a payback
    if not len(neg):
        return 0.0
    hit = np.flatnonzero((cum >= 0) & (np.arange(len(cfs)) > neg[0]))
    return (hit[0] + 1) / 4 if len(hit) else np.nan


def summary(cfs, discount_annual):
    cfs = np.asarray(cfs, float)
    inflow, outflow = cfs[cfs > 0].sum(), -cfs[cfs < 0].sum()
    return {
        "irr": irr_annual(cfs),
        "npv": npv((1 + discount_annual) ** 0.25 - 1, cfs),
        "multiple": inflow / outflow if outflow else np.nan,
        "payback_years": payback_years(cfs),
    }
