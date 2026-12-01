"""Regenerate every deliverable in outputs/ from the base-case assumptions.

    python build_outputs.py
"""
from pathlib import Path

import pandas as pd

from pfmodel.assumptions import BASE, SOURCES, register_rows
from pfmodel.reporting.analysis import build_analysis
from pfmodel.reporting.deck import build_deck
from pfmodel.reporting.excel import export_excel
from pfmodel.reporting.memos import md_table, write_all

OUT = Path(__file__).parent / "outputs"
DOCS = Path(__file__).parent / "docs"


def main():
    an = build_analysis(BASE)
    r = an["result"]
    failed = [c["check"] for c in an["checks"] if not c["passed"]]
    if failed:
        raise SystemExit(f"Model checks failed: {failed}")
    export_excel(r, OUT / "gcc_solar_project_finance_model.xlsx", an["scenarios"], an["sens"], an["sizing"],
                 an["structures"], an["tornado"])
    write_all(an, OUT)
    build_deck(an, OUT / "project_finance_presentation.pptx")
    r.q.to_csv(OUT / "quarterly_model.csv", index=False)
    r.annual.to_csv(OUT / "annual_model.csv")
    an["scenarios"].to_csv(OUT / "scenarios.csv")
    pd.Series({k: str(v) for k, v in r.metrics.items()}).to_csv(OUT / "base_case_metrics.csv", header=["value"])
    reg = pd.DataFrame(register_rows(BASE)).set_index("field")
    (DOCS / "assumption_register.md").write_text(
        "# Assumption Register\n\nGenerated from `pfmodel/assumptions.py`. PUBLIC = publicly reported fact; "
        "BENCH = market benchmark derived from public data; ILLUS = illustrative assumption (not transaction data). "
        "Source ids refer to the [data source register](source_register.md).\n\n" + md_table(reg) + "\n",
        encoding="utf-8")
    src = pd.DataFrame(SOURCES, columns=["id", "title", "publisher", "url", "supports", "verification"]).set_index("id")
    (DOCS / "source_register.md").write_text(
        "# Data Source Register\n\nGenerated from `pfmodel/assumptions.py`. Facts were gathered through web search "
        "summaries in Dec-2026; the *verification* column states how far each was checked. Primary documents should "
        "be reviewed before any reliance.\n\n" + md_table(src) + "\n", encoding="utf-8")
    print(f"Outputs written to {OUT}")
    for k in ["total_uses", "debt", "gearing", "min_dscr", "llcr_at_cod", "project_irr_post_tax", "equity_irr"]:
        print(f"  {k:22s} {r.metrics[k]:,.4f}")


if __name__ == "__main__":
    main()
