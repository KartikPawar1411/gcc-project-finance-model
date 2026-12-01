"""Model integrity checks. Every check returns (name, passed, detail)."""
import numpy as np

from .returns import npv

TOL = 1e-5


def run_checks(r):
    q, m, a = r.q, r.metrics, r.a
    ops = q["phase"].eq("Operations").to_numpy()
    out = []

    def add(name, ok, detail):
        out.append({"check": name, "passed": bool(ok), "detail": detail})

    su_diff = sum(r.sources.values()) - sum(r.uses.values())
    add("Sources = Uses", abs(su_diff) < TOL, f"diff {su_diff:.2e}")

    cork = q["debt_opening"] + q["debt_drawdown"] - q["principal"] - q["debt_closing"]
    roll = q["debt_closing"].shift(1, fill_value=0.0) + q["refi_draw"] - q["debt_opening"]
    add("Debt: opening + draws - repayments = closing", max(cork.abs().max(), roll.abs().max()) < TOL,
        f"max diff {max(cork.abs().max(), roll.abs().max()):.2e}")

    add("Debt drawn = debt in sources", abs(q["debt_draw"].sum() - r.sources["Senior secured debt"]) < TOL, "")

    after = q.loc[q["date"].dt.date >= m["final_maturity"], "debt_closing"] if m["final_maturity"] else q["debt_closing"]
    add("Debt fully repaid by maturity", after.abs().le(TOL).all(), f"final balance {q['debt_closing'].iloc[-1]:.2e}")

    add("No negative debt balances", (q["debt_closing"] > -TOL).all(), f"min {q['debt_closing'].min():.2e}")
    add("No negative principal (no capitalised interest in operations)", (q.loc[ops, "principal"] > -TOL).all(),
        f"min {q.loc[ops, 'principal'].min():.3f}")

    dsra = q["dsra_open"] + q["dsra_fund"] + q["dsra_topup"] - q["dsra_release"] - q["dsra_draw"] - q["dsra_close"]
    add("DSRA: opening + funding + top-up - release - draw = closing", dsra.abs().max() < TOL, f"max diff {dsra.abs().max():.2e}")
    add("DSRA never negative", (q["dsra_close"] > -TOL).all(), "")
    add("DSRA initial funding = first target", abs(q["dsra_fund"].sum() - m["dsra_initial"]) < TOL, "")

    lock = q["lockup_open"] + q["lockup_in"] - q["lockup_out"] - q["lockup_close"]
    add("Lock-up account roll-forward", lock.abs().max() < TOL, f"max diff {lock.abs().max():.2e}")

    recon = (q["cfads"] - q["debt_service"] - q["dsra_topup"] + q["dsra_release"] + q["dsra_draw"]
             - q["lockup_in"] + q["lockup_out"] + q["sponsor_cure"] + q["refi_proceeds"] - q["distribution"])
    add("Cash-flow waterfall reconciles (operations)", recon[ops].abs().max() < TOL, f"max diff {recon[ops].abs().max():.2e}")

    total = (q["cfads"][ops].sum() - q["debt_service"].sum() + q["refi_proceeds"].sum() + q["sponsor_cure"].sum()
             + q["dsra_fund"].sum() - q["distribution"].sum())
    add("Life-of-project cash reconciles (all reserves released)", abs(total) < 1e-4, f"diff {total:.2e}")

    ebitda_chk = (q["revenue"] - q["total_opex"] - q["ebitda"]).abs().max()
    cfads_chk = (q["ebitda"] - q["tax_paid"] - q["change_in_wc"] - q["maintenance_capex"] - q["cfads"]).abs().max()
    add("EBITDA and CFADS build-up", max(ebitda_chk, cfads_chk) < TOL, "")

    ds = q["debt_service"].to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        dscr_re = np.where(ds > 1e-9, q["cfads"] / ds, np.nan)
    add("DSCR = CFADS / debt service", np.nanmax(np.abs(dscr_re - q["dscr"].to_numpy())) < 1e-9
        if np.isfinite(dscr_re).any() else True, "")

    for name, cfs in [("Equity", q["equity_cf"]), ("Project (post-tax)", q["project_cf_post_tax"])]:
        irr = m["equity_irr"] if name == "Equity" else m["project_irr_post_tax"]
        if np.isnan(irr):
            add(f"{name} IRR: NPV at IRR = 0", True, "IRR undefined (no sign change)")
        else:
            rq = (1 + irr) ** 0.25 - 1
            v = npv(rq, cfs.to_numpy())
            scale = np.sum(np.abs(cfs.to_numpy()) / (1 + rq) ** np.arange(len(cfs)))
            add(f"{name} IRR: NPV at IRR = 0", abs(v) < 1e-9 * scale, f"NPV {v:.2e}")

    mra = q["mra_balance"]
    add("MRA never negative and fully used", (mra > -TOL).all() and abs(mra.iloc[-1]) < TOL,
        f"min {mra.min():.2e}, final {mra.iloc[-1]:.2e}")
    add("Gearing within limit", m["gearing"] <= a.max_gearing + 1e-9 or m["binding_constraint"] == "Fixed (stress)",
        f"{m['gearing']:.2%} vs {a.max_gearing:.0%}")
    ppa_end = r.extra["timeline"].ppa_end
    add("Debt repaid within PPA term", q["debt_closing"].iloc[ppa_end - 1:].abs().max() < TOL,
        f"balance at PPA expiry {q['debt_closing'].iloc[ppa_end - 1]:.2e}")
    add("Balance sheet balances (assets = liabilities + equity)", q["bs_check"].abs().max() < TOL,
        f"max diff {q['bs_check'].abs().max():.2e}")
    tp = q["tax_payable"]
    add("Tax payable never negative and settled at end", (tp > -TOL).all() and abs(tp.iloc[-1]) < TOL,
        f"final {tp.iloc[-1]:.2e}")
    add("Dividends only out of retained earnings", (q.loc[q["dividends"] > 1e-9, "retained_earnings"] > -TOL).all(), "")
    add("PP&E fully depreciated at end of life", abs(q["ppe_net"].iloc[-1]) < TOL, f"final {q['ppe_net'].iloc[-1]:.2e}")
    tr = q[[c for c in q.columns if c.startswith("interest_") and c != "interest_ops"]].sum(axis=1)
    add("Tranche interest sums to total interest", (tr - q["interest"]).abs().max() < TOL, "")
    add("Circularity converged", r.iterations < 200, f"{r.iterations} iterations")
    add("Construction draws only before COD", q.loc[ops, "debt_draw"].abs().max() < TOL and
        q.loc[ops, "equity_contribution"].abs().max() < TOL, "")
    return out


def all_passed(r):
    return all(c["passed"] for c in run_checks(r))
