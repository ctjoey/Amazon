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
