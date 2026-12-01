"""Two-variable sensitivity tables and the debt-sizing comparison engine."""
import numpy as np
import pandas as pd

from .assumptions import BASE
from .model import run_model


def grid(x_field, x_vals, y_field, y_vals, metric, base=BASE, fixed_debt=False, x_fmt=None, y_fmt=None):
    """Rows = y values, columns = x values. fixed_debt=True holds the base debt package."""
    fd = run_model(base).fixed_debt if fixed_debt else None
    data = [[run_model(base.with_(**{x_field: x, y_field: y}), fixed_debt=fd).metrics[metric] for x in x_vals]
            for y in y_vals]
    return pd.DataFrame(data, index=[y_fmt(v) if y_fmt else v for v in y_vals],
                        columns=[x_fmt(v) if x_fmt else v for v in x_vals])


def standard_tables(base=BASE):
    pct = lambda v: f"{v:+.0%}"
    t = {}
    t["Equity IRR: tariff (USD/MWh) vs capex overrun"] = grid(
        "tariff_usd_mwh", [13.0, 13.5, 14.0, 14.5, 15.0, 15.5], "capex_overrun", [-0.10, -0.05, 0.0, 0.05, 0.10, 0.15],
        "equity_irr", base, y_fmt=pct)
    gen_vals, opex_vals = [0.90, 0.95, 1.0, 1.03], [0.9, 1.0, 1.1, 1.2, 1.3]
    t["Min DSCR (base debt held): generation vs opex"] = grid(
        "opex_factor", opex_vals, "generation_factor", gen_vals, "min_dscr", base, fixed_debt=True,
        x_fmt=lambda v: f"opex x{v:.2f}", y_fmt=lambda v: f"gen x{v:.2f}")
    t["Equity IRR (base debt held): generation vs opex"] = grid(
        "opex_factor", opex_vals, "generation_factor", gen_vals, "equity_irr", base, fixed_debt=True,
        x_fmt=lambda v: f"opex x{v:.2f}", y_fmt=lambda v: f"gen x{v:.2f}")
    t["DSCR-based debt capacity (USD m): rate shock vs tenor"] = grid(
        "debt_tenor_years", [18, 20, 22, 23, 24], "rate_shock", [-0.01, -0.005, 0.0, 0.01, 0.02],
        "dscr_debt_capacity", base, x_fmt=lambda v: f"{v}y", y_fmt=lambda v: f"{v * 1e4:+.0f}bp")
    t["Equity IRR: target DSCR vs tenor"] = grid(
        "debt_tenor_years", [18, 20, 22, 23, 24], "target_dscr", [1.15, 1.20, 1.25, 1.30, 1.35, 1.40, 1.50],
        "equity_irr", base, x_fmt=lambda v: f"{v}y", y_fmt=lambda v: f"{v:.2f}x")
    return t


def debt_sizing_engine(dscrs=(1.15, 1.20, 1.25, 1.30, 1.35, 1.40), tenors=(18, 20, 22, 23, 24),
                       max_gearing=None, base=BASE):
    """Long table comparing every target-DSCR / tenor combination."""
    rows = []
    for d in dscrs:
        for t in tenors:
            kw = dict(target_dscr=d, debt_tenor_years=t)
            if max_gearing is not None:
                kw["max_gearing"] = max_gearing
            m = run_model(base.with_(**kw)).metrics
            rows.append(dict(target_dscr=d, tenor_years=t, debt=m["debt"], dscr_capacity=m["dscr_debt_capacity"],
                             gearing=m["gearing"], binding=m["binding_constraint"], min_dscr=m["min_dscr"],
                             llcr_at_cod=m["llcr_at_cod"], avg_debt_service=m["avg_annual_debt_service"],
                             equity=m["equity"], equity_irr=m["equity_irr"]))
    return pd.DataFrame(rows)


def most_sensitive_inputs(base=BASE, shock=0.10):
    """+/-10% one-at-a-time elasticity of equity IRR (resized debt) for headline inputs."""
    fields = ["tariff_usd_mwh", "specific_yield_kwh_kwp", "epc_usd_m", "om_usd_per_kwac", "base_rate", "availability"]
    b = run_model(base).metrics["equity_irr"]
    rows = []
    for f in fields:
        v = getattr(base, f)
        lo = run_model(base.with_(**{f: v * (1 - shock)})).metrics["equity_irr"]
        hi = run_model(base.with_(**{f: min(v * (1 + shock), 1.0) if f == "availability" else v * (1 + shock)})).metrics["equity_irr"]
        rows.append(dict(input=f, low=lo - b, high=hi - b, swing=abs(hi - lo)))
    return pd.DataFrame(rows).sort_values("swing", ascending=False)


def solve_for(field_name, target, metric="equity_irr", lo=None, hi=None, base=BASE, tol=1e-6, fixed=False):
    """Bisection: value of `field_name` that delivers `target` for `metric` (e.g. break-even tariff).
    fixed=True holds the base-case debt package (lender break-even view)."""
    fd = run_model(base).fixed_debt if fixed else None
    v0 = getattr(base, field_name)
    lo, hi = (lo if lo is not None else v0 * 0.5), (hi if hi is not None else v0 * 1.5)
    f = lambda v: run_model(base.with_(**{field_name: v}), fixed_debt=fd).metrics[metric] - target
    f_lo, f_hi = f(lo), f(hi)
    if np.isnan(f_lo) or np.isnan(f_hi) or f_lo * f_hi > 0:
        return np.nan
    for _ in range(60):
        mid = (lo + hi) / 2
        f_mid = f(mid)
        if f_lo * f_mid <= 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
        if hi - lo < tol:
            break
    return (lo + hi) / 2
