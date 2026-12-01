import re
import openpyxl
import pytest
from pptx import Presentation

from pfmodel.reporting.analysis import build_analysis
from pfmodel.reporting.deck import build_deck
from pfmodel.reporting.excel import export_excel
from pfmodel.reporting.memos import write_all
from pfmodel.sensitivity import debt_sizing_engine, grid


@pytest.fixture(scope="module")
def an():
    return build_analysis()


def test_excel_export(an, tmp_path):
    p = export_excel(an["result"], tmp_path / "m.xlsx", an["scenarios"], an["sens"], an["sizing"], an["structures"], an["tornado"])
    wb = openpyxl.load_workbook(p)
    for s in ["Inputs", "Sources_Uses", "Annual_CF", "Debt_Quarterly", "Returns", "Scenarios", "Sensitivities",
              "Debt_Sizing", "Financing", "Checks"]:
        assert s in wb.sheetnames
    assert str(wb["Returns"]["F5"].value).startswith("=(1+IRR(")       # live Excel IRR formula


def test_memos_and_deck(an, tmp_path):
    files = write_all(an, tmp_path)
    text = (tmp_path / "lender_credit_memo.md").read_text(encoding="utf-8")
    for section in ["PPA counterparty risk", "Construction risk", "Operating risk", "Resource and generation risk",
                    "Debt repayment capacity", "Covenant", "Key downside scenarios"]:
        assert section in text
    ic = (tmp_path / "sponsor_ic_memo.md").read_text(encoding="utf-8")
    for section in ["Recommendation", "Capital structure", "Financial risks", "Value creation", "Financing recommendation"]:
        assert section in ic
    assert not re.search(r"\bnan\b", text + ic)
    deck = Presentation(build_deck(an, tmp_path / "d.pptx"))
    assert len(deck.slides) >= 14
    assert len(files) == 4


def test_sizing_engine_monotonic():
    df = debt_sizing_engine(dscrs=(1.2, 1.4), tenors=(18, 24), max_gearing=1.0)
    cap = df.set_index(["target_dscr", "tenor_years"])["dscr_capacity"]
    assert cap[(1.2, 24)] > cap[(1.2, 18)] > cap[(1.4, 18)]


def test_grid_shape():
    t = grid("tariff_usd_mwh", [14, 15], "capex_overrun", [0.0, 0.1], "equity_irr")
    assert t.shape == (2, 2) and t.loc[0.0, 15] > t.loc[0.1, 14]
