"""Column detection for supplier price lists and Keepa exports.

Every supplier names columns differently ("Unit Cost", "Wholesale", "Net Price"...),
so each field has a list of accepted header names. Headers are compared after
lower-casing and stripping everything except letters, digits and '%'.

If a file uses a header that isn't recognized, either add it to the alias list
below or pass it on the command line:  --col cost="Dealer Net"
"""

from __future__ import annotations

import re

import pandas as pd


def norm(header: object) -> str:
    return re.sub(r"[^a-z0-9%]+", "", str(header).lower())


# Supplier price list fields
SUPPLIER_ALIASES: dict[str, list[str]] = {
    "upc": ["upc", "upc code", "upccode", "upc/ean", "ean", "ean code", "gtin", "barcode",
            "item upc", "unit upc", "upc number", "upc #"],
    "asin": ["asin"],
    "sku": ["sku", "item #", "item number", "item no", "item", "vendor sku", "part number",
            "part #", "model", "model #", "product code", "item code", "style"],
    "description": ["description", "item description", "product description", "product name",
                    "title", "name", "product"],
    "brand": ["brand", "manufacturer", "mfr", "vendor", "brand name"],
    "cost": ["unit cost", "cost", "wholesale", "wholesale price", "wholesale cost", "unit price",
             "net cost", "net price", "your cost", "your price", "dealer cost", "dealer price",
             "price", "cost each", "each"],
    "case_pack": ["case pack", "casepack", "pack", "case qty", "case quantity", "units per case",
                  "master pack", "inner pack", "pack size", "qty per case", "cs pack"],
    "moq": ["moq", "min qty", "minimum", "minimum order", "min order qty", "minimum qty"],
}

# Keepa Product Viewer / Product Finder export fields
KEEPA_ALIASES: dict[str, list[str]] = {
    "asin": ["asin"],
    "title": ["title"],
    "brand": ["brand", "manufacturer"],
    "upc_codes": ["product codes: upc", "upc", "upc list"],
    "ean_codes": ["product codes: ean", "ean", "ean list"],
    "category": ["categories: root", "root category", "category"],
    "buybox_current": ["buy box: current", "buy box current", "buy box price", "buybox"],
    "buybox_90d": ["buy box: 90 days avg.", "buy box: 90 days avg", "buy box 90 days avg"],
    "new_current": ["new: current", "new current", "new price"],
    "new_90d": ["new: 90 days avg.", "new: 90 days avg"],
    "amazon_current": ["amazon: current", "amazon current", "amazon price"],
    "buybox_amazon_pct_90d": ["buy box: % amazon 90 days", "buy box % amazon 90 days"],
    "sales_rank": ["sales rank: current", "sales rank current", "sales rank"],
    "bought_past_month": ["bought in past month", "monthly sold", "bought in past month (amazon)"],
    "rank_drops_30d": ["sales rank: drops last 30 days", "sales rank drops last 30 days"],
    "fba_offers": ["count of retrieved live offers: new, fba", "new fba offer count",
                   "new offer count: fba", "fba offers", "fba sellers"],
    "new_offers": ["new offer count: current", "new offer count", "offers: new", "total offers"],
    "referral_pct": ["referral fee %", "referral fee percent", "referral fee percentage"],
    "fba_fee": ["fba pick&pack fee", "fba pick & pack fee", "fba fee", "fba fees",
                "fba pick and pack fee", "fulfillment fee"],
    # Only "package quantity" means a multipack. "Number of items" is often the count inside
    # one unit (e.g. 100 cotton swabs), so it is deliberately not used here.
    "package_qty": ["package: quantity", "package quantity"],
    "weight_g": ["package: weight (g)", "package weight (g)", "item: weight (g)"],
    "hazmat": ["is hazmat", "hazmat", "hazardous materials"],
}


def detect(df: pd.DataFrame, aliases: dict[str, list[str]],
           overrides: dict[str, str] | None = None) -> dict[str, str]:
    """Return {field: actual_header} for every field we can find in df."""
    by_norm: dict[str, str] = {}
    for h in df.columns:
        by_norm.setdefault(norm(h), h)

    found: dict[str, str] = {}
    used: set[str] = set()
    for field, names in aliases.items():
        if overrides and field in overrides:
            want = norm(overrides[field])
            if want not in by_norm:
                raise ValueError(f'--col {field}="{overrides[field]}" not found. '
                                 f"Headers are: {list(df.columns)}")
            found[field] = by_norm[want]
            used.add(found[field])
            continue
        for name in names:
            h = by_norm.get(norm(name))
            if h is not None and h not in used:
                found[field] = h
                used.add(h)
                break
    return found
