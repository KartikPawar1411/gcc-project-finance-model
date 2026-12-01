"""Operating cash-flow waterfall.

  CFADS
  - senior interest and principal
  = cash after debt service
  shortfall -> drawn from (1) lock-up account, (2) DSRA, (3) sponsor cure (equity injection)
  surplus   -> (1) DSRA top-up to target, (2) lock-up test on trailing-12m DSCR, (3) distributions
  At PPA expiry all reserve balances are released to equity.
"""
import numpy as np


def run_waterfall(a, tl, cfads, ds, target, dsra_initial, refi_proceeds):
    n = tl.n
    cols = {k: np.zeros(n) for k in ["cash_after_ds", "dsra_open", "dsra_fund", "dsra_topup", "dsra_release",
                                     "dsra_draw", "dsra_close", "lockup_open", "lockup_in", "lockup_out",
                                     "lockup_close", "sponsor_cure", "distribution", "lockup_active", "dscr_ttm"]}
    dsra, lock = 0.0, 0.0
    for t in range(n):
        cols["dsra_open"][t], cols["lockup_open"][t] = dsra, lock
        if t == tl.cod_idx - 1:
            cols["dsra_fund"][t] = dsra_initial
            dsra += dsra_initial
        if not tl.ops[t]:
            cols["dsra_close"][t], cols["lockup_close"][t] = dsra, lock
            continue
        cash = cfads[t] - ds[t]
        cols["cash_after_ds"][t] = cash
        if cash < 0:
            use = min(lock, -cash); lock -= use; cols["lockup_out"][t] += use; cash += use
            use = min(dsra, -cash); dsra -= use; cols["dsra_draw"][t] = use; cash += use
            cols["sponsor_cure"][t] = -cash; cash = 0.0
        topup = min(cash, max(target[t] - dsra, 0.0)); dsra += topup; cash -= topup
        cols["dsra_topup"][t] = topup
        release = max(dsra - target[t], 0.0); dsra -= release; cash += release
        cols["dsra_release"][t] = release

        lo = max(tl.cod_idx, t - 3)
        d = ds[lo:t + 1].sum()
        ttm = cfads[lo:t + 1].sum() / d if d > 1e-9 else np.nan
        cols["dscr_ttm"][t] = ttm
        locked = (not np.isnan(ttm)) and ttm < a.lockup_dscr and t < n - 1
        cols["lockup_active"][t] = float(locked)
        if locked:
            lock += cash; cols["lockup_in"][t] = cash; cash = 0.0
        else:
            cash += lock; cols["lockup_out"][t] += lock; lock = 0.0
        if t == n - 1:                                   # PPA expiry: release everything
            cash += dsra; cols["dsra_release"][t] += dsra; dsra = 0.0
        cols["distribution"][t] = cash + refi_proceeds[t]
        cols["dsra_close"][t], cols["lockup_close"][t] = dsra, lock
    return cols
