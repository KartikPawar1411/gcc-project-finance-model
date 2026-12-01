"""Scenario engine: combined cases and single-factor downside stresses.

Every case is run two ways:
  * re-sized   - debt re-sculpted to the stressed CFADS (what lenders would offer pre-close);
  * fixed debt - base-case debt package held, stress hits after close (lender downside view).
"""
import pandas as pd

from .assumptions import BASE
from .model import run_model

CASES = {
    "Base": {},
    "Upside": dict(generation_factor=1.03, opex_factor=0.95, capex_overrun=-0.03, rate_shock=-0.0050),
    "Downside": dict(capex_overrun=0.10, construction_delay_q=2, generation_factor=0.95, opex_factor=1.10,
                     rate_shock=0.0100, degradation=0.006),
    "Severe downside": dict(capex_overrun=0.20, construction_delay_q=4, cod_delay_q=2, generation_factor=0.90,
                            opex_factor=1.20, rate_shock=0.0200, degradation=0.008, availability=0.97),
}

STRESSES = {
    "Construction cost overrun +15%": dict(capex_overrun=0.15),
    "Construction delay +2 quarters (EPC LDs paid)": dict(construction_delay_q=2),
    "Lower generation -7% (P90-type)": dict(generation_factor=0.93),
    "Higher opex +20%": dict(opex_factor=1.20),
    "Lower PPA tariff -10% (bid stage)": dict(tariff_factor=0.90),
    "Higher interest rates +150 bp": dict(rate_shock=0.0150),
    "Higher degradation 0.8%/yr": dict(degradation=0.008),
    "Lower availability 97%": dict(availability=0.97),
    "Delayed COD (grid) +2 quarters": dict(cod_delay_q=2),
    "Grid curtailment 5%, no deemed energy": dict(curtailment_pct=0.05, deemed_energy_share=0.0),
}

KEYS = ["total_uses", "debt", "dscr_debt_capacity", "gearing", "year1_cfads", "min_dscr", "avg_dscr",
        "llcr_at_cod", "min_llcr", "equity_irr", "project_irr_post_tax", "equity_multiple",
        "lockup_quarters", "dsra_draw_quarters", "sponsor_cure_total", "default_quarters"]


def run_case(overrides, base=BASE, base_result=None):
    a = base.with_(**overrides)
    resized = run_model(a)
    fixed = run_model(a, fixed_debt=(base_result or run_model(base)).fixed_debt)
    return resized, fixed


def scenario_table(cases=None, base=BASE):
    cases = cases or {**CASES, **STRESSES}
    base_r = run_model(base)
    rows = []
    for name, ov in cases.items():
        resized, fixed = run_case(ov, base, base_r)
        row = {"scenario": name, "group": "Case" if name in CASES else "Single-factor stress"}
        row.update({f"resized_{k}": resized.metrics[k] for k in KEYS})
        row.update({f"fixed_{k}": fixed.metrics[k] for k in KEYS})
        # debt repayment capacity: PV of stressed CFADS over base tenor at 1.0x vs debt outstanding
        row["fixed_repayment_capacity_x"] = fixed.metrics["llcr_at_cod"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("scenario")


def tornado(base=BASE):
    """Rank single-factor stresses by equity-IRR and min-DSCR impact with base debt held fixed."""
    df = scenario_table(STRESSES, base)
    b = run_model(base).metrics
    out = pd.DataFrame({
        "delta_equity_irr": df["fixed_equity_irr"] - b["equity_irr"],
        "delta_min_dscr": df["fixed_min_dscr"] - b["min_dscr"],
        "min_dscr": df["fixed_min_dscr"],
        "equity_irr": df["fixed_equity_irr"],
        "delta_debt_capacity": df["resized_dscr_debt_capacity"] - b["dscr_debt_capacity"],
    })
    return out.sort_values("delta_equity_irr")
