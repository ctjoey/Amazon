"""Master brand-leads workbook: every brand finder result in one place.

Each new finder workbook is added to the master. Rows get a "Date Added" and a "Search"
column. A brand or product (ASIN) that is already in the master is not added again, so
its original Date Added stays. Rows and extra columns already in the master (for example
notes the owner typed in) are kept as they are.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .amazon_api import NOT_CHECKED, RESTRICTED, YES
from .report import _FMT, _HEADER_FILL, BRAND_COLS, FINDER_PRODUCT_COLS

TABS = {"Brands": ("Brand", BRAND_COLS), "Products": ("ASIN", FINDER_PRODUCT_COLS)}
# Columns the owner fills in (Yes/No dropdowns), placed right after the Brand column.
TRACKING = {"Brands": ["Approved", "Restricted", "Contacted"],
            "Products": ["Approved", "Restricted"]}


def _key(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.lower()


def add_to_master(master: str | Path, new_file: str | Path, search: str,
                  added_on: str | None = None) -> dict[str, int]:
    """Add one finder workbook to the master. Returns how many new rows each tab got."""
    master, added_on = Path(master), added_on or date.today().isoformat()
    new = pd.read_excel(new_file, sheet_name=None)
    old = pd.read_excel(master, sheet_name=None) if master.exists() else {}
    out, counts = {}, {}
    for tab, (key, _) in TABS.items():
        if tab not in new:
            raise ValueError(f"{new_file} has no '{tab}' tab; is it a brand finder file?")
        n = new[tab].copy()
        n.insert(0, "Search", search)
        n.insert(0, "Date Added", added_on)
        o = old.get(tab, pd.DataFrame(columns=n.columns))
        if key in o.columns:
            n = n[~_key(n[key]).isin(set(_key(o[key])))]
        n = n[~_key(n[key]).duplicated()]
        cols = list(o.columns) + [c for c in n.columns if c not in o.columns]
        out[tab] = _with_tracking(pd.concat([o, n], ignore_index=True)[cols], tab)
        counts[tab] = len(n)
    if "Sellers" in new:  # seller storefront search results
        out["Sellers"], counts["Sellers"] = _merge_sellers(old.get("Sellers"), new["Sellers"],
                                                           added_on)
    for tab, df in old.items():  # keep any tabs the owner added
        out.setdefault(tab, df)
    _fill_from_amazon(out)
    _write(master, out)
    return counts


SKIP_CATEGORIES = ("health", "beauty")  # owner doesn't sell these
APPLY_TAB = "Apply To Sell"
APPLY_COLS = [("Rank", "0"), ("Brand", None), ("Applied?", None),
              ("Products Needing Approval", "0"), ("Your Est. Sales/Mo", "0"),
              ("Median Price", "$"), ("Median Max Pay %", "%"), ("Categories", None),
              ("Best ASIN to Apply With", None), ("Its Sell Price", "$"),
              ("Its Max You Can Pay", "$"), ("Apply Link", None)]
APPLY_URL = "https://sellercentral.amazon.com/product-search/search?q={}"
BUY_TAB = "Buy First"
BUY_COLS = [("Rank", "0"), ("Brand", None), ("Notes", None),
            ("Products You Can Sell", "0"), ("Your Est. Sales/Mo", "0"),
            ("Median Price", "$"), ("Median Max Pay %", "%"), ("Categories", None),
            ("Best ASIN", None), ("Its Sell Price", "$"), ("Its Max You Can Pay", "$"),
            ("Top Products", None), ("Amazon Link", None)]
AMAZON_URL = "https://www.amazon.com/dp/{}"
MIN_SELL_PRICE = 12.0
# Suppliers tab: brands/companies to contact, researched by Claude, tracked by the owner.
SUPPLIERS_TAB = "Suppliers"
SUPPLIER_FMT = [("Typical Amazon Price", "$"), ("Your Max Cost", "$"), ("Max Cost % of Price", "%")]
SUPPLIER_STATUS = '"Not contacted,Contacted,Replied,Price list received,Account open,Not a fit"'
# Columns the owner fills in on the generated tabs; kept (by brand) when a tab is rebuilt,
# along with any column the owner adds (e.g. a minimum-order column).
OWNER_COLS = {APPLY_TAB: ["Applied?"], BUY_TAB: ["Notes"]}
CAP_SALES_PER_PRODUCT = 500  # one huge listing shouldn't decide the ranking
MIN_MAX_PAY_PCT = 0.25       # skip products where you'd have to buy below 25% of price
NOT_REAL_BRANDS = {"", "(no brand)", "generic", "new", "unbranded", "unknown", "nan"}


SELLER_COLS = ["Seller ID", "Seller Name", "Business Name", "Your Products They Sell",
               "Storefront Size", "Store Type", "Rating %", "Ratings", "Top Brands", "Storefront Link",
               "Date Added", "Notes"]


def _merge_sellers(old: pd.DataFrame | None, new: pd.DataFrame, added_on: str):
    """Add sellers not already on the Sellers tab; existing rows and notes stay as they are."""
    old = old if old is not None else pd.DataFrame(columns=SELLER_COLS)
    new = new.copy()
    new["Date Added"] = added_on
    if "Notes" not in new:
        new["Notes"] = ""
    if "Seller ID" in old.columns:
        new = new[~_key(new["Seller ID"]).isin(set(_key(old["Seller ID"])))]
    cols = list(old.columns) + [c for c in SELLER_COLS if c not in old.columns]
    return pd.concat([old, new], ignore_index=True).reindex(columns=cols), len(new)


def known_asins(master: str | Path) -> set[str]:
    """ASINs already in the master, so a new search doesn't pay to look them up again."""
    master = Path(master)
    if not master.exists():
        return set()
    p = pd.read_excel(master, sheet_name="Products")
    return set(p["ASIN"].astype(str).str.strip()) if "ASIN" in p else set()


def approved_brands(master: str | Path, exclude_categories: tuple[str, ...] = ()) -> list[str]:
    """Brands with at least one product you can sell (Amazon said Yes, or the owner marked
    Approved = Yes), not counting products in exclude_categories. Most-approved first."""
    p = pd.read_excel(master, sheet_name="Products")
    yes = p["Can You Sell?"].astype(str).str.startswith(YES) if "Can You Sell?" in p else False
    if "Approved" in p:
        yes = yes | p["Approved"].astype(str).str.strip().str.lower().eq("yes")
    p = p[yes & ~p.get("Category", pd.Series("", index=p.index)).astype(str).isin(exclude_categories)]
    brands = p["Brand"].astype(str).str.strip()
    brands = brands[~brands.str.lower().isin(NOT_REAL_BRANDS)]
    return list(brands.value_counts().index)


def apply_list(tabs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Brands worth asking Amazon to approve you for, best first. Uses products Amazon says
    need approval (not "not eligible", not brands closed to applications), skips health and
    beauty, big national brands (big_brands.py) and brands you're already approved for.
    Keeps the owner's "Applied?" answers."""
    p = tabs.get("Products", pd.DataFrame())
    cols = [c for c, _ in APPLY_COLS]
    need = {"Brand", "ASIN", "Can You Sell?", "Your Est. Sales/Mo", "Sell Price", "Max You Can Pay"}
    if p.empty or not need <= set(p.columns):
        return pd.DataFrame(columns=cols)
    cs = p["Can You Sell?"].astype(str)
    asks = cs.eq("No - approval required") | (
        cs.str.startswith("Restricted - brand approval")
        & ~cs.str.contains("not accepting|owner-only|other", case=False))
    brand = p["Brand"].astype(str).str.strip()
    approved = set(_key(pd.Series(approved_brands_from(p))))
    cat = p["Category"].astype(str) if "Category" in p else pd.Series("", index=p.index)
    price = pd.to_numeric(p["Sell Price"], errors="coerce")
    pay = pd.to_numeric(p["Max You Can Pay"], errors="coerce")
    from .big_brands import is_big_brand
    from .origin import is_amazon_only
    keep = (asks & ~cat.isin(SKIP_CATEGORIES) & ~brand.str.lower().isin(NOT_REAL_BRANDS)
            & ~_key(brand).isin(approved) & (pay / price >= MIN_MAX_PAY_PCT)
            & ~brand.map(is_big_brand) & ~brand.map(is_amazon_only))
    d = p[keep].assign(_brand=brand[keep], _price=price[keep], _pay=pay[keep],
                       _sales=pd.to_numeric(p.loc[keep, "Your Est. Sales/Mo"], errors="coerce")
                       .fillna(0).clip(upper=CAP_SALES_PER_PRODUCT), _cat=cat[keep])
    if d.empty:
        return pd.DataFrame(columns=cols)
    d = d.sort_values("_sales", ascending=False)
    g = d.groupby(_key(d["_brand"]), sort=False)
    best = g.head(1).set_index(_key(g.head(1)["_brand"]))
    out = pd.DataFrame({
        "Brand": best["_brand"],
        "Products Needing Approval": g.size(),
        "Your Est. Sales/Mo": g["_sales"].sum(),
        "Median Price": g["_price"].median(),
        "Median Max Pay %": (g["_pay"].median() / g["_price"].median()),
        "Categories": g["_cat"].agg(lambda c: ", ".join(sorted(set(c)))),
        "Best ASIN to Apply With": best["ASIN"].astype(str).str.strip(),
        "Its Sell Price": best["_price"],
        "Its Max You Can Pay": best["_pay"],
    })
    out["Apply Link"] = out["Best ASIN to Apply With"].map(APPLY_URL.format)
    out = out.sort_values("Your Est. Sales/Mo", ascending=False).reset_index(drop=True)
    out["Rank"] = range(1, len(out) + 1)
    return _carry_owner_cols(out, tabs.get(APPLY_TAB), APPLY_TAB, cols)


def buy_list(tabs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Brands you can already sell, best first: where to look for suppliers. Uses products
    Amazon said Yes to (or the owner marked Approved), skips health and beauty, products under
    $12 and ones where you'd have to buy below 25% of the price. Keeps the owner's columns."""
    p = tabs.get("Products", pd.DataFrame())
    cols = [c for c, _ in BUY_COLS]
    need = {"Brand", "ASIN", "Can You Sell?", "Your Est. Sales/Mo", "Sell Price", "Max You Can Pay"}
    if p.empty or not need <= set(p.columns):
        return pd.DataFrame(columns=cols)
    yes = p["Can You Sell?"].astype(str).str.startswith(YES)
    if "Approved" in p:
        yes = yes | p["Approved"].astype(str).str.strip().str.lower().eq("yes")
    brand = p["Brand"].astype(str).str.strip()
    cat = p["Category"].astype(str) if "Category" in p else pd.Series("", index=p.index)
    price = pd.to_numeric(p["Sell Price"], errors="coerce")
    pay = pd.to_numeric(p["Max You Can Pay"], errors="coerce")
    from .origin import is_amazon_only
    keep = (yes & ~cat.isin(SKIP_CATEGORIES) & ~brand.str.lower().isin(NOT_REAL_BRANDS)
            & (price >= MIN_SELL_PRICE) & (pay / price >= MIN_MAX_PAY_PCT)
            & ~brand.map(is_amazon_only))
    d = p[keep].assign(_brand=brand[keep], _price=price[keep], _pay=pay[keep],
                       _sales=pd.to_numeric(p.loc[keep, "Your Est. Sales/Mo"], errors="coerce")
                       .fillna(0).clip(upper=CAP_SALES_PER_PRODUCT), _cat=cat[keep])
    if d.empty:
        return pd.DataFrame(columns=cols)
    d = d.sort_values("_sales", ascending=False)
    g = d.groupby(_key(d["_brand"]), sort=False)
    best = g.head(1).set_index(_key(g.head(1)["_brand"]))
    out = pd.DataFrame({
        "Brand": best["_brand"],
        "Products You Can Sell": g.size(),
        "Your Est. Sales/Mo": g["_sales"].sum(),
        "Median Price": g["_price"].median(),
        "Median Max Pay %": (g["_pay"].median() / g["_price"].median()),
        "Categories": g["_cat"].agg(lambda c: ", ".join(sorted(set(c)))),
        "Best ASIN": best["ASIN"].astype(str).str.strip(),
        "Its Sell Price": best["_price"],
        "Its Max You Can Pay": best["_pay"],
        "Top Products": g.apply(lambda x: " | ".join(
            f"{a} ${pr:.2f} (pay <= ${pa:.2f})" for a, pr, pa in
            zip(x["ASIN"].astype(str).head(5), x["_price"].head(5), x["_pay"].head(5))),
            include_groups=False),
    })
    out["Amazon Link"] = out["Best ASIN"].map(AMAZON_URL.format)
    out = out.sort_values("Your Est. Sales/Mo", ascending=False).reset_index(drop=True)
    out["Rank"] = range(1, len(out) + 1)
    return _carry_owner_cols(out, tabs.get(BUY_TAB), BUY_TAB, cols)


def _carry_owner_cols(out: pd.DataFrame, old: pd.DataFrame | None, tab: str,
                      cols: list[str]) -> pd.DataFrame:
    """Copy what the owner typed on the old tab onto the rebuilt one, matched by brand:
    the tab's owner columns plus any column the owner added. Added columns go right after
    the owner columns. Brands that dropped off the list are dropped."""
    owner = OWNER_COLS[tab]
    extra = ([c for c in old.columns if c not in cols and not str(c).startswith("Unnamed")]
             if old is not None and "Brand" in old.columns else [])
    for c in owner + extra:
        vals = ({} if old is None or c not in old.columns or "Brand" not in old.columns else
                dict(zip(_key(old["Brand"]), old[c])))
        out[c] = _key(out["Brand"]).map(vals)
        out[c] = out[c].astype(object).where(out[c].notna(), "")
    at = cols.index(owner[-1]) + 1
    return out[cols[:at] + extra + cols[at:]]


def approved_brands_from(p: pd.DataFrame) -> list[str]:
    yes = p["Can You Sell?"].astype(str).str.startswith(YES)
    if "Approved" in p:
        yes = yes | p["Approved"].astype(str).str.strip().str.lower().eq("yes")
    return list(p.loc[yes, "Brand"].astype(str).str.strip().unique())


def _blank(s: pd.Series) -> pd.Series:
    return s.isna() | s.astype(str).str.strip().eq("")


def _fill_from_amazon(tabs: dict[str, pd.DataFrame]) -> None:
    """Fill blank Approved/Restricted cells from Amazon's answer. Never overwrites a value."""
    p = tabs.get("Products")
    if p is None or "Can You Sell?" not in p.columns:
        return
    cs = p["Can You Sell?"].astype(str)
    for col, if_yes, if_restricted in (("Approved", "Yes", "No"), ("Restricted", "No", "Yes")):
        if col in p.columns:
            blank = _blank(p[col])
            p[col] = p[col].astype(object)
            p.loc[blank & cs.eq(YES), col] = if_yes
            p.loc[blank & cs.isin(RESTRICTED), col] = if_restricted
    b = tabs.get("Brands")
    if b is None or "Brand" not in p.columns:
        return
    checked = p[cs.eq(YES) | cs.isin(RESTRICTED)]
    any_yes = checked.groupby(_key(checked["Brand"]))["Can You Sell?"].agg(lambda c: (c == YES).any())
    brand = _key(b["Brand"]).map(any_yes)
    for col, if_yes, if_restricted in (("Approved", "Yes", "No"), ("Restricted", "No", "Yes")):
        if col in b.columns:
            blank = _blank(b[col])
            b[col] = b[col].astype(object)
            b.loc[blank & brand.eq(True), col] = if_yes
            b.loc[blank & brand.eq(False), col] = if_restricted


def check_master(master: str | Path, amazon, recheck: bool = False) -> dict[str, int]:
    """Ask Amazon about master products not checked yet (or all, with recheck)."""
    master = Path(master)
    tabs = pd.read_excel(master, sheet_name=None)
    p = tabs["Products"]
    if "Can You Sell?" not in p.columns:
        p["Can You Sell?"] = NOT_CHECKED
    p["Can You Sell?"] = p["Can You Sell?"].astype(object)
    todo = p.index if recheck else p.index[_blank(p["Can You Sell?"])
                                           | p["Can You Sell?"].eq(NOT_CHECKED)]
    answers = amazon.check_many(p.loc[todo, "ASIN"])
    p.loc[todo, "Can You Sell?"] = p.loc[todo, "ASIN"].astype(str).str.strip().map(answers)
    _fill_from_amazon(tabs)
    _write(master, tabs)
    got = p.loc[todo, "Can You Sell?"]
    return {"checked": len(todo), "yes": int(got.eq(YES).sum()),
            "restricted": int(got.isin(RESTRICTED).sum())}


def _with_tracking(df: pd.DataFrame, tab: str) -> pd.DataFrame:
    """Add any missing tracking columns after Brand; leave existing ones where they are."""
    pos = list(df.columns).index("Brand") + 1 if "Brand" in df.columns else len(df.columns)
    for c in TRACKING[tab]:
        if c not in df.columns:
            df.insert(pos, c, "")
        pos = list(df.columns).index(c) + 1
    return df


def add_tracking_columns(master: str | Path) -> None:
    """Add the tracking columns to an existing master without adding any rows."""
    tabs = pd.read_excel(master, sheet_name=None)
    _write(Path(master), {k: _with_tracking(v, k) if k in TRACKING else v
                          for k, v in tabs.items()})


def _write(path: Path, tabs: dict[str, pd.DataFrame]) -> None:
    if "Products" in tabs:
        old = {t: tabs.get(t, _old_tab(path, t)) for t in (BUY_TAB, APPLY_TAB)}
        tabs = {k: v for k, v in tabs.items() if k not in old}
        tabs[BUY_TAB] = buy_list({**tabs, BUY_TAB: old[BUY_TAB]})
        tabs[APPLY_TAB] = apply_list({**tabs, APPLY_TAB: old[APPLY_TAB]})
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        for name, df in tabs.items():
            df.to_excel(w, sheet_name=name, index=False)
            if name == APPLY_TAB:
                _format_list(w.sheets[name], df, APPLY_COLS,
                             {"Applied?": '"Yes,No,Approved,Denied,Needs invoice"'})
            if name == BUY_TAB:
                _format_list(w.sheets[name], df, BUY_COLS, {})
            if name == SUPPLIERS_TAB:
                _format_list(w.sheets[name], df, SUPPLIER_FMT, {"Status": SUPPLIER_STATUS})
            if name not in TABS:
                continue
            fmt = {h: f for _, h, f in TABS[name][1]}
            ws = w.sheets[name]
            ws.freeze_panes = "A2"
            for i, h in enumerate(df.columns, start=1):
                cell = ws.cell(row=1, column=i)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = _HEADER_FILL
                cell.alignment = Alignment(wrap_text=True, vertical="center")
                wide = h in ("Title", "Top Products")
                ws.column_dimensions[get_column_letter(i)].width = (
                    40 if wide else max(10, min(len(str(h)) + 2, 22)))
                if fmt.get(h) in _FMT:
                    for row in range(2, ws.max_row + 1):
                        ws.cell(row=row, column=i).number_format = _FMT[fmt[h]]
            for h in TRACKING[name]:
                if h in df.columns:
                    col = get_column_letter(list(df.columns).index(h) + 1)
                    dv = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
                    dv.add(f"{col}2:{col}{max(ws.max_row, 1) + 2000}")
                    ws.add_data_validation(dv)
                    ws.column_dimensions[col].width = 12
            ws.auto_filter.ref = ws.dimensions


def _old_tab(path: Path, tab: str) -> pd.DataFrame | None:
    try:
        return pd.read_excel(path, sheet_name=tab)
    except (FileNotFoundError, ValueError):
        return None


def _format_list(ws, df: pd.DataFrame, colfmt, dropdowns: dict[str, str]) -> None:
    fmt = dict(colfmt)
    ws.freeze_panes = "C2"
    for i, h in enumerate(df.columns, start=1):
        cell = ws.cell(row=1, column=i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = _HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        col = get_column_letter(i)
        ws.column_dimensions[col].width = {"Brand": 26, "Apply Link": 60, "Amazon Link": 36,
                                           "Categories": 18, "Rank": 6, "Notes": 30,
                                           "Top Products": 60}.get(h, 13)
        if fmt.get(h) in _FMT:
            for row in range(2, ws.max_row + 1):
                ws.cell(row=row, column=i).number_format = _FMT[fmt[h]]
        if h in dropdowns:
            dv = DataValidation(type="list", formula1=dropdowns[h], allow_blank=True)
            dv.add(f"{col}2:{col}{ws.max_row + 500}")
            ws.add_data_validation(dv)
    ws.auto_filter.ref = ws.dimensions
