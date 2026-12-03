"""Profit, ROI, sales-speed and buy-quantity math for each supplier-item / Amazon-listing match."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import pandas as pd


@dataclass
class Settings:
    # Costs you pay per unit besides the supplier price
    inbound_per_lb: float = 0.50        # shipping to Amazon warehouse, per pound
    inbound_min_per_unit: float = 0.30  # floor for very light items
    inbound_flat_per_unit: float = 0.75 # used when weight is unknown
    prep_per_unit: float = 0.00         # labels/poly bags if you pay a prep center
    storage_per_unit: float = 0.15      # rough monthly FBA storage allowance
    default_referral_pct: float = 0.15  # Amazon's commission when Keepa doesn't say
    default_fba_fee: float = 4.50       # pick & pack fee when Keepa doesn't say
    sales_tax_pct: float = 0.0          # 0 if you have a resale certificate

    # What counts as a good buy
    min_roi: float = 0.30
    min_profit: float = 2.50            # owner rule B6 (2026-12-03)
    min_monthly_sales: float = 10       # whole listing, all sellers combined
    max_fba_offers: int = 20
    allow_amazon_seller: bool = False
    allow_hazmat: bool = False
    min_rating: float = 4.0             # rule B8: skip under 4.0 stars, flag under 4.2
    flag_rating: float = 4.2
    default_return_rate: float = 0.05   # rule B8: expected returns by category (see RETURN_RATES)

    # How much to buy
    target_days: int = 45               # buy enough to sell out in about this many days
    max_days: int = 90                  # skip if one case would take longer than this to sell
    max_share_per_item: float = 0.35    # don't put more than this share of the budget in one item


# Rule B8 (owner, 2026-12-03): expected return rate by Amazon root category. Each return is
# counted as losing the item cost plus the FBA fee (worst case: the unit comes back unsellable).
RETURN_RATES = {
    "grocery": 0.02,
    "electronics": 0.10, "cell phones": 0.10, "computers": 0.10, "clothing": 0.10,
}


def return_rate(category) -> float | None:
    return RETURN_RATES.get(str(category).lower()) if category is not None else None


def _first(*values: float) -> float:
    for v in values:
        if v is not None and not (isinstance(v, float) and math.isnan(v)):
            return float(v)
    return math.nan


def _sell_price(r: pd.Series) -> float:
    """Conservative: the lower of the current Buy Box and its 90-day average."""
    bb = [v for v in (r["buybox_current"], r["buybox_90d"]) if not pd.isna(v) and v > 0]
    if bb:
        return min(bb)
    nw = [v for v in (r["new_current"], r["new_90d"]) if not pd.isna(v) and v > 0]
    return min(nw) if nw else math.nan


def score(matches: pd.DataFrame, s: Settings) -> pd.DataFrame:
    if matches.empty:
        return matches
    df = matches.copy()
    rows = []
    for _, r in df.iterrows():
        flags: list[str] = []
        fails: list[str] = []

        qty = int(r["package_qty"]) if not pd.isna(r["package_qty"]) and r["package_qty"] > 1 else 1
        if qty > 1:
            flags.append(f"Listing is a {qty}-pack: cost uses {qty} units")
        cost = r["unit_cost"] * qty * (1 + s.sales_tax_pct)

        price = _sell_price(r)
        if pd.isna(r["referral_pct"]):
            ref_pct = s.default_referral_pct
            flags.append("Referral % estimated")
        else:
            ref_pct = r["referral_pct"]
        if pd.isna(r["fba_fee"]):
            fba_fee = s.default_fba_fee
            flags.append("FBA fee estimated")
        else:
            fba_fee = r["fba_fee"]

        if not pd.isna(r["weight_g"]) and r["weight_g"] > 0:
            inbound = max(s.inbound_min_per_unit, r["weight_g"] / 453.6 * s.inbound_per_lb)
        else:
            inbound = s.inbound_flat_per_unit

        if pd.isna(price):
            referral = profit = roi = margin = returns = math.nan
            fails.append("No Amazon price")
        else:
            referral = max(0.30, price * ref_pct)
            rr = return_rate(r.get("category"))
            if rr is None:
                rr = s.default_return_rate
            returns = rr * (cost + fba_fee)
            profit = (price - referral - fba_fee - inbound - s.prep_per_unit - s.storage_per_unit
                      - returns - cost)
            roi = profit / cost if cost else math.nan
            margin = profit / price if price else math.nan

        # Sales speed: Amazon's "bought in past month", else rank drops as a lower-bound proxy
        monthly = _first(r["bought_past_month"], r["rank_drops_30d"])
        if pd.isna(r["bought_past_month"]) and not pd.isna(r["rank_drops_30d"]):
            flags.append("Sales estimated from rank drops")
        sellers = _first(r["fba_offers"], r["new_offers"])
        amazon_sells = (not pd.isna(r["amazon_current"]) and r["amazon_current"] > 0) or \
                       (not pd.isna(r["buybox_amazon_pct_90d"]) and r["buybox_amazon_pct_90d"] > 0.2)

        if pd.isna(monthly):
            your_monthly = math.nan
            fails.append("No sales data")
        else:
            # Assume you split sales evenly with the other sellers; Amazon takes a big share.
            share_div = (0 if pd.isna(sellers) else sellers) + 1
            your_monthly = monthly / share_div * (0.5 if amazon_sells else 1)

        if amazon_sells:
            flags.append("Amazon sells this")
            if not s.allow_amazon_seller:
                fails.append("Amazon is a seller")
        if r["hazmat"]:
            flags.append("Hazmat")
            if not s.allow_hazmat:
                fails.append("Hazmat")
        rating = r.get("rating", math.nan)
        if not pd.isna(rating):
            if rating < s.min_rating:
                fails.append(f"Rating {rating:.1f} < {s.min_rating:.1f} stars")
            elif rating < s.flag_rating:
                flags.append(f"Rating {rating:.1f} stars (watch returns)")
        if not pd.isna(sellers) and sellers > s.max_fba_offers:
            fails.append(f"{int(sellers)} sellers (max {s.max_fba_offers})")
        if not pd.isna(roi) and roi < s.min_roi:
            fails.append(f"ROI {roi:.0%} < {s.min_roi:.0%}")
        if not pd.isna(profit) and profit < s.min_profit:
            fails.append(f"Profit ${profit:.2f} < ${s.min_profit:.2f}")
        if not pd.isna(monthly) and monthly < s.min_monthly_sales:
            fails.append(f"Only ~{monthly:.0f} sales/mo")
        if not pd.isna(r["buybox_current"]) and not pd.isna(r["buybox_90d"]) and \
                r["buybox_current"] > r["buybox_90d"] * 1.2:
            flags.append("Price spiked above 90-day avg")

        # Buy quantity, in supplier units, rounded up to whole cases and at least the MOQ
        case = int(r["case_pack"])
        min_units = max(case, int(r["moq"]))
        if not pd.isna(your_monthly) and your_monthly > 0:
            want_listings = your_monthly * s.target_days / 30
            want_units = max(min_units, math.ceil(want_listings * qty / case) * case)
            days_for_min = (min_units / qty) / your_monthly * 30
            if days_for_min > s.max_days:
                fails.append(f"One case/MOQ takes ~{days_for_min:.0f} days to sell")
        else:
            want_units = min_units
            days_for_min = math.nan

        listings_to_send = want_units // qty
        rows.append({
            "sell_price": price,
            "listing_units": qty,
            "your_cost_per_listing": cost,
            "referral_fee": referral,
            "fba_fee_used": fba_fee,
            "inbound_ship": inbound,
            "returns_allowance": returns,
            "profit_per_sale": profit,
            "roi": roi,
            "margin": margin,
            "listing_monthly_sales": monthly,
            "sellers": sellers,
            "amazon_sells": amazon_sells,
            "your_est_monthly_sales": your_monthly,
            "your_est_monthly_profit": (profit * your_monthly
                                        if not pd.isna(profit) and not pd.isna(your_monthly) else math.nan),
            "suggested_units": want_units,
            "suggested_order_cost": want_units * r["unit_cost"] * (1 + s.sales_tax_pct),
            "suggested_listings_to_send": listings_to_send,
            "suggested_profit": (profit * listings_to_send if not pd.isna(profit) else math.nan),
            "min_units": min_units,
            "days_to_sell_min": days_for_min,
            "passes": not fails,
            "fail_reasons": "; ".join(fails),
            "notes": "; ".join(flags),
        })
    out = pd.concat([df.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    return out.sort_values(["passes", "your_est_monthly_profit"], ascending=[False, False],
                           na_position="last").reset_index(drop=True)


def build_plan(scored: pd.DataFrame, budget: float, s: Settings) -> pd.DataFrame:
    """Pick the best passing items that fit the budget.

    Each supplier item is used once (its best listing). Items are taken in order of
    expected monthly profit. Each gets its suggested quantity, trimmed to whole cases
    so no item uses more than max_share_per_item of the budget (but never below one
    case / the MOQ, if that still fits what's left).
    """
    if scored.empty:
        return scored
    ok = scored[scored["passes"]].copy()
    if ok.empty:
        return ok
    ok = ok.sort_values("your_est_monthly_profit", ascending=False)
    ok = ok.drop_duplicates(subset=["supplier_row"], keep="first")

    chosen = []
    left = budget
    cap = budget * s.max_share_per_item
    for _, r in ok.iterrows():
        unit = r["unit_cost"] * (1 + s.sales_tax_pct)
        case = int(r["case_pack"])
        allowed = min(left, cap)
        units = min(int(r["suggested_units"]), int(allowed // (unit * case)) * case)
        if units < r["min_units"]:
            units = int(r["min_units"])
            if units * unit > left:
                continue
        row = r.copy()
        row["buy_units"] = units
        row["buy_cost"] = units * unit
        row["buy_listings"] = units // r["listing_units"]
        row["expected_profit"] = row["buy_listings"] * r["profit_per_sale"]
        row["est_days_to_sell"] = (row["buy_listings"] / r["your_est_monthly_sales"] * 30
                                   if r["your_est_monthly_sales"] else math.nan)
        chosen.append(row)
        left -= row["buy_cost"]
    return pd.DataFrame(chosen).reset_index(drop=True)


def settings_table(s: Settings) -> pd.DataFrame:
    return pd.DataFrame(list(asdict(s).items()), columns=["setting", "value"])
