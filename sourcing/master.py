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
    for tab, df in old.items():  # keep any tabs the owner added
        out.setdefault(tab, df)
    _fill_from_amazon(out)
    _write(master, out)
    return counts


NOT_REAL_BRANDS = {"", "(no brand)", "generic", "new", "unbranded", "unknown", "nan"}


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
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        for name, df in tabs.items():
            df.to_excel(w, sheet_name=name, index=False)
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
