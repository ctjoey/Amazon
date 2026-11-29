"""Search Amazon one section (sub-category) at a time, aiming at smaller brands.

Whole-category searches only reach the very top sellers, which are mostly big brands that
are gated. Searching each section for products selling 30-500 a month finds smaller brands,
which are more often open to new sellers.

Results wait in results_pending/ (one workbook per section, plus status.json) until they
are added to the master with `python -m sourcing sections --merge`, because the owner may be
editing the master in Google Drive at the same time.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd

# (key, Keepa category id, label) in the order they are searched: best categories first.
SECTIONS: list[tuple[str, int, str]] = [
    ("tools/hvac", 495346, "Tools > HVAC"),
    ("tools/plumbing", 13749581, "Tools > Plumbing"),
    ("tools/electrical", 495266, "Tools > Electrical"),
    ("tools/hardware", 511228, "Tools > Hardware"),
    ("tools/measuring", 553244, "Tools > Measuring & Layout Tools"),
    ("tools/welding", 8106310011, "Tools > Welding & Soldering"),
    ("tools/safety", 3180231, "Tools > Safety & Security"),
    ("tools/power-hand-tools", 328182011, "Tools > Power & Hand Tools"),
    ("office/labels", 490540011, "Office > Labels, Indexes & Stamps"),
    ("office/writing", 1069784, "Office > Writing & Correction Supplies"),
    ("office/desk", 1069514, "Office > Desk Accessories & Organizers"),
    ("office/shipping", 1068972, "Office > Envelopes, Mailers & Shipping"),
    ("office/tape", 1069320, "Office > Tape, Adhesives & Fasteners"),
    ("office/filing", 1069554, "Office > Filing Products"),
    ("office/electronics", 172574, "Office > Office Electronics"),
    ("crafts/beading", 12896081, "Crafts > Beading & Jewelry Making"),
    ("crafts/sewing", 12899091, "Crafts > Sewing"),
    ("crafts/painting", 2747968011, "Crafts > Painting, Drawing & Art Supplies"),
    ("crafts/scrapbooking", 12898821, "Crafts > Scrapbooking & Stamping"),
    ("crafts/knitting", 12897221, "Crafts > Knitting & Crochet"),
    ("crafts/crafting", 378733011, "Crafts > Crafting"),
    ("crafts/model-hobby", 23539912011, "Crafts > Model & Hobby Building"),
    ("crafts/needlework", 2237329011, "Crafts > Needlework"),
    ("crafts/storage", 2237594011, "Crafts > Organization & Storage"),
    ("sports/fishing", 3408951, "Sports > Fishing"),
    ("sports/hunting", 3412851, "Sports > Hunting"),
    ("sports/archery", 3395321, "Sports > Archery"),
    ("sports/camping", 3400371, "Sports > Camping & Hiking"),
    ("sports/fitness", 3407731, "Sports > Exercise & Fitness"),
    ("sports/accessories", 3394801, "Sports > Sports & Outdoor Accessories"),
    ("pets/dogs", 2975312011, "Pets > Dogs"),
    ("pets/cats", 2975241011, "Pets > Cats"),
    ("pets/fish", 2975446011, "Pets > Fish & Aquatic"),
    ("pets/small-animals", 2975520011, "Pets > Small Animals"),
    ("pets/birds", 2975221011, "Pets > Birds"),
    ("pets/reptiles", 2975504011, "Pets > Reptiles & Amphibians"),
    ("pets/horses", 2975481011, "Pets > Horses"),
    ("auto/tools", 15706941, "Automotive > Tools & Equipment"),
    ("auto/rv", 2258019011, "Automotive > RV Parts & Accessories"),
    ("auto/car-care", 15718271, "Automotive > Car Care"),
    ("auto/parts", 15719731, "Automotive > Replacement Parts"),
    ("auto/lights", 15736321, "Automotive > Lights & Bulbs"),
    ("auto/interior", 15857501, "Automotive > Interior Accessories"),
    ("auto/exterior", 15857511, "Automotive > Exterior Accessories"),
    ("auto/motorcycle", 346333011, "Automotive > Motorcycle & Powersports"),
]
PENDING = Path("results_pending")


def _status_path(folder: Path) -> Path:
    return folder / "status.json"


def load_status(folder: Path = PENDING) -> dict:
    p = _status_path(folder)
    return json.loads(p.read_text()) if p.exists() else {}


def save_status(status: dict, folder: Path = PENDING) -> None:
    folder.mkdir(exist_ok=True)
    _status_path(folder).write_text(json.dumps(status, indent=2) + "\n")


def result_file(key: str, folder: Path = PENDING) -> Path:
    return folder / (key.replace("/", "__") + ".xlsx")


def pending_sections(status: dict) -> list[tuple[str, int, str]]:
    return [s for s in SECTIONS if s[0] not in status]


def pending_asins(folder: Path = PENDING) -> set[str]:
    """ASINs already found by section searches that aren't in the master yet."""
    out: set[str] = set()
    for f in folder.glob("*.xlsx"):
        try:
            p = pd.read_excel(f, sheet_name="Products")
        except ValueError:
            continue
        if "ASIN" in p:
            out |= set(p["ASIN"].astype(str).str.strip())
    return out


def label(name: str, a) -> str:
    return (f"Section: {name}; ${a.min_price:.0f}-${a.max_price:.0f}; "
            f"{a.min_monthly_sold}-{a.max_monthly_sold} sold/mo; {a.min_fba}-{a.max_fba} FBA")


def record(status: dict, key: str, products: pd.DataFrame, merged: bool = False) -> None:
    yes = int(products["can_you_sell"].eq("Yes").sum()) if not products.empty else 0
    status[key] = {"searched": date.today().isoformat(), "products": len(products),
                   "you_can_sell": yes, "in_master": merged}
