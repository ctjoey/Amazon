import pandas as pd

from sourcing.master import add_to_master
from sourcing.sellers import buybox_sellers, candidate_asins, rank_sellers, seed_asins


def test_buybox_sellers_skip_amazon_fbm_and_rare_winners():
    products = [
        {"asin": "A1", "stats": {"buyBoxStats": {
            "S1": {"isFBA": True, "percentageWon": 60},
            "ATVPDKIKX0DER": {"isFBA": True, "percentageWon": 30},
            "S2": {"isFBA": False, "percentageWon": 9},
            "S3": {"isFBA": True, "percentageWon": 1}}}},
        {"asin": "A2", "stats": {"buyBoxStats": {"S1": {"isFBA": True, "percentageWon": 20},
                                                 "S4": {"isFBA": True, "percentageWon": 80}}}},
    ]
    bb = buybox_sellers(products)
    assert sorted(bb["seller_id"]) == ["S1", "S1", "S4"]
    ranked = rank_sellers(bb)
    assert list(ranked["seller_id"]) == ["S1", "S4"] and ranked.loc[0, "your_products"] == 2


def test_candidate_asins_most_carried_first_and_skips_known():
    stores = {"S1": ["X", "Y", "Z"], "S2": ["Y", "Z"], "S3": ["Z", "K"]}
    assert candidate_asins(stores, skip={"K"}, max_products=2) == ["Z", "Y"]


def test_seed_asins_only_approved_real_brands(tmp_path):
    m = tmp_path / "m.xlsx"
    pd.DataFrame({
        "Brand": ["Keurig", "EcoSmart", "Olay", "Generic", "3M", "YETI"],
        "ASIN": ["K1", "E1", "O1", "G1", "M1", "Y1"],
        "Category": ["home", "tools", "beauty", "home", "tools", "sports"],
        "Approved": ["", "", "", "", "", "Yes"],
        "Can You Sell?": ["Yes", "Yes", "Yes", "Yes", "No - approval required", ""],
    }).to_excel(m, sheet_name="Products", index=False)
    assert seed_asins(m, ("health", "beauty")) == ["K1", "Y1"]


def test_master_add_merges_sellers_tab(tmp_path):
    m, f = tmp_path / "m.xlsx", tmp_path / "f.xlsx"
    def finder(sellers):
        with pd.ExcelWriter(f) as w:
            pd.DataFrame({"Brand": ["B"]}).to_excel(w, sheet_name="Brands", index=False)
            pd.DataFrame({"Brand": ["B"], "ASIN": ["A1"]}).to_excel(w, sheet_name="Products", index=False)
            pd.DataFrame({"Seller ID": sellers, "Seller Name": sellers}).to_excel(
                w, sheet_name="Sellers", index=False)
    finder(["S1", "S2"])
    assert add_to_master(m, f, "x", "2026-11-29")["Sellers"] == 2
    t = pd.read_excel(m, sheet_name=None)
    t["Sellers"]["Notes"] = t["Sellers"]["Notes"].astype(object)
    t["Sellers"].loc[0, "Notes"] = "uses KeHE"
    with pd.ExcelWriter(m) as w:
        for k, v in t.items():
            v.to_excel(w, sheet_name=k, index=False)
    finder(["S2", "S3"])
    assert add_to_master(m, f, "y", "2026-11-30")["Sellers"] == 1
    s = pd.read_excel(m, sheet_name="Sellers")
    assert list(s["Seller ID"]) == ["S1", "S2", "S3"] and s.loc[0, "Notes"] == "uses KeHE"


def test_store_type_and_import_brands():
    from sourcing.sellers import is_import_brand, store_type
    assert store_type([{"brand": "e-z ink pro", "productCount": 126},
                       {"brand": "e-z ink", "productCount": 1}]) == "single brand"
    assert store_type([{"brand": "三菱鉛筆", "productCount": 35}, {"brand": "midori", "productCount": 27},
                       {"brand": "designphil", "productCount": 21}]) == "importer"
    assert store_type([{"brand": "bcw", "productCount": 50}, {"brand": "whitman", "productCount": 40},
                       {"brand": "sram", "productCount": 30}]) == "multi brand"
    assert is_import_brand("三菱鉛筆") and not is_import_brand("Pilot")


def test_sections_queue_and_status(tmp_path):
    from sourcing.sections import (SECTIONS, load_status, pending_asins, pending_sections,
                                   record, result_file, save_status)
    keys = [k for k, _, _ in SECTIONS]
    assert len(keys) == len(set(keys)) and keys[0] == "tools/hvac"
    st = {}
    record(st, "tools/hvac", pd.DataFrame({"asin": ["A"], "can_you_sell": ["Yes"]}))
    save_status(st, tmp_path)
    assert load_status(tmp_path)["tools/hvac"]["you_can_sell"] == 1
    assert pending_sections(load_status(tmp_path))[0][0] == "tools/plumbing"
    with pd.ExcelWriter(result_file("tools/hvac", tmp_path)) as w:
        pd.DataFrame({"ASIN": ["B1", "B2"]}).to_excel(w, sheet_name="Products", index=False)
    assert pending_asins(tmp_path) == {"B1", "B2"}


def test_big_brands_left_out_unless_you_can_sell():
    from sourcing.big_brands import is_big_brand
    from sourcing.finder import without_big_brands
    assert is_big_brand("Milwaukee Tool") and is_big_brand("3M") and not is_big_brand("Echo Valley")
    df = pd.DataFrame({"brand": ["Milwaukee", "Lincoln Electric", "Whitman"],
                       "can_you_sell": ["No - approval required", "Yes", "No - approval required"]})
    assert list(without_big_brands(df, "brand", "can_you_sell")["brand"]) == ["Lincoln Electric", "Whitman"]


def test_amazon_only_verdict_and_lookup(tmp_path):
    from sourcing.origin import is_amazon_only, top_seller, verdict
    assert verdict(90, "CN") and verdict(55, "HK")
    assert not verdict(40, "CN") and not verdict(95, "US") and not verdict(None, "CN")
    p = {"stats": {"buyBoxStats": {"A": {"percentageWon": 10}, "B": {"percentageWon": 85}}}}
    assert top_seller(p) == ("B", 85, 2)
    data = {"teeho": {"amazon_only": True}, "homeopet": {"amazon_only": False}}
    assert is_amazon_only("TEEHO ", data) and not is_amazon_only("HomeoPet", data)
    assert not is_amazon_only("Unknown Brand", data)
