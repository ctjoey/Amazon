# Ace Home & Outdoors: Sourcing Tools

Tools for finding products to buy in case quantities from brands and distributors,
then checking which ones are worth buying on Amazon.

## 1. Price-list scorer (ready)

Give it a **supplier's price list** and a **Keepa export** of the same products.
You get back an Excel workbook that tells you:

- **Buy Plan**: what to order, how many units (whole cases, at least the MOQ),
  what it costs, and the expected profit. It fits your budget and spreads it across
  several products.
- **All Matches**: every supplier item found on Amazon, with profit, ROI, sellers,
  monthly sales, and a **Why Not** column for anything that didn't make the cut.
- **Not on Amazon**: supplier items with no Amazon listing found.
- **Settings**: the assumptions used, so you can check them.

### What it checks
| Check | Default |
|---|---|
| ROI after all fees | at least 30% |
| Profit per sale | at least $3.00 |
| Sales of the whole listing | at least 10/month |
| FBA sellers on the listing | 20 or fewer |
| Amazon selling it too | skip |
| Hazmat | skip |
| Time to sell one case / MOQ | 90 days or less |
| Most of the budget in one item | 35% max |

The sell price used is the **lower** of the current Buy Box and its 90-day average,
so a temporary price spike doesn't make an item look better than it is.
Fees are Amazon's referral fee plus the FBA pick & pack fee (both from Keepa when
present), inbound shipping (by weight), and a small storage allowance.
If the Amazon listing is a 2-pack or 3-pack, the cost is multiplied to match.

Your expected sales assume you split the listing's sales evenly with the other
sellers. That is a rough estimate. Treat the buy quantities as a starting point.

### Step by step
1. **Get the supplier's price list** (Excel or CSV). It needs a UPC/EAN (or ASIN)
   column and a cost column. Case pack and MOQ columns are used if present.
2. **Get the Amazon data from Keepa:** go to keepa.com, open **Data → Product Viewer**,
   paste the UPCs (or ASINs) from the price list, and export to CSV/Excel.
   Keep the default columns. Make sure the export includes Buy Box, sales rank,
   "Bought in past month", offer counts, referral fee %, FBA pick & pack fee, package
   quantity and weight.
3. **Run it:**
   ```
   python -m sourcing score --supplier pricelist.xlsx --keepa keepa.csv --budget 1000
   ```
   Or just send both files to Claude and ask for them to be scored.

### Useful options
```
--budget 1500             total to spend
--opening-order 500       warn if the plan is below the supplier's first-order minimum
--min-roi 0.4             require 40% ROI
--min-profit 4            require $4 profit per sale
--max-fba-offers 12       fewer competing sellers
--target-days 30          buy about 30 days of stock
--sales-tax-pct 0.07      if you don't have a resale certificate yet
--prep-per-unit 0.75      if you pay a prep center
--cost-is-per-case        if the price list shows cost per case, not per unit
--supplier-col cost="Dealer Net"   if a column isn't recognized automatically
```
Run `python -m sourcing score --help` for everything.

### Setup (only if running it yourself)
Needs Python 3.10+:
```
pip install -r requirements.txt
python -m pytest        # optional: run the tests
```

**Excel and barcodes:** if you open a price list in Excel and save it, long UPCs can
turn into `8.12345E+11` and lose digits. Those items will show up under
"Not on Amazon". Use the supplier's original file when you can.

## 2. Keepa API (ready once KEEPA_API_KEY is set)

**Setup:** in the cloud environment's settings, add an environment variable
`KEEPA_API_KEY` with your key, then start a new session. Check it with:
```
python -m sourcing tokens
```

### Score a price list without exporting from Keepa
```
python -m sourcing score --supplier pricelist.xlsx --keepa-api --budget 1000
```
It looks up every UPC on Keepa directly. Cost: about 3 tokens per item with buy box
data, or 1 token with `--no-buybox`. If you run out of tokens it waits for the refill.

### Find brands worth contacting
```
python -m sourcing find --categories home garden sports tools pets --max-products 200
```
It searches Keepa for products that:
- sell 100+ a month (whole listing)
- sell for $15 to $75
- have 3 to 15 FBA sellers. Several sellers usually means the brand sells through
  wholesale or distributors.
- have no Amazon offer, aren't hazmat, and aren't generic or unbranded

Then it groups them by brand. The workbook `brand_leads.xlsx` has:
- **Brands**: ranked by your estimated monthly sales. It also shows the
  **max cost as a % of price** you can pay and still hit 30% ROI and $3 profit.
- **Products**: each product, with **Max You Can Pay** per unit.

Bring "Max You Can Pay" to the supplier. If their price list is above it, skip.

Categories: home, garden, sports, tools, pets, office, toys, automotive, crafts,
health, beauty, grocery, baby, industrial.
Cost: about 1 token per product (3 with `--buybox`), plus a few for the search.
Health and beauty are skipped by default (`--exclude-categories`). Products already in the
master aren't looked up again (`--include-known` to look them up anyway).

### More products from brands you're approved for
```
python -m sourcing find --approved-brands --min-monthly-sold 30 --min-fba 2 --max-fba 20 --max-price 100
```
Searches only brands that already have a "Yes" (you can sell it) product in the master,
in every category. This finds far more sellable products than a category search.
`--brands Keurig EcoSmart` searches brands you name.

### Which brands to ask Amazon to approve you for
The master workbook has an **Apply To Sell** tab, rebuilt every time it's saved. It lists
brands whose products need approval (not health/beauty, not brands you're already approved
for, and only products where you could pay at least 25% of the price), ranked by your
estimated sales (each product counts at most 500/month). Each row has an **Apply Link** to
that product in Seller Central. Mark **Applied?** as you go; your answers are kept.

## 3. Coming next (needs Amazon SP-API keys)
- **Approval check**: fill in "Can You Sell?" for every product, so the brand list
  only shows what your account can list right now.
- **Weekly re-check** of products you carry.

The sample files in `samples/` are made-up products for testing.
