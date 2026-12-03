"""Write results to a formatted Excel workbook and print a short summary."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# (column, header, format)  format: "$" money, "%" percent, "0" integer, "0.0" one decimal, "" text
PLAN_COLS = [
    ("sku", "Supplier SKU", ""), ("description", "Description", ""), ("upc", "UPC", ""),
    ("asin", "ASIN", ""), ("title", "Amazon Title", ""),
    ("unit_cost", "Unit Cost", "$"), ("case_pack", "Case Pack", "0"),
    ("buy_units", "Buy Units", "0"), ("buy_cost", "Order Cost", "$"),
    ("sell_price", "Sell Price", "$"), ("profit_per_sale", "Profit / Sale", "$"),
    ("roi", "ROI", "%"), ("buy_listings", "Units to Send", "0"),
    ("expected_profit", "Expected Profit", "$"), ("est_days_to_sell", "Est. Days to Sell", "0"),
    ("sellers", "Sellers", "0"), ("listing_monthly_sales", "Listing Sales/Mo", "0"),
    ("notes", "Notes", ""),
]

ALL_COLS = [
    ("passes", "Passes?", ""), ("fail_reasons", "Why Not", ""),
    ("sku", "Supplier SKU", ""), ("description", "Description", ""), ("upc", "UPC", ""),
    ("matched_by", "Matched By", ""), ("asin", "ASIN", ""), ("title", "Amazon Title", ""),
    ("brand", "Brand", ""), ("category", "Category", ""),
    ("unit_cost", "Unit Cost", "$"), ("listing_units", "Units per Listing", "0"),
    ("your_cost_per_listing", "Cost per Sale", "$"), ("sell_price", "Sell Price", "$"),
    ("referral_fee", "Referral Fee", "$"), ("fba_fee_used", "FBA Fee", "$"),
    ("inbound_ship", "Inbound Ship", "$"), ("returns_allowance", "Returns Allowance", "$"),
    ("rating", "Stars", "0.0"), ("profit_per_sale", "Profit / Sale", "$"),
    ("roi", "ROI", "%"), ("margin", "Margin", "%"),
    ("sales_rank", "Sales Rank", "0"), ("listing_monthly_sales", "Listing Sales/Mo", "0"),
    ("sellers", "Sellers", "0"), ("amazon_sells", "Amazon Sells?", ""),
    ("your_est_monthly_sales", "Your Est. Sales/Mo", "0.0"),
    ("your_est_monthly_profit", "Your Est. Profit/Mo", "$"),
    ("case_pack", "Case Pack", "0"), ("moq", "MOQ", "0"),
    ("suggested_units", "Suggested Units", "0"), ("suggested_order_cost", "Suggested Cost", "$"),
    ("days_to_sell_min", "Days to Sell 1 Case", "0"), ("notes", "Notes", ""),
]

UNMATCHED_COLS = [
    ("supplier_row", "Row in Price List", "0"), ("sku", "Supplier SKU", ""),
    ("description", "Description", ""), ("upc", "UPC", ""), ("unit_cost", "Unit Cost", "$"),
]

_FMT = {"$": '"$"#,##0.00', "%": "0%", "0": "#,##0", "0.0": "0.0"}
_HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
_PASS_FILL = PatternFill("solid", fgColor="E2EFDA")


def _sheet(writer: pd.ExcelWriter, name: str, df: pd.DataFrame, cols) -> None:
    present = [(c, h, f) for c, h, f in cols if c in df.columns]
    out = df[[c for c, _, _ in present]].copy() if not df.empty else pd.DataFrame(
        columns=[c for c, _, _ in present])
    out.columns = [h for _, h, _ in present]
    out.to_excel(writer, sheet_name=name, index=False)
    ws = writer.sheets[name]
    ws.freeze_panes = "A2"
    for i, (c, h, f) in enumerate(present, start=1):
        cell = ws.cell(row=1, column=i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = _HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        width = (40 if c in ("title", "description", "notes", "fail_reasons", "top_products")
                 else max(10, min(len(h) + 2, 22)))
        ws.column_dimensions[get_column_letter(i)].width = width
        if f in _FMT:
            for row in range(2, ws.max_row + 1):
                ws.cell(row=row, column=i).number_format = _FMT[f]
    if "passes" in df.columns and not df.empty:
        for row, passed in enumerate(df["passes"], start=2):
            if passed:
                for col in range(1, len(present) + 1):
                    ws.cell(row=row, column=col).fill = _PASS_FILL
    ws.auto_filter.ref = ws.dimensions


def write_workbook(path: str | Path, plan: pd.DataFrame, scored: pd.DataFrame,
                   unmatched: pd.DataFrame, settings: pd.DataFrame, budget: float) -> None:
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        _sheet(w, "Buy Plan", plan, PLAN_COLS)
        ws = w.sheets["Buy Plan"]
        n = ws.max_row + 2
        total = float(plan["buy_cost"].sum()) if not plan.empty else 0.0
        profit = float(plan["expected_profit"].sum()) if not plan.empty else 0.0
        for i, (label, val) in enumerate([("Budget", budget), ("Order total", total),
                                          ("Left over", budget - total),
                                          ("Expected profit", profit)]):
            ws.cell(row=n + i, column=1, value=label).font = Font(bold=True)
            ws.cell(row=n + i, column=2, value=val).number_format = _FMT["$"]
        _sheet(w, "All Matches", scored, ALL_COLS)
        _sheet(w, "Not on Amazon", unmatched, UNMATCHED_COLS)
        settings.to_excel(w, sheet_name="Settings", index=False)


def summary_text(supplier_n: int, scored: pd.DataFrame, unmatched_n: int,
                 plan: pd.DataFrame, budget: float) -> str:
    passed = int(scored["passes"].sum()) if not scored.empty else 0
    lines = [
        f"Supplier items read:        {supplier_n}",
        f"Matched to Amazon listings: {supplier_n - unmatched_n} items "
        f"({len(scored)} listings)",
        f"Listings that pass filters: {passed}",
        "",
    ]
    if plan.empty:
        lines.append("No items fit the filters and budget. See the 'All Matches' sheet, "
                     "column 'Why Not'.")
        if not scored.empty:
            top = scored["fail_reasons"].str.split("; ").explode()
            top = top[top != ""].str.replace(r"\d[\d.,$%]*", "#", regex=True).value_counts().head(5)
            if not top.empty:
                lines.append("Most common reasons: " + ", ".join(f"{k} ({v})" for k, v in top.items()))
        return "\n".join(lines)
    total = plan["buy_cost"].sum()
    profit = plan["expected_profit"].sum()
    lines.append(f"BUY PLAN  (budget ${budget:,.0f})")
    lines.append(f"{'SKU':<14}{'Units':>6}{'Cost':>10}{'Profit/ea':>11}{'ROI':>6}{'Days':>6}  Title")
    for _, r in plan.iterrows():
        title = str(r.get("title") or r.get("description") or "")[:45]
        days = "" if pd.isna(r["est_days_to_sell"]) else f"{r['est_days_to_sell']:.0f}"
        lines.append(f"{str(r.get('sku') or '')[:13]:<14}{int(r['buy_units']):>6}"
                     f"{r['buy_cost']:>10,.2f}{r['profit_per_sale']:>11,.2f}"
                     f"{r['roi']:>6.0%}{days:>6}  {title}")
    lines.append(f"Order total ${total:,.2f}   Expected profit ${profit:,.2f}   "
                 f"ROI {profit / total:.0%}" if total else "")
    return "\n".join(lines)


BRAND_COLS = [
    ("brand", "Brand", ""), ("products_found", "Products Found", "0"),
    ("products_you_can_sell", "Products You Can Sell", "0"),
    ("total_monthly_sales", "Total Sales/Mo (all sellers)", "0"),
    ("your_est_monthly_sales", "Your Est. Sales/Mo", "0"),
    ("median_price", "Median Price", "$"), ("median_sellers", "Median FBA Sellers", "0"),
    ("median_max_cost_pct", "Max Cost as % of Price", "%"),
    ("categories", "Categories", ""), ("top_products", "Top Products", ""),
]

FINDER_PRODUCT_COLS = [
    ("brand", "Brand", ""), ("asin", "ASIN", ""), ("title", "Title", ""),
    ("category", "Category", ""), ("sell_price", "Sell Price", "$"),
    ("max_unit_cost", "Max You Can Pay", "$"), ("monthly_sales", "Sales/Mo (all sellers)", "0"),
    ("sellers", "FBA Sellers", "0"), ("your_est_monthly_sales", "Your Est. Sales/Mo", "0.0"),
    ("sales_rank", "Sales Rank", "0"), ("fba_fee", "FBA Fee", "$"),
    ("can_you_sell", "Can You Sell?", ""),
]


def write_finder_workbook(path, brands: pd.DataFrame, products: pd.DataFrame,
                          criteria: pd.DataFrame) -> None:
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        _sheet(w, "Brands", brands, BRAND_COLS)
        _sheet(w, "Products", products, FINDER_PRODUCT_COLS)
        criteria.to_excel(w, sheet_name="Search Criteria", index=False)
