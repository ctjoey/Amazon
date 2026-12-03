from pathlib import Path

import pandas as pd
import pytest

from sourcing.cli import main
from sourcing.loaders import barcode_key, load_keepa, load_supplier, match, to_number, to_pct
from sourcing.scoring import Settings, build_plan, score

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def test_barcode_key_matches_upc_ean_and_excel_damage():
    assert barcode_key("012345678905") == barcode_key("0012345678905") == barcode_key("12345678905")
    assert barcode_key("8.12345678901E+11") == "812345678901"
    assert barcode_key("812345678901.0") == "812345678901"
    assert barcode_key(None) == ""


@pytest.mark.parametrize("raw,want", [("$ 24.99", 24.99), ("1,234", 1234), ("50+", 50), ("-", None)])
def test_to_number(raw, want):
    got = to_number(raw)
    assert (pd.isna(got) and want is None) or got == pytest.approx(want)


def test_to_pct():
    assert to_pct("15 %") == pytest.approx(0.15)
    assert to_pct("0.08") == pytest.approx(0.08)


@pytest.fixture
def scored():
    sup, _ = load_supplier(SAMPLES / "supplier_pricelist.csv")
    kp, _ = load_keepa(SAMPLES / "keepa_export.csv")
    m, unmatched = match(sup, kp)
    assert list(unmatched["sku"]) == ["ZZ-900"]
    return score(m, Settings())


def _row(scored, asin):
    return scored[scored["asin"] == asin].iloc[0]


def test_profit_math(scored):
    r = _row(scored, "B0SAMPLE01")  # $21.99 low of current/90d, cost 6.25, fba 3.86, 290g
    inbound = max(0.30, 290 / 453.6 * 0.50)
    returns = 0.05 * (6.25 + 3.86)  # rule B8: default 5% returns, each losing cost + FBA fee
    want = 21.99 - 21.99 * 0.15 - 3.86 - inbound - 0.15 - returns - 6.25
    assert r["profit_per_sale"] == pytest.approx(want)
    assert r["roi"] == pytest.approx(want / 6.25)
    assert r["passes"]


def test_multipack_listing_uses_multiple_units(scored):
    r = _row(scored, "B0SAMPLE02")
    assert r["listing_units"] == 2
    assert r["your_cost_per_listing"] == pytest.approx(12.50)


def test_filters(scored):
    assert "Amazon is a seller" in _row(scored, "B0SAMPLE03")["fail_reasons"]
    assert "sellers" in _row(scored, "B0SAMPLE05")["fail_reasons"]
    assert "Hazmat" in _row(scored, "B0SAMPLE08")["fail_reasons"]
    assert "ROI" in _row(scored, "B0SAMPLE10")["fail_reasons"]  # uses the lower current price


def test_plan_respects_budget_cases_and_cap(scored):
    s = Settings()
    plan = build_plan(scored, 1000, s)
    assert not plan.empty
    assert plan["buy_cost"].sum() <= 1000
    assert plan["supplier_row"].is_unique
    assert all(plan["buy_units"] % plan["case_pack"] == 0)
    assert all(plan["buy_units"] >= plan["min_units"])
    assert all(plan["buy_cost"] <= 1000 * s.max_share_per_item + 1e-9)


def test_cli_writes_workbook(tmp_path, capsys):
    out = tmp_path / "out.xlsx"
    assert main(["score", "--supplier", str(SAMPLES / "supplier_pricelist.csv"),
                 "--keepa", str(SAMPLES / "keepa_export.csv"), "--budget", "800",
                 "--out", str(out)]) == 0
    sheets = pd.read_excel(out, sheet_name=None)
    assert {"Buy Plan", "All Matches", "Not on Amazon", "Settings"} <= set(sheets)
    assert "BUY PLAN" in capsys.readouterr().out


def test_brand_selection_without_categories():
    from sourcing.finder import build_selection
    sel = build_selection([], 15, 75, 50, 2, 15, brands=["Keurig", " EcoSmart "])
    assert "rootCategory" not in sel
    assert sel["brand"] == ["keurig", "ecosmart"]
    assert build_selection(["home"], 15, 75, 50, 2, 15)["rootCategory"] == ["1055398"]


def test_returns_by_category_and_rating():
    from sourcing.scoring import return_rate
    assert return_rate("grocery") == 0.02
    assert return_rate("electronics") == 0.10
    assert return_rate("home") is None  # uses the 5% default
