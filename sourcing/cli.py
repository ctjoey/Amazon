"""Ace Home & Outdoors sourcing tools.

  python -m sourcing tokens
      Check that the Keepa key works and how many tokens you have.

  python -m sourcing score --supplier pricelist.xlsx --keepa-api --budget 1000
      Score a supplier price list. Amazon data comes straight from Keepa's API
      (or use --keepa export.csv for a file you exported from Keepa).

  python -m sourcing find --categories home garden --max-products 200
      Find brands whose products sell well with several FBA sellers and no Amazon
      offer: the brands worth asking for a wholesale account. Results are also added
      to master_brand_leads.xlsx (with a Date Added column) unless you pass --no-master.

  python -m sourcing sellers
      Find more products from the storefronts of sellers who sell the same products you're
      approved for. Results go into the master (Products, Brands and a Sellers tab).

  python -m sourcing sections --run 4
      Search the next 4 sections (sub-categories) on the list for smaller brands' products.
      Results wait in results_pending/ until `sections --merge` adds them to the master.
      `sections --list` shows progress.

  python -m sourcing amazon
      Check that the Amazon seller connection works (needs the SPAPI_* settings).

  python -m sourcing check
      Ask Amazon which products in the master sheet you can sell, and fill in the
      Approved / Restricted columns that are still blank.

  python -m sourcing master --add brand_leads.xlsx --search "my label"
      Add an existing brand finder workbook to the master workbook.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import fields
from datetime import date
from pathlib import Path

import pandas as pd

from .loaders import load_keepa, load_supplier, match
from .report import summary_text, write_finder_workbook, write_workbook
from .scoring import Settings, build_plan, score, settings_table


def _pairs(values: list[str] | None) -> dict[str, str]:
    out = {}
    for v in values or []:
        if "=" not in v:
            raise SystemExit(f'Expected field="Header Name", got: {v}')
        k, h = v.split("=", 1)
        out[k.strip()] = h.strip().strip('"')
    return out


def _add_settings(parser: argparse.ArgumentParser) -> None:
    g = parser.add_argument_group("profit and buying rules")
    defaults = Settings()
    for f in fields(Settings):
        flag = "--" + f.name.replace("_", "-")
        if f.type in ("bool", bool):
            g.add_argument(flag, action="store_true", default=getattr(defaults, f.name))
        else:
            caster = int if isinstance(getattr(defaults, f.name), int) else float
            g.add_argument(flag, type=caster, default=getattr(defaults, f.name),
                           help=f"(default {getattr(defaults, f.name)})")


def _settings(a: argparse.Namespace) -> Settings:
    return Settings(**{f.name: getattr(a, f.name) for f in fields(Settings)})


def _client():
    from .keepa_api import KeepaClient
    return KeepaClient()


def _amazon(a):
    """Amazon seller-account client if it's set up (and not turned off), else None."""
    from .amazon_api import AmazonClient, configured
    if getattr(a, "amazon", True) and configured():
        return AmazonClient()
    return None


def cmd_tokens(a) -> int:
    st = _client().token_status()
    rate = st.get("refillRate")
    print(f"Keepa key works. Tokens left: {st.get('tokensLeft')}  "
          f"Refill: {rate} tokens/minute (~{(rate or 0) * 60:,} per hour)")
    return 0


def _cached_lookup(client, codes, asins, buybox, cache: Path) -> list:
    """Look up UPCs/ASINs 100 at a time, saving each batch to a cache file so a stopped
    run picks up where it left off."""
    import json
    done, prods = set(), []
    if cache.exists():
        for line in cache.read_text().splitlines():
            if line.strip():
                d = json.loads(line)
                done.update(d["items"])
                prods += d["products"]
        print(f"Resuming: {len(done)} already looked up (cache {cache})")
    for by, items in (("code", codes), ("asin", asins)):
        todo = [i for i in dict.fromkeys(items) if i not in done]
        for start in range(0, len(todo), 100):
            batch = todo[start:start + 100]
            got = client.products(batch, by=by, buybox=buybox)
            with cache.open("a") as f:
                f.write(json.dumps({"items": batch, "products": got}) + "\n")
            prods += got
            print(f"Keepa: {by} {start + len(batch)}/{len(todo)} done "
                  f"({client.tokens_left} tokens left)", flush=True)
    return prods


def cmd_score(a) -> int:
    s = _settings(a)
    supplier, scols = load_supplier(a.supplier, _pairs(a.supplier_col), a.cost_is_per_case)
    print(f"Supplier columns found: {scols}")

    if a.keepa:
        keepa, kcols = load_keepa(a.keepa, _pairs(a.keepa_col))
        print(f"Keepa columns found:    {sorted(kcols)}")
        missing = [k for k in ("fba_fee", "referral_pct", "bought_past_month", "fba_offers")
                   if k not in kcols]
        if missing:
            print(f"Note: Keepa file has no {missing}; estimates will be used for those.")
    else:
        from .keepa_api import products_to_frame
        client = _client()
        from .loaders import lookup_code
        codes = [c for c in (lookup_code(u) for u in supplier["upc"]) if c]
        asins = [x for x in supplier["supplier_asin"] if len(x) == 10]
        per = 3 if a.buybox else 1
        print(f"Looking up {len(codes)} UPCs and {len(asins)} ASINs on Keepa "
              f"(about {(len(codes) + len(asins)) * per} tokens)...")
        prods = _cached_lookup(client, codes, asins, a.buybox, Path(a.cache) if a.cache else (
            Path(a.out or a.supplier).with_suffix(".keepa_cache.jsonl")))
        keepa = products_to_frame(prods)
        if a.save_keepa and not keepa.empty:
            keepa.to_csv(a.save_keepa, index=False)
            print(f"Saved raw Keepa data: {a.save_keepa}")

    matches, unmatched = match(supplier, keepa) if not keepa.empty else (pd.DataFrame(), supplier)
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


def cmd_find(a) -> int:
    from .finder import DEFAULT_CATEGORIES, build_selection, find_brands
    from .master import approved_brands, known_asins
    s = _settings(a)
    exclude = tuple(a.exclude_categories or ())
    brands = list(a.brands or [])
    if a.approved_brands:
        brands += approved_brands(a.approved_brands, exclude)
        if not brands:
            raise ValueError(f"No approved brands found in {a.approved_brands}.")
    if a.categories is None:  # brand searches look in every category unless told otherwise
        a.categories = [] if brands else DEFAULT_CATEGORIES
    bad = [c for c in a.categories if c in exclude]
    if bad:
        raise ValueError(f"{', '.join(bad)} is on the skip list (--exclude-categories).")
    skip = known_asins(a.master) if a.master and not a.include_known else set()
    sel = build_selection(a.categories, a.min_price, a.max_price, a.min_monthly_sold,
                          a.min_fba, a.max_fba, a.max_monthly_sold, brands=brands)
    per = 3 if a.buybox else 1
    sold = (f"{a.min_monthly_sold}-{a.max_monthly_sold or 'no cap'}" if a.max_monthly_sold
            else f"{a.min_monthly_sold}+")
    where = ", ".join(a.categories) or "all categories"
    if brands:
        where = (f"approved brands ({len(brands)})" if a.approved_brands
                 else ", ".join(brands)) + ("" if not a.categories else f" in {where}")
    print(f"Searching Keepa: {where}; ${a.min_price:.0f}-${a.max_price:.0f}; "
          f"{sold} sold/mo; {a.min_fba}-{a.max_fba} FBA sellers; no Amazon offer.")
    if brands:
        print(f"Brands: {', '.join(brands)}")
    if skip:
        print(f"Skipping {len(skip)} products already in {a.master}.")
    print(f"Up to {a.max_products} products, about {a.max_products * per + 10} tokens.")
    amazon = _amazon(a)
    if amazon is None and a.amazon:
        print("Note: 'Can You Sell?' won't be checked; the Amazon seller check isn't set up.")
    products, brands = find_brands(_client(), sel, a.max_products, s, buybox=a.buybox,
                                   amazon=amazon, skip_asins=skip, exclude_categories=exclude)
    if products.empty:
        print("No products matched. Try a wider price range, lower --min-monthly-sold, "
              "or more categories.")
        return 0
    criteria = pd.DataFrame(
        [("searched", where), ("price", f"${a.min_price}-${a.max_price}"),
         ("monthly sold", sold), ("FBA sellers", f"{a.min_fba}-{a.max_fba}"),
         ("target ROI for 'Max You Can Pay'", f"{s.min_roi:.0%}"),
         ("min profit for 'Max You Can Pay'", f"${s.min_profit:.2f}")],
        columns=["criteria", "value"])
    out = Path(a.out)
    write_finder_workbook(out, brands, products, criteria)
    print(f"\n{len(products)} products from {len(brands)} brands. Top brands by your est. sales:")
    for _, b in brands.head(15).iterrows():
        print(f"  {str(b['brand'])[:30]:<31}{int(b['products_found']):>3} products  "
              f"~{b['your_est_monthly_sales']:>5.0f} sales/mo for you  "
              f"median ${b['median_price']:.2f}, pay <= {b['median_max_cost_pct']:.0%} of price"
              + (f", you can sell {int(b['products_you_can_sell'])}"
                 if pd.notna(b.get("products_you_can_sell")) else ""))
    print(f"\nSaved: {out}")
    if a.master:
        from .master import add_to_master
        label = (f"{where}; ${a.min_price:.0f}-${a.max_price:.0f}; "
                 f"{sold} sold/mo; {a.min_fba}-{a.max_fba} FBA")
        n = add_to_master(a.master, out, label)
        print(f"Master: added {n['Brands']} new brands and {n['Products']} new products "
              f"to {a.master}")
    return 0


def cmd_sellers(a) -> int:
    from .finder import brand_table, lookup_products
    from .master import add_to_master, known_asins
    from .sellers import find_from_sellers, is_import_brand, seed_asins
    s = _settings(a)
    exclude = tuple(a.exclude_categories or ())
    seeds = seed_asins(a.master, exclude, per_brand=a.per_brand)[:a.max_seeds]
    if not seeds:
        raise ValueError(f"No approved products in {a.master} to start from.")
    per = 3 if a.buybox else 1
    print(f"Starting from {len(seeds)} products you're approved for. Up to {a.sellers} sellers, "
          f"{a.max_products} products: about {len(seeds) * 3 + a.sellers * 10 + a.max_products * per} tokens.")
    client = _client()
    sellers, asins = find_from_sellers(client, seeds, a.sellers, a.max_products,
                                       known_asins(a.master))
    if sellers.empty:
        print("No FBA sellers found on those products.")
        return 0
    print(f"Looking up {len(asins)} products those sellers carry...")
    amazon = _amazon(a)
    products = lookup_products(client, asins, s, buybox=a.buybox, amazon=amazon,
                               exclude_categories=exclude, min_price=a.min_price,
                               max_price=a.max_price, min_monthly_sold=a.min_monthly_sold,
                               max_monthly_sold=a.max_monthly_sold,
                               drop=lambda df: df["brand"].map(is_import_brand))
    brands = brand_table(products)
    label = f"Seller storefronts ({len(sellers)} sellers)"
    criteria = pd.DataFrame(
        [("searched", label), ("price", f"${a.min_price:.0f}-${a.max_price:.0f}"),
         ("monthly sold", f"{a.min_monthly_sold}-{a.max_monthly_sold or 'no cap'}"), ("skipped categories", ", ".join(exclude))],
        columns=["criteria", "value"])
    out = Path(a.out)
    write_finder_workbook(out, brands, products, criteria)
    with pd.ExcelWriter(out, engine="openpyxl", mode="a") as w:
        sellers.to_excel(w, sheet_name="Sellers", index=False)
    print(f"\nSellers (most of your products first):")
    for _, r in sellers.iterrows():
        print(f"  {str(r['Seller Name'])[:28]:<29} on {r['Your Products They Sell']} of yours, "
              f"{r['Storefront Size']} products, {r['Store Type']}. "
              f"Brands: {str(r['Top Brands'])[:60]}")
    if not products.empty:
        yes = products["can_you_sell"].eq("Yes")
        print(f"\n{len(products)} products from {len(brands)} brands; you can sell {int(yes.sum())}.")
        for _, r in products[yes].head(15).iterrows():
            print(f"  {r['asin']}  {str(r['brand'])[:22]:<23} ${r['sell_price']:.2f}  "
                  f"pay <= ${r['max_unit_cost']:.2f}  ~{r['monthly_sales']:.0f}/mo  {str(r['title'])[:50]}")
    print(f"\nSaved: {out}")
    if a.add_master:
        n = add_to_master(a.master, out, label)
        print(f"Master: added {n['Brands']} new brands, {n['Products']} new products and "
              f"{n.get('Sellers', 0)} new sellers to {a.master}")
    return 0


def cmd_stalk(a) -> int:
    """Storefront stalking: find products in other sellers' stores that meet your rules."""
    from .finder import brand_table, build_selection, lookup_products
    from .master import known_asins
    from .origin import is_amazon_only
    from .sections import pending_asins
    from .sellers import (discover_sellers, is_import_brand, seller_info, storefront_matches,
                          country, AMAZON_SELLER_IDS)
    from .big_brands import is_big_brand
    s = _settings(a)
    client = _client()
    tab = pd.read_excel(a.master, sheet_name="Sellers") if "Sellers" in pd.ExcelFile(a.master).sheet_names else pd.DataFrame()
    known_ids = set(tab["Seller ID"].astype(str)) if not tab.empty else set()
    rows = []
    ids = list(a.seller_ids or [])
    if not ids and not a.discover:
        ids = tab.loc[tab["Store Type"].eq("multi brand"), "Seller ID"].astype(str).tolist()
    if a.discover:
        p = pd.read_excel(a.master, sheet_name="Products")
        brand = p["Brand"].astype(str).str.replace("\u200e", "").str.strip()
        sold = pd.to_numeric(p["Sales/Mo (all sellers)"], errors="coerce")
        fba = pd.to_numeric(p["FBA Sellers"], errors="coerce")
        ok = (sold.ge(30)
              & ~brand.map(is_amazon_only) & ~brand.map(is_big_brand) & ~brand.map(is_import_brand)
              & ~p["Category"].astype(str).isin(a.exclude_categories or ()))
        yes = p["Can You Sell?"].astype(str).str.startswith("Yes")
        ok &= fba.ge(2) & (yes | fba.ge(3))
        seeds = (p[ok].assign(_b=brand[ok], _s=sold[ok], _y=yes[ok])
                 .sort_values(["_y", "_s"], ascending=False)
                 .groupby("_b", sort=False).head(1)["ASIN"].astype(str).head(a.discover).tolist())
        print(f"Finding new sellers on {len(seeds)} products (one per brand, ~3 tokens each)...")
        found = discover_sellers(client, seeds, known_ids | set(ids) | AMAZON_SELLER_IDS)
        found = found[found["Country"].eq("US")].head(a.max_new_sellers)
        print(f"  {len(found)} new US sellers to look at.")
        ids += found["seller_id"].tolist()
        for _, r in found.iterrows():
            rows.append({"Seller ID": r["seller_id"], "Seller Name": r["Seller Name"],
                         "Country": r["Country"], "Rating %": r["Rating %"], "Ratings": r["Ratings"],
                         "Your Products They Sell": int(r["your_products"])})
    ids = list(dict.fromkeys(ids))
    info = seller_info(client, [i for i in ids if i not in {r["Seller ID"] for r in rows}])
    have = {r["Seller ID"] for r in rows}
    for sid in ids:
        if sid not in have:
            i = info.get(sid) or {}
            rows.append({"Seller ID": sid, "Seller Name": i.get("sellerName") or "", "Country": country(i),
                         "Rating %": i.get("currentRating"), "Ratings": i.get("currentRatingCount"),
                         "Your Products They Sell": None})
    sel = build_selection([], a.min_price, a.max_price, a.min_monthly_sold, a.min_fba, a.max_fba,
                          a.max_monthly_sold)
    matches: dict[str, list[str]] = {}
    for r in rows:
        if client.tokens_left is not None and client.tokens_left < a.min_tokens:
            print(f"Stopping: only {client.tokens_left} Keepa tokens left.")
            break
        m = storefront_matches(client, r["Seller ID"], sel, pages=a.pages)
        matches[r["Seller ID"]] = m
        r["Matching Products"] = len(m)
        r["Storefront Link"] = f"https://www.amazon.com/s?me={r['Seller ID']}"
        print(f"  {str(r['Seller Name'])[:30]:<31} {r['Country'] or '??':<3} {len(m)} products match your rules")
    skip = known_asins(a.master) | pending_asins()
    asins = [x for x in dict.fromkeys(x for m in matches.values() for x in m) if x not in skip]
    print(f"Looking up {len(asins)} new products...")
    products = lookup_products(client, asins, s, buybox=False, amazon=_amazon(a),
                               exclude_categories=tuple(a.exclude_categories or ()),
                               min_price=a.min_price, max_price=a.max_price,
                               min_monthly_sold=a.min_monthly_sold, max_monthly_sold=a.max_monthly_sold,
                               drop=lambda df: df["brand"].map(is_import_brand))
    sellers = pd.DataFrame(rows)
    if not products.empty:
        who = {}
        for sid, m in matches.items():
            for x in m:
                who.setdefault(x, []).append(sid)
        yes = products.set_index("asin")["can_you_sell"].eq("Yes")
        sellers["New Products You Can Sell"] = sellers["Seller ID"].map(
            lambda sid: int(sum(yes.get(x, False) for x in matches.get(sid, []))))
    brands = brand_table(products)
    label = f"Storefront stalking ({len(matches)} sellers)"
    criteria = pd.DataFrame(
        [("searched", label), ("price", f"${a.min_price:.0f}-${a.max_price:.0f}"),
         ("monthly sold", f"{a.min_monthly_sold}-{a.max_monthly_sold or 'no cap'}"),
         ("FBA sellers", f"{a.min_fba}-{a.max_fba}")], columns=["criteria", "value"])
    out = Path(a.out)
    out.parent.mkdir(exist_ok=True)
    write_finder_workbook(out, brands, products, criteria)
    with pd.ExcelWriter(out, engine="openpyxl", mode="a") as w:
        sellers.to_excel(w, sheet_name="Sellers", index=False)
    if not products.empty:
        yes = products["can_you_sell"].eq("Yes")
        print(f"\n{len(products)} new products from {len(brands)} brands; you can sell {int(yes.sum())}.")
        for _, r in products[yes].head(25).iterrows():
            print(f"  {r['asin']}  {str(r['brand'])[:22]:<23} ${r['sell_price']:.2f}  "
                  f"pay <= ${r['max_unit_cost']:.2f}  {r['monthly_sales']:.0f}/mo  {str(r['title'])[:50]}")
    print(f"\nSaved: {out} (add it to the master later with: python -m sourcing master --add {out})")
    return 0


def cmd_sections(a) -> int:
    from .finder import build_selection, find_brands
    from .master import add_to_master, known_asins
    from .sections import (SECTIONS, label, load_status, pending_asins, pending_sections,
                           record, result_file, save_status)
    folder = Path(a.folder)
    status = load_status(folder)
    if a.list:
        for key, _, name in SECTIONS:
            st = status.get(key)
            done = (f"searched {st['searched']}: {st['products']} products, "
                    f"{st['you_can_sell']} you can sell" + (", in master" if st.get("in_master") else "")
                    if st else "not searched yet")
            print(f"  {name:<45} {done}")
        print(f"{len(pending_sections(status))} of {len(SECTIONS)} sections left.")
        return 0
    if a.merge:
        n = 0
        for key, st in status.items():
            f = result_file(key, folder)
            if st.get("in_master") or not f.exists():
                continue
            added = add_to_master(a.master, f, st.get("label", key), st.get("searched"))
            print(f"  {key}: added {added['Products']} products, {added['Brands']} brands")
            st["in_master"] = True
            f.unlink()
            n += 1
        save_status(status, folder)
        print(f"Added {n} sections to {a.master}.")
        return 0
    s = _settings(a)
    exclude = tuple(a.exclude_categories or ())
    client, amazon = _client(), _amazon(a)
    skip = known_asins(a.master) | pending_asins(folder)
    todo = pending_sections(status)[:a.run]
    if not todo:
        print("All sections have been searched.")
        return 0
    for key, cid, name in todo:
        left = client.token_status().get("tokensLeft") or 0
        if left < a.max_products + 15 and not a.wait:
            print(f"Stopping: {left} Keepa tokens left, {name} needs about {a.max_products + 15}.")
            break
        print(f"\n== {name}")
        sel = build_selection([], a.min_price, a.max_price, a.min_monthly_sold, a.min_fba,
                              a.max_fba, a.max_monthly_sold)
        sel["categories_include"] = [cid]
        products, brands = find_brands(client, sel, a.max_products, s, amazon=amazon,
                                       skip_asins=skip, exclude_categories=exclude)
        criteria = pd.DataFrame([("searched", label(name, a))], columns=["criteria", "value"])
        folder.mkdir(exist_ok=True)
        write_finder_workbook(result_file(key, folder), brands, products, criteria)
        record(status, key, products)
        status[key]["label"] = label(name, a)
        save_status(status, folder)
        if not products.empty:
            skip |= set(products["asin"])
            yes = products[products["can_you_sell"].eq("Yes")]
            print(f"{len(products)} products from {len(brands)} brands; you can sell {len(yes)}.")
            for _, r in yes.head(8).iterrows():
                print(f"  {r['asin']}  {str(r['brand'])[:22]:<23} ${r['sell_price']:.2f}  "
                      f"pay <= ${r['max_unit_cost']:.2f}  ~{r['monthly_sales']:.0f}/mo  "
                      f"{str(r['title'])[:45]}")
        else:
            print("No products matched.")
    print(f"\n{len(pending_sections(status))} of {len(SECTIONS)} sections left.")
    return 0


def cmd_brand_check(a) -> int:
    from .origin import check_brands, load
    t = pd.read_excel(a.master, sheet_name=None)
    brand_asins: dict[str, str] = {}
    for tab, col in (("Buy First", "Best ASIN"), ("Apply To Sell", "Best ASIN to Apply With")):
        d = t.get(tab)
        if d is not None and col in d:
            for b, asin in zip(d["Brand"], d[col]):
                brand_asins.setdefault(str(b), str(asin).strip())
    data = load()
    todo = {b: x for b, x in brand_asins.items() if b.strip().lower() not in data}
    todo = dict(list(todo.items())[:a.limit]) if a.limit else todo
    print(f"Checking {len(todo)} brands (about {len(todo) * 4} tokens); "
          f"{len(brand_asins) - len(todo)} already checked or skipped.")
    data = check_brands(_client(), todo, data)
    flagged = sorted(v["brand"] for v in data.values() if v["amazon_only"])
    print(f"Amazon-only Chinese brands found so far: {len(flagged)} of {len(data)} checked.")
    return 0


def cmd_amazon(a) -> int:
    from .amazon_api import AmazonClient
    client = AmazonClient()
    asin = a.asin or "B00CKFL93K"
    print(f"Amazon check works. {asin}: can you sell it? {client.can_sell(asin)}")
    return 0


def cmd_check(a) -> int:
    from .amazon_api import AmazonClient
    from .master import check_master
    n = check_master(a.master, AmazonClient(), recheck=a.recheck)
    print(f"Checked {n['checked']} products: {n['yes']} you can sell, "
          f"{n['restricted']} restricted. Saved {a.master}")
    return 0


def cmd_master(a) -> int:
    from .master import add_to_master
    n = add_to_master(a.master, a.add, a.search or Path(a.add).stem, a.date)
    print(f"Added {n['Brands']} new brands and {n['Products']} new products to {a.master}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="sourcing", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("tokens", help="Check the Keepa key and token balance")

    sc = sub.add_parser("score", help="Score a supplier price list")
    sc.add_argument("--supplier", required=True, help="Supplier price list (.csv/.xlsx)")
    src = sc.add_mutually_exclusive_group(required=True)
    src.add_argument("--keepa", help="Keepa Product Viewer export (.csv/.xlsx)")
    src.add_argument("--keepa-api", action="store_true",
                     help="Look products up live with the Keepa API (needs KEEPA_API_KEY)")
    sc.add_argument("--no-buybox", dest="buybox", action="store_false",
                    help="With --keepa-api: skip buy box data (1 token/product instead of 3)")
    sc.add_argument("--cache", help="With --keepa-api: file that saves lookups so a stopped "
                    "run can resume (default: next to --out)")
    sc.add_argument("--save-keepa", help="With --keepa-api: also save the raw Keepa data to CSV")
    sc.add_argument("--budget", type=float, default=1000, help="Total to spend (default 1000)")
    sc.add_argument("--opening-order", type=float, default=0,
                    help="Supplier's minimum first order in $, to warn if the plan is below it")
    sc.add_argument("--out", default=None, help="Output .xlsx (default: <supplier>_scored.xlsx)")
    sc.add_argument("--cost-is-per-case", action="store_true",
                    help="Supplier cost column is per case, not per unit")
    sc.add_argument("--supplier-col", action="append", metavar='FIELD="Header"',
                    help='Point a field at a column, e.g. cost="Dealer Net"')
    sc.add_argument("--keepa-col", action="append", metavar='FIELD="Header"')
    _add_settings(sc)

    fd = sub.add_parser("find", help="Find brands worth contacting for wholesale")
    fd.add_argument("--categories", nargs="+", default=None,
                    help="home garden sports tools pets office toys automotive crafts health "
                         "beauty grocery baby industrial (default: home garden sports tools pets; "
                         "all categories when searching by brand)")
    fd.add_argument("--brands", nargs="+", help="Only these brands' products")
    fd.add_argument("--approved-brands", nargs="?", const="master_brand_leads.xlsx",
                    metavar="MASTER",
                    help="Only brands you're approved for: ones with a 'Yes' product in the "
                         "master (default master_brand_leads.xlsx)")
    fd.add_argument("--exclude-categories", nargs="*", default=["health", "beauty"],  # SKIP_CATEGORIES
                    help="Never include these categories (default: health beauty)")
    fd.add_argument("--include-known", action="store_true",
                    help="Also look up products already in the master (costs more tokens)")
    fd.add_argument("--min-price", type=float, default=15)
    fd.add_argument("--max-price", type=float, default=75)
    fd.add_argument("--min-monthly-sold", type=int, default=100,
                    help="Whole-listing sales per month (default 100, owner's rule 2026-12-03)")
    fd.add_argument("--max-monthly-sold", type=int, default=None,
                    help="Skip listings selling more than this per month (default: no cap)")
    fd.add_argument("--min-fba", type=int, default=3,
                    help="At least this many FBA sellers, a sign the brand sells wholesale")
    fd.add_argument("--max-fba", type=int, default=15)
    fd.add_argument("--max-products", type=int, default=200)
    fd.add_argument("--buybox", action="store_true",
                    help="Include buy box data (3 tokens/product instead of 1)")
    fd.add_argument("--no-amazon-check", dest="amazon", action="store_false",
                    help="Don't ask Amazon whether you can sell each product")
    fd.add_argument("--out", default="brand_leads.xlsx")
    fd.add_argument("--master", default="master_brand_leads.xlsx",
                    help="Also add results to this master workbook (default "
                         "master_brand_leads.xlsx)")
    fd.add_argument("--no-master", dest="master", action="store_const", const=None,
                    help="Don't add results to the master workbook")
    _add_settings(fd)

    st = sub.add_parser("stalk", help="Storefront stalking: products in other sellers' stores that meet your rules")
    st.add_argument("--master", default="master_brand_leads.xlsx")
    st.add_argument("--seller-ids", nargs="*", help="Sellers to look at (default: multi-brand sellers on the Sellers tab)")
    st.add_argument("--discover", type=int, default=0, help="Also find new sellers from this many master products (~3 tokens each)")
    st.add_argument("--max-new-sellers", type=int, default=40)
    st.add_argument("--pages", type=int, default=2, help="Up to 100 matching products per page per seller")
    st.add_argument("--min-tokens", type=int, default=60)
    st.add_argument("--min-price", type=float, default=12)
    st.add_argument("--max-price", type=float, default=100)
    st.add_argument("--min-monthly-sold", type=int, default=100)
    st.add_argument("--max-monthly-sold", type=int, default=None)
    st.add_argument("--min-fba", type=int, default=2)
    st.add_argument("--max-fba", type=int, default=20)
    st.add_argument("--exclude-categories", nargs="*", default=["health", "beauty"])
    st.add_argument("--no-amazon-check", dest="amazon", action="store_false")
    st.add_argument("--out", default=f"results_pending/storefronts_{date.today().isoformat()}.xlsx")
    _add_settings(st)

    sl = sub.add_parser("sellers", help="Find products from other sellers' storefronts")
    sl.add_argument("--master", default="master_brand_leads.xlsx",
                    help="Master workbook to start from and add results to")
    sl.add_argument("--no-master", dest="add_master", action="store_false",
                    help="Don't add results to the master (still reads it)")
    sl.add_argument("--sellers", type=int, default=15, help="How many sellers to look at")
    sl.add_argument("--max-seeds", type=int, default=80,
                    help="Most approved products to start from (3 tokens each)")
    sl.add_argument("--per-brand", type=int, default=3,
                    help="Most starting products per brand")
    sl.add_argument("--max-products", type=int, default=300)
    sl.add_argument("--min-price", type=float, default=12)
    sl.add_argument("--max-price", type=float, default=100)
    sl.add_argument("--min-monthly-sold", type=int, default=100)
    sl.add_argument("--max-monthly-sold", type=int, default=None)
    sl.add_argument("--exclude-categories", nargs="*", default=["health", "beauty"])
    sl.add_argument("--buybox", action="store_true")
    sl.add_argument("--no-amazon-check", dest="amazon", action="store_false")
    sl.add_argument("--out", default="brand_leads_sellers.xlsx")
    _add_settings(sl)

    sc2 = sub.add_parser("sections", help="Search sub-categories one at a time for smaller brands")
    sc2.add_argument("--list", action="store_true", help="Show which sections are done")
    sc2.add_argument("--merge", action="store_true",
                     help="Add finished section results to the master")
    sc2.add_argument("--run", type=int, default=4, help="How many sections to search now")
    sc2.add_argument("--wait", action="store_true",
                     help="Wait for Keepa tokens instead of stopping when they run low")
    sc2.add_argument("--folder", default="results_pending")
    sc2.add_argument("--master", default="master_brand_leads.xlsx")
    sc2.add_argument("--max-products", type=int, default=250)
    sc2.add_argument("--min-price", type=float, default=12)
    sc2.add_argument("--max-price", type=float, default=100)
    sc2.add_argument("--min-monthly-sold", type=int, default=100)
    sc2.add_argument("--max-monthly-sold", type=int, default=None)
    sc2.add_argument("--min-fba", type=int, default=2)
    sc2.add_argument("--max-fba", type=int, default=20)
    sc2.add_argument("--exclude-categories", nargs="*", default=["health", "beauty"])
    sc2.add_argument("--no-amazon-check", dest="amazon", action="store_false")
    _add_settings(sc2)

    bc = sub.add_parser("brand-check",
                        help="Find Amazon-only Chinese brands on Buy First / Apply To Sell")
    bc.add_argument("--master", default="master_brand_leads.xlsx")
    bc.add_argument("--limit", type=int, default=0, help="Check at most this many brands now")

    am = sub.add_parser("amazon", help="Check that the Amazon seller connection works")
    am.add_argument("--asin", help="ASIN to test (default: one from the brand leads)")

    ck = sub.add_parser("check", help="Ask Amazon which master-sheet products you can sell")
    ck.add_argument("--master", default="master_brand_leads.xlsx")
    ck.add_argument("--recheck", action="store_true",
                    help="Also re-check products that were checked before")

    ms = sub.add_parser("master", help="Add a brand finder workbook to the master workbook")
    ms.add_argument("--add", required=True, help="Brand finder workbook (.xlsx) to add")
    ms.add_argument("--master", default="master_brand_leads.xlsx")
    ms.add_argument("--search", help="Label for the Search column (default: file name)")
    ms.add_argument("--date", help="Date Added, YYYY-MM-DD (default: today)")

    a = p.parse_args(argv)
    try:
        return {"tokens": cmd_tokens, "score": cmd_score, "find": cmd_find,
                "master": cmd_master, "amazon": cmd_amazon, "check": cmd_check,
                "sellers": cmd_sellers, "stalk": cmd_stalk, "sections": cmd_sections,
                "brand-check": cmd_brand_check}[a.cmd](a)
    except Exception as e:  # show a plain message instead of a traceback for expected errors
        from .amazon_api import AmazonError
        from .keepa_api import KeepaError
        if isinstance(e, (KeepaError, AmazonError, ValueError, FileNotFoundError)):
            print(f"Error: {e}", file=sys.stderr)
            return 1
        raise


if __name__ == "__main__":
    sys.exit(main())
