"""Cash flow available for debt service."""


def cfads(ebitda, tax_paid, delta_wc, maint_capex):
    """CFADS = EBITDA - tax paid - increase in working capital - maintenance capex."""
    return ebitda - tax_paid - delta_wc - maint_capex
