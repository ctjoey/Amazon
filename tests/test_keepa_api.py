import math

import pandas as pd
import pytest

from sourcing import cli
from sourcing.finder import build_selection, brand_table, enrich, max_buy_cost
from sourcing.keepa_api import KeepaClient, KeepaError, products_to_frame
from sourcing.loaders import lookup_code
from sourcing.scoring import Settings
from tests.test_sourcing import SAMPLES


def make_product(asin, upc, bb=2199, bb90=2249, amazon=-1, fba_count=5, sold=300, brand="Trailpine",
                 hazmat=False, pkg_qty=1):
    cur = [-1] * 35
    avg = [-1] * 35
    cur[0] = amazon
    cur[1] = cur[10] = bb - 50
    avg[1] = avg[10] = bb90 - 50
    cur[3], cur[11], cur[18], cur[34] = 8421, fba_count + 2, bb, fba_count
    avg[18] = bb90
    return {
        "asin": asin, "title": f"{brand} thing", "brand": brand, "rootCategory": 3375251,
        "upcList": [upc], "eanList": ["0" + upc], "monthlySold": sold,
        "referralFeePercentage": 15.0, "fbaFees": {"pickAndPackFee": 386},
        "packageQuantity": pkg_qty, "packageWeight": 290,
        "hazardousMaterials": [{"aspect": "x"}] if hazmat else None,
        "stats": {"current": cur, "avg90": avg, "salesRankDrops30": 180},
    }


def test_products_to_frame_units_and_fields():
    df = products_to_frame([make_product("B0SAMPLE01", "012345678905")])
    r = df.iloc[0]
    assert r["buybox_current"] == pytest.approx(21.99)
    assert r["buybox_90d"] == pytest.approx(22.49)
    assert math.isnan(r["amazon_current"])
    assert r["fba_offers"] == 5 and r["bought_past_month"] == 300
    assert r["referral_pct"] == pytest.approx(0.15) and r["fba_fee"] == pytest.approx(3.86)
    assert r["category"] == "sports" and r["codes"] == ["12345678905"]
    assert not r["hazmat"]


def test_lookup_code_restores_zeros():
    assert lookup_code("12345678905") == "012345678905"
    assert lookup_code("0012345678905") == "012345678905"
    assert lookup_code("4006381333931") == "4006381333931"
    assert lookup_code("") == ""


class FakeResp:
    def __init__(self, status, data):
        self.status_code, self._d = status, data

    def json(self):
        return self._d


class FakeSession:
    def __init__(self, replies):
        self.replies, self.calls, self.headers = list(replies), [], {}

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, dict(params)))
        return self.replies.pop(0)


def client_with(replies):
    c = KeepaClient(key="test-key", log=lambda m: None)
    c.session = FakeSession(replies)
    return c


def test_client_waits_on_429(monkeypatch):
    slept = []
    monkeypatch.setattr("sourcing.keepa_api.time.sleep", slept.append)
    c = client_with([FakeResp(429, {"refillIn": 3000, "tokensLeft": -5}),
                     FakeResp(200, {"products": [], "tokensLeft": 40})])
    assert c.products(["B0SAMPLE01"]) == []
    assert slept and c.tokens_left == 40
    url, params = c.session.calls[0]
    assert url.endswith("/product") and params["asin"] == "B0SAMPLE01" and params["buybox"] == 1


def test_client_bad_key():
    c = client_with([FakeResp(401, {"error": {"message": "invalid key"}})])
    with pytest.raises(KeepaError, match="API key"):
        c.token_status()


def test_missing_key(monkeypatch):
    monkeypatch.delenv("KEEPA_API_KEY", raising=False)
    with pytest.raises(KeepaError, match="KEEPA_API_KEY"):
        KeepaClient()


def test_batches_of_100():
    c = client_with([FakeResp(200, {"products": []}) for _ in range(3)])
    c.products([f"{i:012d}" for i in range(250)], by="code", buybox=False)
    assert [len(p["code"].split(",")) for _, p in c.session.calls] == [100, 100, 50]
    assert all("buybox" not in p for _, p in c.session.calls)


def test_score_with_keepa_api(monkeypatch, tmp_path):
    prods = [make_product("B0SAMPLE01", "012345678905"),
             make_product("B0SAMPLE04", "098765432109", bb=1899, bb90=1949, brand="Hearthglow")]
    fake = client_with([FakeResp(200, {"products": prods, "tokensLeft": 100})])
    monkeypatch.setattr(cli, "_client", lambda: fake)
    out = tmp_path / "o.xlsx"
    assert cli.main(["score", "--supplier", str(SAMPLES / "supplier_pricelist.csv"),
                     "--keepa-api", "--out", str(out)]) == 0
    sent = fake.session.calls[0][1]["code"].split(",")
    assert "012345678905" in sent and len(sent) == 10
    plan = pd.read_excel(out, sheet_name="Buy Plan", dtype={"UPC": str})
    assert {"TP-100", "HG-200"} <= set(plan["Supplier SKU"].dropna())


def test_finder_selection_and_brands():
    sel = build_selection(["home", "garden"], 15, 75, 100, 3, 15)
    assert sel["rootCategory"] == ["1055398", "2972638011"]
    assert sel["current_BUY_BOX_SHIPPING_gte"] == 1500 and sel["buyBoxIsAmazon"] is False
    with pytest.raises(ValueError):
        build_selection(["nope"], 1, 2, 1, 1, 2)

    s = Settings()
    df = enrich(products_to_frame([make_product("B0SAMPLE01", "012345678905"),
                                   make_product("B0SAMPLE02", "012345678912", brand="Trailpine"),
                                   make_product("B0SAMPLE03", "012345678929", brand="Other")]), s)
    m = df.iloc[0]["max_unit_cost"]
    # paying exactly the max should give at least the target ROI and profit
    net = 21.99 - 21.99 * 0.15 - 3.86 - max(0.30, 290 / 453.6 * 0.5) - 0.15
    assert (net - m) / m >= s.min_roi - 1e-9 and net - m >= s.min_profit - 1e-9
    b = brand_table(df)
    assert b.iloc[0]["brand"] == "Trailpine" and b.iloc[0]["products_found"] == 2


def test_max_buy_cost_never_negative():
    assert max_buy_cost(5.0, 0.15, 4.0, 300, Settings()) == 0.0
