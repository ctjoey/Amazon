"""Brand finder: find products that sell well with several FBA sellers and no Amazon offer,
then group them by brand. Multiple FBA sellers on a listing usually means the brand sells
through wholesale/distribution, so these are brands worth contacting.

For each product it also works out the most you could pay per unit and still hit your
ROI target. That's the number to compare against a supplier's price list.
"""

from __future__ import annotations

import math

import pandas as pd

from .amazon_api import NOT_CHECKED, YES
from .keepa_api import CATEGORIES, KeepaClient, products_to_frame
from .scoring import Settings

DEFAULT_CATEGORIES = ["home", "garden", "sports", "tools", "pets"]
SKIP_BRANDS = ("amazon", "generic", "unbranded", "unknown")


def build_selection(categories: list[str], min_price: float, max_price: float,
                    min_monthly_sold: int, min_fba: int, max_fba: int,
                    max_monthly_sold: int | None = None,
                    brands: list[str] | None = None) -> dict:
    """Keepa product finder query. With no categories, all categories are searched;
    with brands, only those brands' products."""
    cats = []
    for c in categories:
        if c.isdigit():
            cats.append(c)
        elif c in CATEGORIES:
            cats.append(str(CATEGORIES[c]))
        else:
            raise ValueError(f"Unknown category '{c}'. Use one of: {', '.join(CATEGORIES)} "
                             "or a numeric Keepa category id.")
    sel = {
        "current_BUY_BOX_SHIPPING_gte": int(min_price * 100),
        "current_BUY_BOX_SHIPPING_lte": int(max_price * 100),
        "monthlySold_gte": int(min_monthly_sold),
        "offerCountFBA_gte": int(min_fba),
        "offerCountFBA_lte": int(max_fba),
        "buyBoxIsAmazon": False,
        "isHazMat": False,
        "singleVariation": True,
        "sort": [["monthlySold", "desc"]],
    }
    if cats:
        sel["rootCategory"] = cats
    if brands:
        sel["brand"] = [b.strip().lower() for b in brands if b.strip()]
    if max_monthly_sold:
        sel["monthlySold_lte"] = int(max_monthly_sold)
    return sel


def max_buy_cost(price: float, referral_pct: float, fba_fee: float, weight_g: float,
                 s: Settings) -> float:
    """Highest unit cost that still meets both min ROI and min profit."""
    if math.isnan(price):
        return math.nan
    ref = max(0.30, price * (referral_pct if not math.isnan(referral_pct) else s.default_referral_pct))
    fba = fba_fee if not math.isnan(fba_fee) else s.default_fba_fee
    inbound = (max(s.inbound_min_per_unit, weight_g / 453.6 * s.inbound_per_lb)
               if not math.isnan(weight_g) and weight_g > 0 else s.inbound_flat_per_unit)
    net = price - ref - fba - inbound - s.prep_per_unit - s.storage_per_unit
    return max(0.0, min(net / (1 + s.min_roi), net - s.min_profit))


def enrich(df: pd.DataFrame, s: Settings) -> pd.DataFrame:
    df = df.copy()
    price = df[["buybox_current", "buybox_90d"]].min(axis=1, skipna=True)
    df["sell_price"] = price.fillna(df["new_current"])
    df["sellers"] = df["fba_offers"].fillna(df["new_offers"])
    df["monthly_sales"] = df["bought_past_month"].fillna(df["rank_drops_30d"])
    df["amazon_sells"] = df["amazon_current"].fillna(0) > 0
    df["your_est_monthly_sales"] = df["monthly_sales"] / (df["sellers"].fillna(0) + 1)
    df["max_unit_cost"] = [max_buy_cost(p, r, f, w, s) for p, r, f, w in
                           zip(df["sell_price"], df["referral_pct"], df["fba_fee"], df["weight_g"])]
    df["max_cost_pct_of_price"] = df["max_unit_cost"] / df["sell_price"]
    df["can_you_sell"] = NOT_CHECKED
    return df


def find_brands(client: KeepaClient, selection: dict, max_products: int,
                s: Settings, buybox: bool = False, amazon=None,
                skip_asins: set[str] | frozenset = frozenset(),
                exclude_categories: tuple[str, ...] = ()) -> tuple[pd.DataFrame, pd.DataFrame]:
    """skip_asins (e.g. ones already in the master) aren't looked up again, which saves
    Keepa tokens. Products in exclude_categories are dropped."""
    asins: list[str] = []
    page = 0
    while len(asins) < max_products:
        got = client.finder(selection, per_page=min(100, max(50, max_products - len(asins))), page=page)
        if not got:
            break
        asins.extend(a for a in got if a not in asins and a not in skip_asins)
        page += 1
        if len(got) < 50:
            break
    asins = asins[:max_products]
    client.log(f"Product finder returned {len(asins)} new ASINs; fetching details...")
    products = lookup_products(client, asins, s, buybox=buybox, amazon=amazon,
                               exclude_categories=exclude_categories)
    return products, brand_table(products)


def lookup_products(client: KeepaClient, asins: list[str], s: Settings, buybox: bool = False,
                    amazon=None, exclude_categories: tuple[str, ...] = (),
                    min_price: float | None = None, max_price: float | None = None,
                    min_monthly_sold: float | None = None, max_monthly_sold: float | None = None,
                    drop=None, drop_big_brands: bool = True) -> pd.DataFrame:
    """Look up ASINs on Keepa, drop ones you shouldn't buy (Amazon sells it, hazmat, generic
    brand, skipped category, outside the price/sales limits) and ask Amazon about the rest."""
    if not asins:
        return pd.DataFrame()
    products = enrich(products_to_frame(client.products(asins, by="asin", buybox=buybox)), s)
    if products.empty:
        return products
    keep = (~products["amazon_sells"] & ~products["hazmat"].astype(bool)
            & products["brand"].fillna("").str.strip().ne("")
            & ~products["brand"].fillna("").str.lower().str.contains("|".join(SKIP_BRANDS))
            & ~products["category"].astype(str).isin(exclude_categories))
    if min_price is not None:
        keep &= products["sell_price"] >= min_price
    if max_price is not None:
        keep &= products["sell_price"] <= max_price
    if min_monthly_sold is not None:
        keep &= products["monthly_sales"].fillna(0) >= min_monthly_sold
    if max_monthly_sold is not None:
        keep &= products["monthly_sales"].fillna(0) <= max_monthly_sold
    if drop is not None:  # extra rule from the caller: True = leave the product out
        keep &= ~drop(products).astype(bool)
    from .origin import is_amazon_only  # brands already found to be Amazon-only Chinese stores
    keep &= ~products["brand"].map(is_amazon_only)
    products = products[keep].sort_values("monthly_sales", ascending=False).reset_index(drop=True)
    if amazon is not None and not products.empty:
        client.log(f"Asking Amazon whether you can sell {len(products)} products...")
        products["can_you_sell"] = products["asin"].map(amazon.check_many(products["asin"]))
    if drop_big_brands and not products.empty:
        products = without_big_brands(products, "brand", "can_you_sell")
    return products


def without_big_brands(df: pd.DataFrame, brand_col: str, sell_col: str) -> pd.DataFrame:
    """Leave out big national brands (see big_brands.py), except products you can already sell."""
    from .big_brands import is_big_brand
    big = df[brand_col].map(is_big_brand)
    can = df[sell_col].astype(str).eq(YES) if sell_col in df else False
    return df[~big | can].reset_index(drop=True)


def brand_table(products: pd.DataFrame) -> pd.DataFrame:
    if products.empty:
        return pd.DataFrame()
    g = products.groupby(products["brand"].str.strip(), sort=False)
    brands = pd.DataFrame({
        "products_found": g.size(),
        "products_you_can_sell": g["can_you_sell"].agg(
            lambda c: int((c == YES).sum()) if (c != NOT_CHECKED).any() else None),
        "total_monthly_sales": g["monthly_sales"].sum(),
        "your_est_monthly_sales": g["your_est_monthly_sales"].sum(),
        "median_price": g["sell_price"].median(),
        "median_sellers": g["sellers"].median(),
        "median_max_cost_pct": g["max_cost_pct_of_price"].median(),
        "categories": g["category"].agg(lambda c: ", ".join(sorted({str(x) for x in c if pd.notna(x)}))),
        "top_products": g.apply(lambda d: " | ".join(
            f"{a} ${p:.2f}" for a, p in zip(d["asin"].head(3), d["sell_price"].head(3).fillna(0))),
            include_groups=False),
    })
    brands.index.name = "brand"
    return brands.sort_values("your_est_monthly_sales", ascending=False).reset_index()
