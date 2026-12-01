"""Financing structure comparison: alternative senior-debt packages, all-equity and refinancing."""
import pandas as pd

from .assumptions import BASE
from .model import run_model

STRUCTURES = {
    "A. Base: sculpted 1.20x / 23y / 80% cap": {},
    "B. Conservative: 1.30x / 20y / 75% cap": dict(target_dscr=1.30, debt_tenor_years=20, max_gearing=0.75),
    "C. Aggressive: 1.15x / 24y / 85% cap": dict(target_dscr=1.15, debt_tenor_years=24, max_gearing=0.85),
    "D. Base + refinancing in op-year 5": dict(refinance=True),
    "E. All sponsor equity (no debt)": dict(max_gearing=0.0),
    "F. Base with back-ended equity (debt first)": dict(equity_funding="backended"),
}


def compare_structures(base=BASE, structures=STRUCTURES):
    rows = []
    for name, ov in structures.items():
        m = run_model(base.with_(**ov)).metrics
        rows.append(dict(structure=name, debt=m["debt"], equity=m["equity"], gearing=m["gearing"],
                         binding=m["binding_constraint"], min_dscr=m["min_dscr"], llcr_at_cod=m["llcr_at_cod"],
                         tenor=m["debt_tenor_from_cod_years"], equity_irr=m["equity_irr"],
                         equity_multiple=m["equity_multiple"], equity_npv=m["equity_npv"],
                         payback=m["equity_payback_years_from_fc"], refi_proceeds=m["refi_proceeds"]))
    return pd.DataFrame(rows).set_index("structure")
