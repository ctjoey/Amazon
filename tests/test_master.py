import pandas as pd

from sourcing.master import add_to_master


def _finder_file(path, brands, asins):
    with pd.ExcelWriter(path) as w:
        pd.DataFrame({"Brand": brands, "Products Found": [1] * len(brands)}).to_excel(
            w, sheet_name="Brands", index=False)
        pd.DataFrame({"Brand": brands, "ASIN": asins, "Sell Price": [20.0] * len(asins)}).to_excel(
            w, sheet_name="Products", index=False)


def test_master_adds_dates_and_skips_repeats(tmp_path):
    m = tmp_path / "master.xlsx"
    _finder_file(tmp_path / "a.xlsx", ["YETI", "Govee"], ["B1", "B2"])
    _finder_file(tmp_path / "b.xlsx", ["yeti", "3M"], ["B1", "B3"])

    assert add_to_master(m, tmp_path / "a.xlsx", "first", "2026-11-01") == {"Brands": 2, "Products": 2}

    # owner adds a notes column in the master; it must survive the next update
    tabs = pd.read_excel(m, sheet_name=None)
    tabs["Brands"]["Notes"] = ["approved", ""]
    with pd.ExcelWriter(m) as w:
        for k, v in tabs.items():
            v.to_excel(w, sheet_name=k, index=False)

    assert add_to_master(m, tmp_path / "b.xlsx", "second", "2026-12-01") == {"Brands": 1, "Products": 1}
    b = pd.read_excel(m, sheet_name="Brands")
    assert list(b.columns[:2]) == ["Date Added", "Search"]
    assert list(b["Brand"]) == ["YETI", "Govee", "3M"]
    assert list(b["Date Added"].astype(str).str[:10]) == ["2026-11-01", "2026-11-01", "2026-12-01"]
    assert b.loc[0, "Notes"] == "approved"
    p = pd.read_excel(m, sheet_name="Products")
    assert list(p["ASIN"]) == ["B1", "B2", "B3"]


def test_tracking_columns_follow_brand_and_keep_values(tmp_path):
    m = tmp_path / "master.xlsx"
    _finder_file(tmp_path / "a.xlsx", ["YETI"], ["B1"])
    _finder_file(tmp_path / "b.xlsx", ["3M"], ["B2"])
    add_to_master(m, tmp_path / "a.xlsx", "first", "2026-11-01")
    b = pd.read_excel(m, sheet_name="Brands")
    assert list(b.columns[:6]) == ["Date Added", "Search", "Brand", "Approved", "Restricted",
                                   "Contacted"]
    p = pd.read_excel(m, sheet_name="Products")
    assert list(p.columns[:5]) == ["Date Added", "Search", "Brand", "Approved", "Restricted"]

    b["Contacted"] = b["Contacted"].astype(object)
    b.loc[0, "Contacted"] = "Yes"
    tabs = pd.read_excel(m, sheet_name=None)
    tabs["Brands"] = b
    with pd.ExcelWriter(m) as w:
        for k, v in tabs.items():
            v.to_excel(w, sheet_name=k, index=False)
    add_to_master(m, tmp_path / "b.xlsx", "second", "2026-12-01")
    b = pd.read_excel(m, sheet_name="Brands")
    assert list(b["Contacted"].fillna("")) == ["Yes", ""]


def test_approved_brands_and_known_asins(tmp_path):
    from sourcing.master import approved_brands, known_asins
    m = tmp_path / "master.xlsx"
    pd.DataFrame({
        "Brand": ["Keurig", "Keurig", "Olay", "Generic", "3M", "YETI"],
        "ASIN": ["B1", "B2", "B3", "B4", "B5", "B6"],
        "Category": ["home", "home", "beauty", "home", "tools", "sports"],
        "Approved": ["", "", "", "", "", "Yes"],
        "Can You Sell?": ["Yes", "Yes", "Yes", "Yes", "No - approval required", ""],
    }).to_excel(m, sheet_name="Products", index=False)
    assert approved_brands(m, ("health", "beauty")) == ["Keurig", "YETI"]
    assert known_asins(m) == {"B1", "B2", "B3", "B4", "B5", "B6"}


def test_apply_tab_ranks_brands_and_keeps_applied(tmp_path):
    from sourcing.master import APPLY_TAB, add_tracking_columns
    m = tmp_path / "master.xlsx"
    pd.DataFrame({
        "Brand": ["Tonies", "Tonies", "Acme", "Olay", "Keurig", "Keurig", "Cheap"],
        "ASIN": ["T1", "T2", "M1", "O1", "K1", "K2", "C1"],
        "Category": ["toys", "toys", "tools", "beauty", "home", "home", "home"],
        "Sell Price": [20.0, 20.0, 18.0, 20.0, 20.0, 20.0, 20.0],
        "Max You Can Pay": [9.0, 9.0, 7.0, 9.0, 9.0, 9.0, 2.0],
        "Your Est. Sales/Mo": [9000, 100, 50, 999, 500, 500, 999],
        "Can You Sell?": ["No - approval required", "No - approval required",
                          "No - approval required", "No - approval required",
                          "Yes", "No - approval required", "No - approval required"],
    }).to_excel(m, sheet_name="Products", index=False)
    add_tracking_columns(m)
    a = pd.read_excel(m, sheet_name=APPLY_TAB)
    # Olay = beauty, Keurig already approved, Cheap pays under 25% of price
    assert list(a["Brand"]) == ["Tonies", "Acme"]
    assert a.loc[0, "Your Est. Sales/Mo"] == 600  # 9000 capped at 500, plus 100
    assert a.loc[0, "Best ASIN to Apply With"] == "T1"
    assert a.loc[0, "Apply Link"].endswith("q=T1")

    tabs = pd.read_excel(m, sheet_name=None)
    tabs[APPLY_TAB]["Applied?"] = tabs[APPLY_TAB]["Applied?"].astype(object)
    tabs[APPLY_TAB].loc[1, "Applied?"] = "Yes"
    with pd.ExcelWriter(m) as w:
        for k, v in tabs.items():
            v.to_excel(w, sheet_name=k, index=False)
    add_tracking_columns(m)
    a = pd.read_excel(m, sheet_name=APPLY_TAB)
    assert a.set_index("Brand").loc["Acme", "Applied?"] == "Yes"


def test_buy_tab_and_owner_columns_survive_rebuild(tmp_path):
    from sourcing.master import APPLY_TAB, BUY_TAB, add_tracking_columns
    m = tmp_path / "master.xlsx"
    pd.DataFrame({
        "Brand": ["Keurig", "keurig", "Olay", "Cheap", "Tiny", "Tonies"],
        "ASIN": ["K1", "K2", "O1", "C1", "T0", "T1"],
        "Category": ["home", "home", "beauty", "home", "home", "toys"],
        "Sell Price": [24.0, 30.0, 20.0, 20.0, 9.0, 20.0],
        "Max You Can Pay": [10.0, 12.0, 9.0, 2.0, 4.0, 9.0],
        "Your Est. Sales/Mo": [120, 40, 999, 999, 999, 300],
        "Can You Sell?": ["Yes", "Yes", "Yes", "Yes", "Yes", "No - approval required"],
    }).to_excel(m, sheet_name="Products", index=False)
    add_tracking_columns(m)
    b = pd.read_excel(m, sheet_name=BUY_TAB)
    # Olay = beauty, Cheap pays under 25%, Tiny under $12; Keurig rows merge across case
    assert list(b["Brand"]) == ["Keurig"]
    assert b.loc[0, "Products You Can Sell"] == 2 and b.loc[0, "Best ASIN"] == "K1"

    # owner types notes and adds their own "Min Order" column on both tabs
    tabs = pd.read_excel(m, sheet_name=None)
    tabs[BUY_TAB]["Notes"] = ["call distributor"]
    tabs[BUY_TAB]["Min Order"] = [24]
    tabs[APPLY_TAB]["Applied?"] = ["Needs invoice"]
    tabs[APPLY_TAB]["Min Order"] = [100]
    with pd.ExcelWriter(m) as w:
        for k, v in tabs.items():
            v.to_excel(w, sheet_name=k, index=False)
    add_tracking_columns(m)
    b = pd.read_excel(m, sheet_name=BUY_TAB)
    a = pd.read_excel(m, sheet_name=APPLY_TAB)
    assert b.loc[0, "Notes"] == "call distributor" and b.loc[0, "Min Order"] == 24
    assert list(b.columns[:4]) == ["Rank", "Brand", "Notes", "Min Order"]
    assert a.loc[0, "Applied?"] == "Needs invoice" and a.loc[0, "Min Order"] == 100
    assert list(a.columns[:4]) == ["Rank", "Brand", "Applied?", "Min Order"]
