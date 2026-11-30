"""Spot Amazon-only Chinese brands (owner's rule, 2026-11-30: leave them out, they can't be
bought wholesale).

A brand's name doesn't tell you this, but who wins the sales does: if one seller wins most of
the buy box on the brand's product and that seller's business address is in China or Hong
Kong, it's the brand's own store. Results are kept in owner_data/brand_origin.json so each
brand is checked once.

Cost: about 3 Keepa tokens per brand (one product with buy box data) plus 1 per seller.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ORIGIN_FILE = Path("owner_data/brand_origin.json")
CHINA = {"CN", "HK"}
MIN_WON_PCT = 50.0


def _key(brand) -> str:
    return re.sub(r"\s+", " ", str(brand or "").replace("‎", "").strip().lower())


def load(path: Path = ORIGIN_FILE) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def save(data: dict, path: Path = ORIGIN_FILE) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + "\n")


_CACHE: dict | None = None


def is_amazon_only(brand, data: dict | None = None) -> bool:
    global _CACHE
    if data is None:
        if _CACHE is None:
            _CACHE = load()
        data = _CACHE
    return bool((data.get(_key(brand)) or {}).get("amazon_only"))


def verdict(won_pct: float | None, country: str | None) -> bool:
    return bool(won_pct is not None and won_pct >= MIN_WON_PCT and (country or "").upper() in CHINA)


def top_seller(product: dict) -> tuple[str | None, float | None, int]:
    stats = (product.get("stats") or {}).get("buyBoxStats") or {}
    if not stats:
        return None, None, 0
    sid, st = max(stats.items(), key=lambda kv: kv[1].get("percentageWon") or 0)
    return sid, st.get("percentageWon"), len(stats)


def check_brands(client, brand_asins: dict[str, str], data: dict, path: Path = ORIGIN_FILE,
                 batch: int = 50) -> dict:
    """brand_asins: {brand name: one ASIN of that brand}. Updates and saves `data` as it goes."""
    todo = [(b, a) for b, a in brand_asins.items() if _key(b) not in data and a]
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        prods = {p.get("asin"): p for p in client.products([a for _, a in chunk], by="asin",
                                                           buybox=True)}
        tops = {b: top_seller(prods.get(a) or {}) for b, a in chunk}
        sids = sorted({t[0] for t in tops.values() if t[0]})
        sellers = {}
        for j in range(0, len(sids), 100):
            got = client._get("seller", {"domain": client.domain, "seller": ",".join(sids[j:j + 100])})
            sellers.update(got.get("sellers") or {})
        for b, a in chunk:
            sid, won, n = tops[b]
            info = sellers.get(sid) or {}
            addr = info.get("address") or []
            country = addr[-1] if addr else None
            data[_key(b)] = {"brand": b, "asin": a, "top_seller": sid,
                             "seller_name": info.get("sellerName"), "won_pct": won,
                             "sellers": n, "country": country,
                             "amazon_only": verdict(won, country)}
        save(data, path)
        client.log(f"Checked {min(i + batch, len(todo))}/{len(todo)} brands "
                   f"({sum(v['amazon_only'] for v in data.values())} Amazon-only so far, "
                   f"{client.tokens_left} tokens left)")
    return data
