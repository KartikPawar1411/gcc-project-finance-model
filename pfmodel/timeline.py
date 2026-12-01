"""Quarterly timeline from financial close to PPA expiry plus any merchant tail (fixed length across scenarios)."""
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
    ppa_end: int              # first quarter after PPA expiry (= n without a merchant tail)
    yf: np.ndarray            # interest year fraction per quarter (day count)


def build_timeline(a) -> Timeline:
    ppa_end = a.construction_quarters + a.ppa_term_years * 4    # PPA ends at scheduled COD + term
    n = ppa_end + a.merchant_tail_years * 4
    dates = pd.date_range(start=pd.Timestamp(a.financial_close), periods=n, freq="QE")
    build_q = a.construction_quarters + a.construction_delay_q
    cod_idx = build_q + a.cod_delay_q
    idx = np.arange(n)
    ops = idx >= cod_idx
    op_year = np.where(ops, (idx - cod_idx) // 4 + 1, 0)
    if a.day_count == "act/360":
        days = np.diff(dates.insert(0, pd.Timestamp(a.financial_close) - pd.Timedelta(days=1))).astype("timedelta64[D]")
        yf = days.astype(float) / 360
    else:
        yf = np.full(n, 0.25)
    return Timeline(dates, n, cod_idx, build_q, ops, op_year,
                    dates.year.to_numpy(), dates.quarter.to_numpy(), ppa_end, yf)
