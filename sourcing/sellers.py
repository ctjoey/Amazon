"""Seller storefronts: find more products by looking at what other sellers carry.

1. Start from products you're approved to sell (the master's "Yes" products).
2. Ask Keepa who wins the buy box on them (FBA sellers only, not Amazon).
3. Sellers who show up on several of your products most likely buy wholesale, so pull
   their storefronts (every ASIN they list).
4. ASINs that several of those sellers carry are the best leads: look them up, drop ones
   you shouldn't buy, and ask Amazon whether you can sell each one.

Token cost: about 3 per starting product, 10 per seller storefront, 1 per product looked up.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pandas as pd

from .amazon_api import YES
from .keepa_api import KeepaClient

AMAZON_SELLER_IDS = {"ATVPDKIKX0DER", "A2L77EE7U53NWQ"}  # Amazon.com, Amazon Warehouse
# Store brands you can only buy at retail (Home Depot, Costco): their sellers are retail
# arbitrage sellers, so they make poor starting points.
RETAIL_ONLY_BRANDS = ("ecosmart", "commercial electric", "kirkland signature", "husky",
                      "glacier bay", "hdx", "home decorators collection", "member's mark",
                      "great value", "mainstays", "up&up", "amazon basics")
NOT_REAL_BRANDS = {"", "(no brand)", "generic", "new", "unbranded", "unknown", "nan"}


def seed_asins(master: str | Path, exclude_categories: tuple[str, ...] = (),
               exclude_brands: tuple[str, ...] = RETAIL_ONLY_BRANDS,
               per_brand: int = 3) -> list[str]:
    """ASINs you're approved to sell (Amazon said Yes, or Approved = Yes in the master), at most
    per_brand per brand (best sellers first) so one big brand doesn't crowd out the rest."""
    p = pd.read_excel(master, sheet_name="Products")
    yes = p["Can You Sell?"].astype(str).str.startswith(YES)
    if "Approved" in p:
        yes = yes | p["Approved"].astype(str).str.strip().str.lower().eq("yes")
    brand = p["Brand"].astype(str).str.strip().str.lower()
    cat = p["Category"].astype(str) if "Category" in p else pd.Series("", index=p.index)
    keep = (yes & ~cat.isin(exclude_categories) & ~brand.isin(NOT_REAL_BRANDS)
            & ~brand.isin([b.lower() for b in exclude_brands]))
    d = p[keep].assign(_b=brand[keep], _s=pd.to_numeric(
        p.loc[keep, "Your Est. Sales/Mo"] if "Your Est. Sales/Mo" in p else 0, errors="coerce"))
    d = d.sort_values("_s", ascending=False).groupby("_b", sort=False).head(per_brand)
    return list(dict.fromkeys(d["ASIN"].astype(str).str.strip()))


def is_import_brand(brand) -> bool:
    """Brand names in Japanese/Chinese/Korean script: products imported from abroad, which
    US wholesalers don't carry."""
    return any(ord(ch) > 0x2E80 for ch in str(brand or ""))


def buybox_sellers(products: list[dict], min_won_pct: float = 5.0) -> pd.DataFrame:
    """One row per (ASIN, seller) for FBA sellers who won at least min_won_pct of the buy box."""
    rows = []
    for p in products:
        stats = (p.get("stats") or {}).get("buyBoxStats") or {}
        for sid, st in stats.items():
            if sid in AMAZON_SELLER_IDS or not st.get("isFBA"):
                continue
            won = st.get("percentageWon") or 0
            if won >= min_won_pct:
                rows.append({"asin": p.get("asin"), "seller_id": sid, "pct_won": won})
    return pd.DataFrame(rows, columns=["asin", "seller_id", "pct_won"])


def rank_sellers(bb: pd.DataFrame) -> pd.DataFrame:
    """Sellers ordered by how many of your products they win the buy box on."""
    if bb.empty:
        return pd.DataFrame(columns=["seller_id", "your_products", "avg_pct_won"])
    g = bb.groupby("seller_id")
    out = pd.DataFrame({"your_products": g["asin"].nunique(), "avg_pct_won": g["pct_won"].mean()})
    return out.sort_values(["your_products", "avg_pct_won"], ascending=False).reset_index()


def _brand_counts(stats) -> list[tuple[str, int]]:
    out = []
    for b in stats or []:
        if isinstance(b, dict) and (b.get("brand") or b.get("name")):
            out.append((str(b.get("brand") or b.get("name")), int(b.get("productCount") or 0)))
    return out


def store_type(stats) -> str:
    """'single brand' (likely the brand's own account), 'importer' (mostly foreign-script
    brands) or 'multi brand' (a reseller worth learning from)."""
    counts = _brand_counts(stats)
    total = sum(c for _, c in counts)
    if not total:
        return "unknown"
    if counts[0][1] / total >= 0.7:
        return "single brand"
    if sum(c for b, c in counts if is_import_brand(b)) / total >= 0.3:
        return "importer"
    return "multi brand"


def _top_brands(stats) -> str:
    names = []
    for b in stats or []:
        if isinstance(b, dict):
            name = b.get("brand") or b.get("name")
            count = b.get("productCount") or b.get("productCountWithAmazonOffer")
            if name:
                names.append(f"{name} ({count})" if count else str(name))
        elif b:
            names.append(str(b))
    return ", ".join(names[:10])


def storefront_row(sid: str, info: dict, your_products: int) -> dict:
    size = info.get("totalStorefrontAsins")
    size = size[-1] if isinstance(size, list) and size else (len(info.get("asinList") or []))
    return {
        "Seller ID": sid,
        "Seller Name": info.get("sellerName") or "",
        "Business Name": info.get("businessName") or "",
        "Your Products They Sell": your_products,
        "Storefront Size": size,
        "Rating %": info.get("currentRating"),
        "Ratings": info.get("currentRatingCount"),
        "Store Type": store_type(info.get("sellerBrandStatistics")),
        "Top Brands": _top_brands(info.get("sellerBrandStatistics")),
        "Storefront Link": f"https://www.amazon.com/s?me={sid}",
    }


def candidate_asins(storefronts: dict[str, list[str]], skip: set[str], max_products: int) -> list[str]:
    """ASINs from the storefronts, most widely carried first, leaving out ones in skip."""
    counts = Counter(a for asins in storefronts.values() for a in dict.fromkeys(asins))
    ranked = sorted((a for a in counts if a not in skip), key=lambda a: -counts[a])
    return ranked[:max_products]


def find_from_sellers(client: KeepaClient, seeds: list[str], n_sellers: int, max_products: int,
                      skip: set[str], max_storefront: int = 20000) -> tuple[pd.DataFrame, list[str]]:
    """Returns (sellers table, candidate ASINs). Only multi-brand resellers' storefronts are
    used: single-brand stores are usually the brand itself, importers sell foreign products,
    and storefronts bigger than max_storefront are giant resellers whose lists are noise."""
    client.log(f"Finding the buy box sellers on {len(seeds)} of your approved products...")
    ranked = rank_sellers(buybox_sellers(client.products(seeds, by="asin", buybox=True)))
    rows, stores = [], {}
    for _, r in ranked.head(n_sellers).iterrows():
        info = client.seller(r["seller_id"], storefront=True)
        row = storefront_row(r["seller_id"], info, int(r["your_products"]))
        rows.append(row)
        if (row["Storefront Size"] and row["Storefront Size"] <= max_storefront
                and row["Store Type"] in ("multi brand", "unknown")):
            stores[r["seller_id"]] = [a.upper() for a in (info.get("asinList") or [])]
        client.log(f"  {row['Seller Name'] or r['seller_id']}: {row['Storefront Size']} products "
                   f"({client.tokens_left} tokens left)")
    return pd.DataFrame(rows), candidate_asins(stores, skip | set(seeds), max_products)


# --- Storefront stalking (2026-12-01): Keepa's product finder can filter by seller, so one
# query (~10 tokens) returns only the products in a seller's store that meet the owner's
# rules, instead of looking up every product in the store.

def storefront_matches(client: KeepaClient, seller_id: str, selection: dict,
                       pages: int = 1) -> list[str]:
    """ASINs that seller has an offer on and that match the finder selection."""
    out: list[str] = []
    for page in range(pages):
        got = client.finder({**selection, "sellerIds": [seller_id]}, per_page=100, page=page)
        out += got
        if len(got) < 100:
            break
    return list(dict.fromkeys(a.upper() for a in out))


def seller_info(client: KeepaClient, seller_ids: list[str]) -> dict[str, dict]:
    """Basic seller details (name, address, rating), 1 token per seller, 100 per request."""
    out: dict[str, dict] = {}
    ids = list(dict.fromkeys(seller_ids))
    for i in range(0, len(ids), 100):
        got = client._get("seller", {"domain": client.domain, "seller": ",".join(ids[i:i + 100])})
        out.update(got.get("sellers") or {})
    return out


def country(info: dict) -> str:
    addr = info.get("address") or []
    return str(addr[-1]).upper() if addr else ""


def discover_sellers(client: KeepaClient, asins: list[str], skip: set[str],
                     min_won_pct: float = 5.0) -> pd.DataFrame:
    """New FBA sellers who win the buy box on these products, with name and country."""
    bb = buybox_sellers(client.products(asins, by="asin", buybox=True), min_won_pct)
    ranked = rank_sellers(bb[~bb["seller_id"].isin(skip)])
    if ranked.empty:
        return ranked
    info = seller_info(client, ranked["seller_id"].tolist())
    ranked["Seller Name"] = ranked["seller_id"].map(lambda s: (info.get(s) or {}).get("sellerName") or "")
    ranked["Country"] = ranked["seller_id"].map(lambda s: country(info.get(s) or {}))
    ranked["Rating %"] = ranked["seller_id"].map(lambda s: (info.get(s) or {}).get("currentRating"))
    ranked["Ratings"] = ranked["seller_id"].map(lambda s: (info.get(s) or {}).get("currentRatingCount"))
    return ranked
