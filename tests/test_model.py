import re
import numpy as np
import pandas as pd
import pytest

from pfmodel.assumptions import BASE, SOURCES, ASSUMPTION_REGISTER
from pfmodel.checks import run_checks
from pfmodel.financing import STRUCTURES
from pfmodel.model import run_model
from pfmodel.returns import irr_annual, irr_quarterly, npv, payback_years
from pfmodel.scenarios import CASES, STRESSES, run_case


@pytest.fixture(scope="module")
def base():
    return run_model(BASE)


# ---------- returns maths (independent known answers) -------------------------------------
def test_irr_simple_known_answer():
    assert irr_quarterly([-100, 110]) == pytest.approx(0.10, abs=1e-12)
    assert irr_annual([-100, 0, 0, 0, 110]) == pytest.approx(0.10, abs=1e-12)


def test_irr_annuity_matches_closed_form():
    r = 0.02
    pmt = 100 * r / (1 - (1 + r) ** -40)
    assert irr_quarterly([-100] + [pmt] * 40) == pytest.approx(r, abs=1e-10)


def test_irr_no_sign_change_is_nan():
    assert np.isnan(irr_quarterly([10, 20])) and np.isnan(irr_quarterly([-10, -20]))


def test_npv_and_payback():
    assert npv(0.0, [-100, 60, 60]) == pytest.approx(20)
    assert payback_years([-100, 50, 50, 50]) == pytest.approx(0.75)


# ---------- base case integrity ------------------------------------------------------------
def test_base_all_checks_pass(base):
    failed = [c for c in run_checks(base) if not c["passed"]]
    assert not failed, failed


def test_sources_equal_uses(base):
    assert sum(base.sources.values()) == pytest.approx(sum(base.uses.values()), abs=1e-6)


def test_year1_generation_independent(base):
    a = BASE
    expected = a.capacity_mwac * a.dc_ac_ratio * a.specific_yield_kwh_kwp / 1000 * a.availability
    assert base.metrics["year1_generation_gwh"] == pytest.approx(expected)
    assert base.metrics["year1_revenue"] == pytest.approx(expected * a.tariff_usd_mwh / 1000)


def test_debt_equals_pv_of_debt_service(base):
    q = base.q
    ops = q["phase"].eq("Operations").to_numpy()
    r = q["rate_all_in_annual"].to_numpy()[ops] / 4
    df = np.cumprod(1 / (1 + r))
    pv = (q["debt_service"].to_numpy()[ops] * df).sum()
    assert pv == pytest.approx(base.metrics["debt"], rel=1e-9)


def test_gearing_cap_binds_and_dscr_flat(base):
    m = base.metrics
    assert m["binding_constraint"] == "Gearing"
    assert m["gearing"] == pytest.approx(BASE.max_gearing)
    assert m["min_dscr"] == pytest.approx(m["avg_dscr"], abs=1e-9)
    assert m["min_dscr"] > BASE.target_dscr


def test_uncapped_sculpting_hits_target_and_llcr_equals_dscr():
    m = run_model(BASE.with_(max_gearing=1.0)).metrics
    assert m["binding_constraint"] == "DSCR"
    assert m["min_dscr"] == pytest.approx(BASE.target_dscr, abs=1e-9)
    assert m["avg_dscr"] == pytest.approx(BASE.target_dscr, abs=1e-9)
    assert m["llcr_at_cod"] == pytest.approx(BASE.target_dscr, abs=1e-6)


def test_debt_repaid_at_maturity_and_tail(base):
    q = base.q
    assert abs(q["debt_closing"].iloc[-1]) < 1e-6
    tail = BASE.ppa_term_years - base.metrics["debt_tenor_from_cod_years"]
    assert tail == pytest.approx(2.0)


def test_dsra_target_is_next_two_quarters_ds(base):
    q = base.q
    ds = q["debt_service"].to_numpy()
    t = int(np.flatnonzero(q["phase"].eq("Operations"))[0]) + 5
    assert q["dsra_target"].iloc[t] == pytest.approx(ds[t + 1] + ds[t + 2])
    assert base.metrics["dsra_initial"] == pytest.approx(ds[t - 5] + ds[t - 4])


def test_tax_blended_rate():
    a = BASE
    r = run_model(a)
    ann = r.annual
    yr = ann[(ann["taxable_income"] > 0)].index[-1]
    rate = a.foreign_ownership * a.cit_rate + (1 - a.foreign_ownership) * a.zakat_rate
    assert ann.loc[yr, "tax_paid"] == pytest.approx(ann.loc[yr, "taxable_income"] * rate, rel=1e-9)


def test_levered_beats_unlevered(base):
    assert base.metrics["equity_irr"] > base.metrics["project_irr_post_tax"]


def test_fixed_debt_reproduces_base(base):
    again = run_model(BASE, fixed_debt=base.fixed_debt)
    for k in ["debt", "min_dscr", "equity_irr", "total_uses"]:
        assert again.metrics[k] == pytest.approx(base.metrics[k], rel=1e-7)


# ---------- scenarios & stresses -----------------------------------------------------------
ALL = {**CASES, **STRESSES, **STRUCTURES}


@pytest.mark.parametrize("name", list(ALL))
def test_checks_pass_in_every_case(name):
    resized, fixed = run_case(ALL[name])
    failed = [(c["check"], c["detail"]) for c in run_checks(resized) + run_checks(fixed) if not c["passed"]]
    assert not failed, failed


def test_stress_directions(base):
    b = base.metrics
    assert run_model(BASE.with_(tariff_factor=0.9)).metrics["equity_irr"] < b["equity_irr"]
    assert run_model(BASE.with_(capex_overrun=0.1)).metrics["equity_irr"] < b["equity_irr"]
    fd = base.fixed_debt
    assert run_model(BASE.with_(generation_factor=0.93), fixed_debt=fd).metrics["min_dscr"] < b["min_dscr"]
    assert run_model(BASE.with_(opex_factor=1.2), fixed_debt=fd).metrics["min_dscr"] < b["min_dscr"]
    assert run_model(BASE.with_(rate_shock=0.02)).metrics["dscr_debt_capacity"] < b["dscr_debt_capacity"]


def test_hedging_limits_post_close_rate_shock(base):
    fixed = run_model(BASE.with_(rate_shock=0.02), fixed_debt=base.fixed_debt).metrics
    unhedged = run_model(BASE.with_(rate_shock=0.02, hedge_ratio=0.0), fixed_debt=base.fixed_debt).metrics
    assert unhedged["min_dscr"] < fixed["min_dscr"] < base.metrics["min_dscr"]


def test_delay_loses_ppa_quarters_and_raises_idc(base):
    r = run_model(BASE.with_(cod_delay_q=2))
    assert r.q["phase"].eq("Operations").sum() == base.q["phase"].eq("Operations").sum() - 2
    assert r.uses["Interest during construction"] > base.uses["Interest during construction"]


def test_severe_downside_needs_sponsor_support(base):
    _, fixed = run_case(CASES["Severe downside"])
    assert fixed.metrics["sponsor_cure_total"] > 0
    assert fixed.metrics["lockup_quarters"] > 0
    assert fixed.metrics["min_dscr"] < 1.0


def test_refinancing_releases_cash_and_resets_dscr(base):
    r = run_model(BASE.with_(refinance=True))
    assert r.metrics["refi_proceeds"] > 0
    q = r.q
    post = q.loc[q["refi_draw"].ne(0).idxmax() + 1:]
    post = post[post["debt_service"] > 1e-9]
    assert post["dscr"].round(9).eq(round(BASE.refi_dscr, 9)).all()
    assert r.metrics["equity_irr"] > base.metrics["equity_irr"]


def test_no_debt_case():
    r = run_model(BASE.with_(max_gearing=0.0))
    assert r.metrics["debt"] == 0
    assert r.metrics["equity_irr"] == pytest.approx(r.metrics["project_irr_post_tax"], abs=1e-3)


# ---------- registers ----------------------------------------------------------------------
def test_every_register_field_exists_and_sources_cited():
    ids = {s[0] for s in SOURCES}
    for f, *_rest, basis in ASSUMPTION_REGISTER:
        assert hasattr(BASE, f), f
        for tag in re.findall(r"\[(S\d+)\]", basis):
            assert tag in ids, (f, tag)
    assert {c for *_x, c, _b in ASSUMPTION_REGISTER} <= {"PUBLIC", "BENCH", "ILLUS"}
