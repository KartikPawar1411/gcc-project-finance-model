"""Debt service reserve account target (forward-looking N quarters of debt service)."""
import numpy as np


def dsra_target(ds, n_quarters):
    """Target at the END of quarter t = debt service due in quarters t+1 .. t+n."""
    padded = np.concatenate([ds, np.zeros(n_quarters)])
    return np.array([padded[t + 1:t + 1 + n_quarters].sum() for t in range(len(ds))])
