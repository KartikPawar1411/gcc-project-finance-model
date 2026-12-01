"""Illustrative syndication of the senior debt: arranger underwriting, final holds, upfront fees and lender groups."""
import math

import pandas as pd


def syndicate(a, debt):
    """One row per lender. MLAs underwrite their tranche equally and keep `hold` of it; the rest is sold to
    participants in tickets no larger than the cap. The upfront fee (a.upfront_fee x debt) pays participation
    fees on final holds; the residual is the MLAs' underwriting fee, split by underwriting commitment."""
    shares = {n: s for n, s, _ in a.tranches}
    rows = []
    for tranche, group, n_mla, hold, ticket in a.syndication:
        amount = debt * shares[tranche]
        for i in range(n_mla):
            rows.append(dict(lender=f"{tranche} MLA {i + 1}", role="MLA", group=group, tranche=tranche,
                             underwritten=amount / n_mla, final_hold=amount / n_mla * hold))
        sold = amount * (1 - hold)
        n_p = math.ceil(sold / ticket - 1e-9) if sold > 1e-9 else 0
        for i in range(n_p):
            rows.append(dict(lender=f"{tranche} participant {i + 1}", role="Participant", group=group, tranche=tranche,
                             underwritten=0.0, final_hold=sold / n_p))
    df = pd.DataFrame(rows).set_index("lender")
    df["participation_fee"] = df["final_hold"] * df["role"].map({"MLA": a.mla_participation_fee, "Participant": a.participant_fee})
    pool = a.upfront_fee * debt - df["participation_fee"].sum()
    if pool < -1e-9:
        raise ValueError("Participation fees exceed the upfront fee; lower the fee tiers or raise upfront_fee")
    uw = df["underwritten"].sum()
    df["underwriting_fee"] = pool * df["underwritten"] / uw if uw > 0 else 0.0
    df["total_fee"] = df["participation_fee"] + df["underwriting_fee"]
    df["fee_pct_of_hold"] = df["total_fee"] / df["final_hold"].where(df["final_hold"] > 0)
    df["share_of_debt"] = df["final_hold"] / debt if debt > 0 else 0.0
    return df


def lender_groups(df):
    g = df.groupby(["group", "role"], sort=False).agg(lenders=("final_hold", "size"), final_hold=("final_hold", "sum"),
                                                        total_fee=("total_fee", "sum"), share_of_debt=("share_of_debt", "sum"))
    g["fee_pct_of_hold"] = g["total_fee"] / g["final_hold"]
    return g
