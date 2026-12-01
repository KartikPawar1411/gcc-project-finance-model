"""Runs the full analysis set once so every deliverable reports the same numbers."""
from ..assumptions import BASE
from ..checks import run_checks
from ..financing import compare_structures
from ..model import run_model
from ..scenarios import scenario_table, tornado
from ..sensitivity import debt_sizing_engine, most_sensitive_inputs, solve_for, standard_tables


def build_analysis(a=BASE):
    r = run_model(a)
    return dict(
        result=r,
        checks=run_checks(r),
        scenarios=scenario_table(base=a),
        tornado=tornado(a),
        elasticity=most_sensitive_inputs(a),
        sens=standard_tables(a),
        sizing=debt_sizing_engine(base=a),
        sizing_uncapped=debt_sizing_engine(max_gearing=1.0, base=a),
        structures=compare_structures(a),
        levers={k: run_model(a.with_(**ov)).metrics for k, ov in {
            "merchant_tail": dict(merchant_tail_years=5),
            "straight_line_tax": dict(tax_depreciation_method="straight")}.items()},
        breakevens={
            "Tariff for equity IRR = cost of equity (USD/MWh)": solve_for("tariff_usd_mwh", a.cost_of_equity, base=a),
            "Tariff for equity IRR = 10% (USD/MWh)": solve_for("tariff_usd_mwh", 0.10, base=a),
            "Capex overrun for equity IRR = 0%": solve_for("capex_overrun", 0.0, lo=0.0, hi=1.0, base=a),
            "Generation factor for min DSCR = 1.00x (base debt)": solve_for(
                "generation_factor", 1.0, "min_dscr", 0.5, 1.0, base=a, fixed=True),
            "Opex factor for min DSCR = 1.00x (base debt)": solve_for(
                "opex_factor", 1.0, "min_dscr", 1.0, 3.0, base=a, fixed=True),
            "Tariff for min DSCR = 1.00x (base debt, USD/MWh)": solve_for(
                "tariff_usd_mwh", 1.0, "min_dscr", a.tariff_usd_mwh * 0.5, a.tariff_usd_mwh, base=a, fixed=True),
        },
    )
