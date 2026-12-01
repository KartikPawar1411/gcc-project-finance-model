"""Quarterly timeline from financial close to PPA expiry (fixed length across scenarios)."""
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Timeline:
    dates: pd.DatetimeIndex   # quarter-end dates
    n: int
    cod_idx: int              # index of first operating quarter (actual COD)
    build_q: int              # quarters of capex spend
    ops: np.ndarray           # bool mask of operating quarters
    op_year: np.ndarray       # operating year 1, 2, ... (0 before COD)
    year: np.ndarray          # calendar year
    cal_q: np.ndarray         # calendar quarter 1-4


def build_timeline(a) -> Timeline:
    n = a.construction_quarters + a.ppa_term_years * 4    # PPA ends at scheduled COD + term
    dates = pd.date_range(start=pd.Timestamp(a.financial_close), periods=n, freq="QE")
    build_q = a.construction_quarters + a.construction_delay_q
    cod_idx = build_q + a.cod_delay_q
    idx = np.arange(n)
    ops = idx >= cod_idx
    op_year = np.where(ops, (idx - cod_idx) // 4 + 1, 0)
    return Timeline(dates, n, cod_idx, build_q, ops, op_year,
                    dates.year.to_numpy(), dates.quarter.to_numpy())
