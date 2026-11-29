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
