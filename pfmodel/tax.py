"""Book and tax depreciation, KSA corporate income tax (foreign share) and zakat (Saudi share).

* CIT taxable income = EBITDA - maintenance expense - tax depreciation - interest. It is computed per
  calendar year, so the 25% loss-utilisation cap applies correctly. Tax depreciation is declining
  balance on one asset pool (KSA group method) or straight-line.
* Zakat base (simplified) = book net profit + opening net current assets (reserves + working capital).
  For an SPV, equity + long-term debt - fixed assets equals net current assets. The base is floored at
  the year's net profit (the regulatory minimum) and at zero.
* With a payment lag, the year's liability is paid in Q2 of the next year (filing ~120 days after year-end)
  and carried as tax payable in between. The final year's liability is paid in the last model quarter.
"""
import numpy as np


def book_depreciation(tl, cost):
    """Straight-line over the operating life to the end of the model; the asset is fully written off."""
    n_ops = tl.ops.sum()
    return np.where(tl.ops, cost / n_ops, 0.0) if n_ops else np.zeros(tl.n)


def tax_depreciation(a, tl, cost):
    if a.tax_depreciation_method == "straight":
        life_q = a.tax_depreciation_years * 4
        k = np.arange(tl.n) - tl.cod_idx
        return np.where((k >= 0) & (k < life_q), cost / life_q, 0.0)
    dep, pool = np.zeros(tl.n), 0.0
    years = np.unique(tl.year[tl.ops])
    for i, y in enumerate(years):
        m = (tl.year == y) & tl.ops
        pool += cost / 2 if i < 2 else 0.0       # KSA: half of additions enter the pool in year 1, half in year 2
        # the residual pool is written off on retirement at expiry
        d = pool if i == len(years) - 1 else pool * a.tax_depreciation_rate
        dep[m] = d / m.sum()
        pool -= d
    return dep


def tax(a, tl, ebitda, interest, cost, maint_exp, reserves):
    """Returns a dict of quarterly arrays. `reserves` = closing net current assets (WC + DSRA + MRA)."""
    dep_tax = tax_depreciation(a, tl, cost)
    dep_book = book_depreciation(tl, cost)
    taxable = ebitda - maint_exp - dep_tax - interest
    profit = ebitda - maint_exp - dep_book - interest
    cit, zakat, zbase, accrued, paid = (np.zeros(tl.n) for _ in range(5))
    losses = 0.0
    year_idx = {y: np.flatnonzero(tl.year == y) for y in np.unique(tl.year)}
    for y, idx in year_idx.items():
        ops = idx[tl.ops[idx]]
        if not len(ops):
            continue
        ti = taxable[idx].sum()
        if ti > 0:
            used = min(losses, a.loss_utilisation_cap * ti)
            losses -= used
            cit_y = (ti - used) * a.foreign_ownership * a.cit_rate
        else:
            losses -= ti
            cit_y = 0.0
        npy = profit[idx].sum()
        opening = reserves[idx[0] - 1] if idx[0] > 0 else 0.0
        base = max(npy + opening, npy, 0.0)
        zak_y = base * (1 - a.foreign_ownership) * a.zakat_rate
        cit[ops], zakat[ops], zbase[ops] = cit_y / len(ops), zak_y / len(ops), base
        accrued[ops] = (cit_y + zak_y) / len(ops)
        if a.tax_payment_lag:
            nxt = year_idx.get(y + 1)
            paid[min(nxt[1], tl.n - 1) if nxt is not None and len(nxt) > 1 else tl.n - 1] += cit_y + zak_y
    if not a.tax_payment_lag:
        paid = accrued.copy()
    return dict(taxable_income=taxable, profit_before_tax=profit, tax_depreciation=dep_tax, book_depreciation=dep_book,
                cit=cit, zakat=zakat, zakat_base=zbase, tax_accrued=accrued, tax_paid=paid,
                tax_payable=np.cumsum(accrued - paid))
