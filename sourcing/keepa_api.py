"""Small Keepa API client and converter to the same table format as a Keepa CSV export.

The key is read from the KEEPA_API_KEY environment variable and never printed.

Token costs (Keepa bills in tokens, refilled every minute based on your plan):
  product lookup     1 token per product, +2 per product with buy box data
  product finder     a few tokens per page of results
  seller storefront  about 10 tokens per seller
The client waits for tokens to refill instead of failing.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from typing import Any, Iterable

import pandas as pd
import requests

API = "https://api.keepa.com"
US = 1

# Indexes into Keepa's stats.current / stats.avg90 arrays (Keepa "csv type")
AMAZON, NEW, SALES, NEW_FBA, COUNT_NEW, RATING, COUNT_REVIEWS, BUY_BOX, COUNT_NEW_FBA = 0, 1, 3, 10, 11, 16, 17, 18, 34

# US root category ids for the product finder
CATEGORIES = {
    "home": 1055398,          # Home & Kitchen
    "garden": 2972638011,     # Patio, Lawn & Garden
    "sports": 3375251,        # Sports & Outdoors
    "tools": 228013,          # Tools & Home Improvement
    "pets": 2619533011,       # Pet Supplies
    "office": 1064954,        # Office Products
    "toys": 165793011,        # Toys & Games
    "automotive": 15684181,   # Automotive
    "crafts": 2617941011,     # Arts, Crafts & Sewing
    "health": 3760901,        # Health & Household
    "beauty": 3760911,        # Beauty & Personal Care
    "grocery": 16310101,      # Grocery & Gourmet Food
    "baby": 165796011,        # Baby
    "industrial": 16310091,   # Industrial & Scientific
}
CATEGORY_NAMES = {v: k for k, v in CATEGORIES.items()}
# Root categories we don't search but want to name (used for return-rate estimates)
CATEGORY_NAMES.update({172282: "electronics", 7141123011: "clothing", 2335752011: "cell phones",
                       541966: "computers", 15690151: "industrial"})


class KeepaError(RuntimeError):
    pass


class KeepaClient:
    def __init__(self, key: str | None = None, domain: int = US, timeout: int = 120,
                 log=lambda msg: print(msg, file=sys.stderr)):
        self.key = key or os.environ.get("KEEPA_API_KEY", "").strip()
        if not self.key:
            raise KeepaError("No Keepa key found. Add KEEPA_API_KEY to the cloud environment's "
                             "settings (environment variables), then start a new session.")
        self.domain = domain
        self.timeout = timeout
        self.log = log
        self.tokens_left: int | None = None
        self.session = requests.Session()
        self.session.headers["Accept-Encoding"] = "gzip, deflate"

    def _get(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        params = {"key": self.key, **params}
        for _ in range(60):
            r = self.session.get(f"{API}/{endpoint}", params=params, timeout=self.timeout)
            try:
                data = r.json()
            except ValueError:
                raise KeepaError(f"Keepa returned a non-JSON reply (HTTP {r.status_code})") from None
            if "tokensLeft" in data:
                self.tokens_left = data["tokensLeft"]
            if r.status_code == 200:
                return data
            if r.status_code == 429:
                wait = max(5.0, data.get("refillIn", 60000) / 1000 + 1)
                self.log(f"Out of Keepa tokens; waiting {wait:.0f}s for refill...")
                time.sleep(wait)
                continue
            msg = (data.get("error") or {}).get("message") or data.get("error") or ""
            if r.status_code in (400, 401, 402, 403):
                raise KeepaError(f"Keepa refused the request (HTTP {r.status_code}). "
                                 f"Check the API key and plan. {msg}".strip())
            raise KeepaError(f"Keepa error HTTP {r.status_code}: {msg}")
        raise KeepaError("Gave up waiting for Keepa tokens.")

    def token_status(self) -> dict[str, Any]:
        d = self._get("token", {})
        return {k: d.get(k) for k in ("tokensLeft", "refillIn", "refillRate", "tokensConsumed")}

    def products(self, items: Iterable[str], by: str = "asin", buybox: bool = True,
                 stats_days: int = 90) -> list[dict[str, Any]]:
        """Look up products by ASIN (by='asin') or UPC/EAN (by='code'), 100 per request."""
        items = [i for i in dict.fromkeys(str(x).strip() for x in items) if i]
        out: list[dict[str, Any]] = []
        for start in range(0, len(items), 100):
            batch = items[start:start + 100]
            params = {"domain": self.domain, by: ",".join(batch), "stats": stats_days,
                      "history": 0}
            if buybox:
                params["buybox"] = 1
            data = self._get("product", params)
            out.extend(data.get("products") or [])
            self.log(f"Keepa: looked up {min(start + 100, len(items))}/{len(items)} "
                     f"({self.tokens_left} tokens left)")
        return out

    def seller(self, seller_id: str, storefront: bool = True) -> dict[str, Any]:
        """One seller's profile; with storefront, also the ASINs they list (about 10 tokens)."""
        params = {"domain": self.domain, "seller": seller_id}
        if storefront:
            params["storefront"] = 1
        data = self._get("seller", params)
        return (data.get("sellers") or {}).get(seller_id) or {}

    def finder(self, selection: dict[str, Any], per_page: int = 100, page: int = 0) -> list[str]:
        sel = {**selection, "perPage": max(50, per_page), "page": page}
        data = self._get("query", {"domain": self.domain, "selection": json.dumps(sel)})
        return data.get("asinList") or []


def _cents(arr: list | None, i: int) -> float:
    if not arr or i >= len(arr) or arr[i] is None or arr[i] < 0:
        return math.nan
    return arr[i] / 100


def _count(arr: list | None, i: int) -> float:
    if not arr or i >= len(arr) or arr[i] is None or arr[i] < 0:
        return math.nan
    return float(arr[i])


def _num(v: Any) -> float:
    return math.nan if v is None or (isinstance(v, (int, float)) and v < 0) else float(v)


def products_to_frame(products: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert Keepa product objects into the table load_keepa() produces from a CSV export."""
    from .loaders import split_codes

    rows = []
    for p in products:
        st = p.get("stats") or {}
        cur, avg = st.get("current"), st.get("avg90")
        bb_now = _num(st.get("buyBoxPrice"))
        bb_now = bb_now / 100 if not math.isnan(bb_now) else _cents(cur, BUY_BOX)
        fba_now, new_now = _cents(cur, NEW_FBA), _cents(cur, NEW)
        ref = p.get("referralFeePercentage")
        if ref is None:
            ref = p.get("referralFeePercent")
        fees = p.get("fbaFees") or {}
        fba_offers = _num(st.get("offerCountFBA"))
        if math.isnan(fba_offers):
            fba_offers = _count(cur, COUNT_NEW_FBA)
        rows.append({
            "asin": (p.get("asin") or "").upper(),
            "title": p.get("title"),
            "brand": p.get("brand"),
            "category": CATEGORY_NAMES.get(p.get("rootCategory"), p.get("rootCategory")),
            "codes": sorted(set(split_codes(",".join(p.get("upcList") or [])))
                            | set(split_codes(",".join(p.get("eanList") or [])))),
            "buybox_current": bb_now,
            "buybox_90d": _cents(avg, BUY_BOX),
            "new_current": fba_now if not math.isnan(fba_now) else new_now,
            "new_90d": _cents(avg, NEW_FBA) if not math.isnan(_cents(avg, NEW_FBA)) else _cents(avg, NEW),
            "amazon_current": _cents(cur, AMAZON),
            "buybox_amazon_pct_90d": 1.0 if st.get("buyBoxIsAmazon") else math.nan,
            "sales_rank": _count(cur, SALES),
            "bought_past_month": _num(p.get("monthlySold")),
            "rank_drops_30d": _num(st.get("salesRankDrops30")),
            "fba_offers": fba_offers,
            "new_offers": _count(cur, COUNT_NEW),
            "referral_pct": (ref / 100 if ref is not None and ref > 1 else (ref if ref else math.nan)),
            "fba_fee": _num(fees.get("pickAndPackFee")) / 100 if fees.get("pickAndPackFee") else math.nan,
            "package_qty": _num(p.get("packageQuantity")),
            "weight_g": _num(p.get("packageWeight")) if p.get("packageWeight") else math.nan,
            "hazmat": bool(p.get("hazardousMaterials")),
            # Star rating (x10 in Keepa) and review count; only present when history was requested
            "rating": _count(cur, RATING) / 10 if _count(cur, RATING) > 0 else math.nan,
            "review_count": _count(cur, COUNT_REVIEWS),
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df[df["asin"].str.len() == 10].drop_duplicates("asin").reset_index(drop=True)
