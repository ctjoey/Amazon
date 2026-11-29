"""Read supplier price lists and Keepa exports into clean, standard tables."""

from __future__ import annotations

import math
import re
from pathlib import Path

import pandas as pd

from .columns import KEEPA_ALIASES, SUPPLIER_ALIASES, detect

_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


def read_table(path: str | Path) -> pd.DataFrame:
    """Read CSV/TSV/XLSX as text so barcodes keep their leading zeros."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in (".xlsx", ".xlsm", ".xls"):
        df = pd.read_excel(p, dtype=str)
    elif suffix in (".tsv", ".txt"):
        df = pd.read_csv(p, dtype=str, sep="\t", encoding_errors="replace")
    else:
        df = pd.read_csv(p, dtype=str, sep=None, engine="python", encoding_errors="replace")
    df.columns = [str(c).strip() for c in df.columns]
    return df.dropna(how="all")


def to_number(value: object) -> float:
    """'$ 24.99' -> 24.99, '1,234' -> 1234, '50+' -> 50, '-' / '' -> NaN."""
    if value is None:
        return math.nan
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "")
    if s in ("", "-", "--", "n/a", "N/A", "nan", "None"):
        return math.nan
    m = _NUM_RE.search(s)
    return float(m.group()) if m else math.nan


def to_pct(value: object) -> float:
    """'15 %' -> 0.15, '0.15' -> 0.15."""
    n = to_number(value)
    if math.isnan(n):
        return n
    return n / 100 if n > 1 else n


def to_bool(value: object) -> bool:
    return str(value).strip().lower() in ("yes", "y", "true", "1", "x")


def barcode_key(value: object) -> str:
    """Normalize UPC/EAN/GTIN so 012345678905, 12345678905 and 0012345678905 all match.

    Also repairs codes Excel turned into scientific notation ('8.12345E+11').
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    s = str(value).strip()
    if re.fullmatch(r"\d+(\.\d+)?[eE]\+\d+", s):
        s = str(int(float(s)))
    elif re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]
    digits = re.sub(r"\D", "", s)
    return digits.lstrip("0")


def lookup_code(value: object) -> str:
    """Barcode in the form Keepa expects: 12-digit UPC or 13-digit EAN (zeros restored)."""
    k = barcode_key(value)
    if len(k) < 6:
        return ""
    return k.zfill(12) if len(k) <= 12 else k.zfill(13)[-13:] if len(k) <= 14 else ""


def split_codes(value: object) -> list[str]:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return []
    parts = re.split(r"[,;|\s]+", str(value))
    return [k for k in (barcode_key(p) for p in parts) if len(k) >= 6]


def load_supplier(path: str | Path, overrides: dict[str, str] | None = None,
                  cost_is_per_case: bool = False) -> tuple[pd.DataFrame, dict[str, str]]:
    raw = read_table(path)
    cols = detect(raw, SUPPLIER_ALIASES, overrides)
    if "cost" not in cols:
        raise ValueError(f"Couldn't find a cost column in {path}. Headers: {list(raw.columns)}. "
                         'Tell me which one with --supplier-col cost="Header Name"')
    if "upc" not in cols and "asin" not in cols:
        raise ValueError(f"Couldn't find a UPC/EAN or ASIN column in {path}. "
                         f"Headers: {list(raw.columns)}")

    def col(field: str) -> pd.Series:
        return raw[cols[field]] if field in cols else pd.Series([None] * len(raw), index=raw.index)

    out = pd.DataFrame({
        "supplier_row": range(2, len(raw) + 2),  # spreadsheet row number (header is row 1)
        "sku": col("sku"),
        "description": col("description"),
        "supplier_brand": col("brand"),
        "upc": col("upc"),
        "upc_key": col("upc").map(barcode_key),
        "supplier_asin": col("asin").fillna("").astype(str).str.strip().str.upper(),
        "unit_cost": col("cost").map(to_number),
        "case_pack": col("case_pack").map(to_number),
        "moq": col("moq").map(to_number),
    })
    out["case_pack"] = out["case_pack"].where(out["case_pack"] >= 1, 1).fillna(1).astype(int)
    out["moq"] = out["moq"].where(out["moq"] >= 1, 0).fillna(0).astype(int)
    if cost_is_per_case:
        out["unit_cost"] = out["unit_cost"] / out["case_pack"]
    out = out[out["unit_cost"].notna() & (out["unit_cost"] > 0)]
    return out.reset_index(drop=True), cols


def load_keepa(path: str | Path,
               overrides: dict[str, str] | None = None) -> tuple[pd.DataFrame, dict[str, str]]:
    raw = read_table(path)
    cols = detect(raw, KEEPA_ALIASES, overrides)
    if "asin" not in cols:
        raise ValueError(f"{path} doesn't look like a Keepa export (no ASIN column).")

    def col(field: str, conv=None) -> pd.Series:
        s = raw[cols[field]] if field in cols else pd.Series([None] * len(raw), index=raw.index)
        return s.map(conv) if conv else s

    codes = [sorted(set(a) | set(b)) for a, b in
             zip(col("upc_codes", split_codes), col("ean_codes", split_codes))]

    out = pd.DataFrame({
        "asin": col("asin").fillna("").astype(str).str.strip().str.upper(),
        "title": col("title"),
        "brand": col("brand"),
        "category": col("category"),
        "codes": codes,
        "buybox_current": col("buybox_current", to_number),
        "buybox_90d": col("buybox_90d", to_number),
        "new_current": col("new_current", to_number),
        "new_90d": col("new_90d", to_number),
        "amazon_current": col("amazon_current", to_number),
        "buybox_amazon_pct_90d": col("buybox_amazon_pct_90d", to_pct),
        "sales_rank": col("sales_rank", to_number),
        "bought_past_month": col("bought_past_month", to_number),
        "rank_drops_30d": col("rank_drops_30d", to_number),
        "fba_offers": col("fba_offers", to_number),
        "new_offers": col("new_offers", to_number),
        "referral_pct": col("referral_pct", to_pct),
        "fba_fee": col("fba_fee", to_number),
        "package_qty": col("package_qty", to_number),
        "weight_g": col("weight_g", to_number),
        "hazmat": col("hazmat", to_bool) if "hazmat" in cols else False,
    })
    out = out[out["asin"].str.len() == 10]
    return out.reset_index(drop=True), cols


def match(supplier: pd.DataFrame, keepa: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Join supplier rows to Amazon listings by ASIN or barcode.

    One barcode can map to several listings (single, 2-pack, bundle), so a supplier
    row may produce several matches. Returns (matches, unmatched_supplier_rows).
    """
    by_code: dict[str, list[int]] = {}
    for i, codes in enumerate(keepa["codes"]):
        for c in codes:
            by_code.setdefault(c, []).append(i)
    by_asin = {a: i for i, a in enumerate(keepa["asin"])}

    pairs: list[tuple[int, int, str]] = []
    for si, row in supplier.iterrows():
        hits: dict[int, str] = {}
        if row["supplier_asin"] in by_asin:
            hits[by_asin[row["supplier_asin"]]] = "ASIN"
        if row["upc_key"]:
            for ki in by_code.get(row["upc_key"], []):
                hits.setdefault(ki, "UPC/EAN")
        for ki, how in hits.items():
            pairs.append((si, ki, how))

    if not pairs:
        return pd.DataFrame(), supplier.copy()

    s_idx, k_idx, how = zip(*pairs)
    left = supplier.iloc[list(s_idx)].reset_index(drop=True)
    right = keepa.iloc[list(k_idx)].reset_index(drop=True)
    matches = pd.concat([left, right], axis=1)
    matches["matched_by"] = list(how)
    unmatched = supplier.drop(index=sorted(set(s_idx))).reset_index(drop=True)
    return matches, unmatched
