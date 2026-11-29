import pandas as pd
import pytest

from sourcing import amazon_api as az
from sourcing.master import add_to_master, check_master

ENV = {v: "x" for v in az.ENV_VARS}


def test_status_from_restrictions():
    assert az.status_from_restrictions([]) == az.YES
    r = lambda code: [{"reasons": [{"reasonCode": code}]}]
    assert az.status_from_restrictions(r("APPROVAL_REQUIRED")) == az.NEEDS_APPROVAL
    assert az.status_from_restrictions(r("NOT_ELIGIBLE")) == az.NOT_ELIGIBLE
    assert az.status_from_restrictions(r("ASIN_NOT_FOUND")) == az.NOT_FOUND


def test_missing_settings_gives_plain_error():
    assert not az.configured({})
    with pytest.raises(az.AmazonError, match="SPAPI_CLIENT_ID"):
        az.AmazonClient(env={})


class FakeResp:
    def __init__(self, code, body):
        self.status_code, self._body, self.text = code, body, str(body)

    def json(self):
        return self._body


def test_client_logs_in_once_and_reads_restrictions(monkeypatch):
    c = az.AmazonClient(env=ENV, log=lambda m: None)
    calls = {"post": 0}

    def post(url, **kw):
        calls["post"] += 1
        assert kw["data"]["grant_type"] == "refresh_token"
        return FakeResp(200, {"access_token": "tok", "expires_in": 3600})

    def get(url, params, headers, **kw):
        assert headers["x-amz-access-token"] == "tok"
        assert params["marketplaceIds"] == az.US_MARKETPLACE
        body = [] if params["asin"] == "OK" else [{"reasons": [{"reasonCode": "APPROVAL_REQUIRED"}]}]
        return FakeResp(200, {"restrictions": body})

    monkeypatch.setattr(c.session, "post", post)
    monkeypatch.setattr(c.session, "get", get)
    assert c.check_many(["OK", "NO", "OK"]) == {"OK": az.YES, "NO": az.NEEDS_APPROVAL}
    assert calls["post"] == 1


def test_forbidden_explains_role(monkeypatch):
    c = az.AmazonClient(env=ENV, log=lambda m: None)
    monkeypatch.setattr(c.session, "post", lambda url, **kw: FakeResp(200, {"access_token": "t"}))
    monkeypatch.setattr(c.session, "get", lambda url, **kw: FakeResp(403, {}))
    with pytest.raises(az.AmazonError, match="Product Listing"):
        c.can_sell("B1")


class FakeAmazon:
    def __init__(self, answers):
        self.answers = answers

    def check_many(self, asins):
        return {a: self.answers[a] for a in asins}


def test_check_master_fills_blanks_but_keeps_owner_values(tmp_path):
    src = tmp_path / "leads.xlsx"
    with pd.ExcelWriter(src) as w:
        pd.DataFrame({"Brand": ["A", "B"]}).to_excel(w, sheet_name="Brands", index=False)
        pd.DataFrame({"Brand": ["A", "A", "B"], "ASIN": ["A1", "A2", "B1"],
                      "Can You Sell?": [az.NOT_CHECKED] * 3}).to_excel(
            w, sheet_name="Products", index=False)
    m = tmp_path / "master.xlsx"
    add_to_master(m, src, "s", "2026-11-29")

    tabs = pd.read_excel(m, sheet_name=None)  # owner marks brand B as approved themselves
    tabs["Brands"]["Approved"] = ["", "Yes"]
    with pd.ExcelWriter(m) as w:
        for k, v in tabs.items():
            v.to_excel(w, sheet_name=k, index=False)

    n = check_master(m, FakeAmazon({"A1": az.NEEDS_APPROVAL, "A2": az.YES,
                                    "B1": az.NEEDS_APPROVAL}))
    assert n == {"checked": 3, "yes": 1, "restricted": 2}
    p = pd.read_excel(m, sheet_name="Products").set_index("ASIN")
    assert p.loc["A2", "Approved"] == "Yes" and p.loc["A1", "Restricted"] == "Yes"
    b = pd.read_excel(m, sheet_name="Brands").set_index("Brand")
    assert b.loc["A", "Approved"] == "Yes"          # one product sellable
    assert b.loc["B", "Approved"] == "Yes"          # owner's answer kept
    assert b.loc["B", "Restricted"] == "Yes"        # blank one filled from Amazon
    assert check_master(m, FakeAmazon({}))["checked"] == 0  # nothing left to check
