# Hourly Keepa job (started 2026-12-04)

Uses the hour's Keepa tokens (bucket holds 3,600; unused tokens are lost).
Working copies run from the session scratchpad (data in `scratchpad/ns/`); these are backups.
If the scratchpad is gone: copy these 3 files into a folder, make `ns/` next to them, and run
`ns_crawl.py 3000` once (seeds from the master), then `keepa_hourly.py` each hour.

- `ns_crawl.py`    first crawl: buy box sellers on our best products + Sellers tab, then their competitors (1 token/seller)
- `keepa_hourly.py` each hour: crawl more sellers (keeps 1,500 tokens), re-run analysis, then check new brands
                    (top 5 products each: price, max cost, Can You Sell) until ~150 tokens are left
- `ns_analyze.py`  newer wholesale-style sellers = US, FBA, not shipping from China, first seen 2025+,
                    under 500 lifetime ratings, 3+ brands, top brand <60% of products, avg 3+ products per
                    brand, at most 1 retail-store brand (arbitrage filter). Output `ns/newer_sellers.xlsx`.
