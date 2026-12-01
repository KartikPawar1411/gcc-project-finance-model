"""Electricity generation, degradation and PPA revenue."""
import numpy as np


def generation_gwh(a, tl):
    annual_p50 = a.capacity_mwp * a.specific_yield_kwh_kwp / 1000.0        # GWh/yr at year-1 condition
    season = np.asarray(a.seasonality)[tl.cal_q - 1]
    degr = (1 - a.degradation) ** np.maximum(tl.op_year - 1, 0)
    return annual_p50 * season * a.availability * a.generation_factor * degr * tl.ops


def tariff(a, tl):
    ppa = a.tariff_usd_mwh * a.tariff_factor * (1 + a.tariff_escalation) ** np.maximum(tl.op_year - 1, 0)
    return np.where(np.arange(tl.n) < tl.ppa_end, ppa, a.merchant_price_usd_mwh * a.tariff_factor)


def delivered_and_paid_gwh(a, gen_gwh):
    """Curtailed energy is not delivered; the PPA pays `deemed_energy_share` of it as deemed energy."""
    delivered = gen_gwh * (1 - a.curtailment_pct)
    return delivered, delivered + gen_gwh * a.curtailment_pct * a.deemed_energy_share


def revenue_usd_m(gen_gwh, tariff_usd_mwh):
    return gen_gwh * 1000 * tariff_usd_mwh / 1e6
