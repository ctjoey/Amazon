"""Command line entry point.

    python -m sourcing score --supplier pricelist.xlsx --keepa keepa.csv --budget 1000
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import fields
from pathlib import Path

from .loaders import load_keepa, load_supplier, match
from .report import summary_text, write_workbook
from .scoring import Settings, build_plan, score, settings_table


def _pairs(values: list[str] | None) -> dict[str, str]:
    out = {}
    for v in values or []:
        if "=" not in v:
            raise SystemExit(f'Expected field="Header Name", got: {v}')
        k, h = v.split("=", 1)
        out[k.strip()] = h.strip().strip('"')
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="sourcing", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sc = sub.add_parser("score", help="Score a supplier price list against a Keepa export")
    sc.add_argument("--supplier", required=True, help="Supplier price list (.csv/.xlsx)")
    sc.add_argument("--keepa", required=True, help="Keepa Product Viewer export (.csv/.xlsx)")
    sc.add_argument("--budget", type=float, default=1000, help="Total to spend (default 1000)")
    sc.add_argument("--opening-order", type=float, default=0,
                    help="Supplier's minimum first order in $, to warn if the plan is below it")
    sc.add_argument("--out", default=None, help="Output .xlsx (default: <supplier>_scored.xlsx)")
    sc.add_argument("--cost-is-per-case", action="store_true",
                    help="Supplier cost column is per case, not per unit")
    sc.add_argument("--supplier-col", action="append", metavar='FIELD="Header"',
                    help="Point a field at a column, e.g. cost=\"Dealer Net\"")
    sc.add_argument("--keepa-col", action="append", metavar='FIELD="Header"')
    defaults = Settings()
    for f in fields(Settings):
        flag = "--" + f.name.replace("_", "-")
        if f.type in ("bool", bool):
            sc.add_argument(flag, action="store_true", default=getattr(defaults, f.name))
        else:
            caster = int if isinstance(getattr(defaults, f.name), int) else float
            sc.add_argument(flag, type=caster, default=getattr(defaults, f.name),
                            help=f"(default {getattr(defaults, f.name)})")

    a = p.parse_args(argv)
    s = Settings(**{f.name: getattr(a, f.name) for f in fields(Settings)})

    supplier, scols = load_supplier(a.supplier, _pairs(a.supplier_col), a.cost_is_per_case)
    keepa, kcols = load_keepa(a.keepa, _pairs(a.keepa_col))
    print(f"Supplier columns found: {scols}")
    print(f"Keepa columns found:    {sorted(kcols)}")
    missing = [k for k in ("fba_fee", "referral_pct", "bought_past_month", "fba_offers")
               if k not in kcols]
    if missing:
        print(f"Note: Keepa file has no {missing}; estimates will be used for those.")

    matches, unmatched = match(supplier, keepa)
    scored = score(matches, s)
    plan = build_plan(scored, a.budget, s)

    out = Path(a.out) if a.out else Path(a.supplier).with_name(Path(a.supplier).stem + "_scored.xlsx")
    write_workbook(out, plan, scored, unmatched, settings_table(s), a.budget)

    print()
    print(summary_text(len(supplier), scored, len(unmatched), plan, a.budget))
    if a.opening_order and not plan.empty and plan["buy_cost"].sum() < a.opening_order:
        print(f"\nHeads up: plan total ${plan['buy_cost'].sum():,.2f} is below this supplier's "
              f"${a.opening_order:,.0f} opening order. Add items or raise the budget.")
    print(f"\nSaved: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
