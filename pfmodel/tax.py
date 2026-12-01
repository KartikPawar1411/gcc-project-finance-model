"""Tax depreciation, KSA corporate income tax (foreign share) and zakat (Saudi share).

Tax is computed per calendar year so the 25% loss-utilisation cap applies correctly, then
paid evenly across that year's operating quarters (simplification of advance payments).
"""
import numpy as np


def depreciation(a, tl, base):
    life_q = a.tax_depreciation_years * 4
    k = np.arange(tl.n) - tl.cod_idx
    return np.where((k >= 0) & (k < life_q), base / life_q, 0.0)


def tax(a, tl, ebitda, interest, dep):
    taxable_q = ebitda - dep - interest
    rate = a.foreign_ownership * a.cit_rate + (1 - a.foreign_ownership) * a.zakat_rate
    paid = np.zeros(tl.n)
    losses = 0.0
    for y in np.unique(tl.year):
        m = tl.year == y
        ti = taxable_q[m].sum()
        if ti <= 0:
            losses += -ti
            continue
        used = min(losses, a.loss_utilisation_cap * ti)
        losses -= used
        n_ops = (m & tl.ops).sum()
        if n_ops:
            paid[m & tl.ops] = (ti - used) * rate / n_ops
    return taxable_q, paid
