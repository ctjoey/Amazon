# Notes for Claude

## How to talk to the owner
- The owner is new to coding, GitHub, APIs and cloud settings. Explain things like
  they're a beginner: plain words, short steps, one thing at a time.
- Say exactly where to click or what to type. Don't assume they know where a menu is.
- Explain any technical word the first time you use it (e.g. "API key = a password
  that lets a program use a service").
- Keep answers short. Lead with what they need to do next.

## About the business
- Amazon store: Ace Home & Outdoors. Wants to buy multiple units of products they're
  approved to sell. No online/retail arbitrage, no big wholesale first orders.
- Supplier accounts the owner already has (opened 2026, not used yet): DollarDays (general
  wholesale, low minimums, often thin margins; its invoices usually don't count for brand
  approval) and Frontier Co-op (natural-products co-op; makes Frontier Co-op, Simply Organic,
  Aura Cacia, and distributes other natural brands; a direct-from-maker invoice is the kind
  Amazon accepts). Idea: get their price lists (with UPCs) and run `score`; check approval for
  Simply Organic / Frontier Co-op spices (grocery). Skip Aura Cacia/health/beauty items.
- SALES RULE (owner, 2026-12-03, replaces 300-3,000): searches (`find`, `sellers`, `sections`, `stalk`) default to 100+/mo
  whole listing, NO upper cap. Buy floor = the order of each item sells through in <=90 days at your share (target 45);
  100+/mo with few sellers is a bonus (rank higher), not a requirement. Low-volume items with few sellers are OK.
- NO BIG BRANDS (owner, 2026-11-30: "using this to get in the door"): `sourcing/big_brands.py`
  lists them; searches and Apply To Sell leave them out unless Amazon already says Yes. Owner
  wants to revisit big brands later (option A: keep them with a "Big brand" label). Amazon-only
  (Chinese private-label) brand check via buy-box ownership was offered; owner said keep it simple.
- FAIRE (2026-11-30): never buy through Faire (its terms ban reselling on Amazon without the
  brand's written OK, and Amazon doesn't accept Faire invoices for approval). Brands on Faire are
  NOT removed: contact them directly and ask for written permission to sell on Amazon.
- AMAZON-ONLY CHINESE BRANDS are left out (owner, 2026-11-30): `python -m sourcing brand-check`
  checks one ASIN per brand on Buy First/Apply To Sell (DONE 2026-11-30: all 1,538 checked,
  539 flagged; master: Buy First 42, Apply To Sell 957. Limitation: Chinese brands with a US-address
  store, e.g. DEKOPRO "DEKO - US", pass; new brands are checked when brand-check runs again); if the top buy-box seller wins >=50% and
  its address is CN/HK, the brand is flagged in owner_data/brand_origin.json and dropped from
  Buy First, Apply To Sell and future searches (kept in Products as a record).
- ROYALMARK DISTRIBUTOR is a scam (owner, 2026-11-30): never suggest it. Keurig descaler
  (B085112R85) has no trusted supplier yet.
- SUPPLIER OUTREACH BOARD (owner, 2026-12-01; contacted 2026-11-30): 21 contacted (TropiClean, Nelko,
  Lang, Wrap-It, JT Eaton, Whitman, White House Hist. Assoc., Guittard, Lemax, Wholesome Yum, Kole
  Imports, Kikkerland, RSVP Intl, Urnex, Totally Bamboo, drift, bambu, P&S Detail, Sweets Indeed,
  E-Z Ink, Stencil Ease = not now, re-evaluate later). Import Crate (Treefrog) not contacted: form broken.
  REAL CHANCES: Whitman (Amazon OK, no MAP, cards; needs W-9 + FL resale cert; price sheet to score),
  Kole Imports (FBA program, $500 min, authorization letter; catalog to score), Lemax ($500 min,
  Feb-Jul window; Amazon OK not confirmed). NOT NOW (re-check if policies change): bambu (bans Amazon); published Amazon bans or
  closed: HomeoPet, Vetnique, Spin Master, Toysmith, P&G/ZEVO, LINCOLN ELECTRIC; scams: Royalmark,
  Nations Distributor. Amazon side: no brand formally applied for yet (the 298 "No" were checks).
- KOLE + WHITMAN SCORED (2026-12-01): Kole catalog (5,853 items; 4,088 in allowed categories) scored by
  UPC: each UPC matches ~1-6 Amazon listings (~1.5 tokens/UPC). 10 profitable (Barocity soccer balls, Bone
  Dry pet mats, Leisure Arts Aida cloth, Grip-Rite gloves, Handy Helpers lazy Susan, Sigalux bulbs, air
  drumsticks; ~$528 order), all "approval required"; low volume (10-50/mo). Drive sheet "Kole Imports
  Scored 2026-12-01" (1farSyWdEcX1JahlN-kKm5BCFxWQp65YKgoQ2GCEXEHY). Whitman Level 1 (55% of list):
  300 ASINs checked; popular folders need 56-70% off; Whitman not now at Level 1 (re-evaluate at a better price level or new price sheet). `score` now caches
  lookups (--cache) and resumes; wrap long runs in `timeout 6600` (2-hour background limit).
- BUY VETTING STANDARD (owner, 2026-12-01: "This is the type of research I expect going forward").
  Before calling any product a buy, check ALL of these with live data (not just the scored sheet):
  1. Live Keepa price/buy box today (prices move: Lifelines fell $15.55 -> $11.03 in days).
  2. Who wins the buy box (seller names, %, country); is a seller the brand owner or the supplier itself?
  3. RESELLER TOLERANCE, brand-wide: pull offers (`offers=20`) on ALL the brand's ASINs (finder
     brand=...) and count third-party NEW sellers, especially ones active this year/today. One listing
     with only the brand selling proves nothing (LitezAll: 2 lanterns brand-only, but 50 resellers in 2026).
  4. Invoice brand name: the supplier's own product name must contain the brand (Kole can't edit
     invoices; "Tempered Glass Rotating Dish" can't unlock Handy Helpers).
  5. Amazon approval minimum in Seller Central (owner checks) and that the order meets it per brand.
  6. Supplier stock and lot sizes on the live site (catalog feeds can be wrong: Lion lantern lots of 5).
  7. Freight and sell-through time at your share; health/beauty, licensed (IP risk) and hazmat out.
  8. BUY FLOORS (owner adopted Muse's rules 2026-12-03): skip if Amazon wins >=50% of the buy box (90d); ROI >=30% after ALL
     costs (landed: freight in, supplies, ship to Amazon); first orders $0-2,500; never buy weak units just to reach a brand's
     approval minimum (each line must pass on its own). Supplier minimums: fill with strong lines, not weak ones.
  10. APPROVAL SOURCE (owner 2026-12-05, after Kole rejection: "This should have been vetted before purchasing"): HARD RULE.
     Before ANY purchase that depends on getting a brand approved, prove the supplier will pass Amazon: supplier IS the brand,
     an authorized distributor the brand names (brand site/brand confirms), or a brand LOA is in hand BEFORE paying. Closeout/
     liquidation wholesalers (Kole, DollarDays) do NOT count, even with a matching invoice. If unproven, label it "approval
     not proven" and do not call it a buy. Kole 4 brands rejected 'valid supply chain' = what this rule prevents.
  9. RETURNS (B8, owner 2026-12-03): skip under 4.0 stars, flag 4.0-4.2; skip "Frequently returned item" badge (owner checks)
     and listings whose reviews complain of broken/not as described/wrong size. Profit subtracts return rate x (cost + FBA fee):
     grocery 2%, home/tools/pets/crafts/office etc 5%, electronics/car audio/sized items 10% (`scoring.RETURN_RATES`); must still
     clear $2.50 and 30% ROI. After selling: Seller Central Reports > Fulfillment > Customer Returns monthly; over the category
     threshold (~grocery 3%, toys 5%, home 7%; fee only if >=25 units shipped that month) = don't reorder.
  KOLE FIRST ORDER PLACED 2026-12-01, order #2000383271: 7 items, 148 units, $501.90 + $168.15 freight
  = $670.05 (+ $58 packing supplies from Amazon); SHIPPED 2026-12-04, Kole Cash Sale CS210703 (all 148 pcs, FedEx 4 boxes, 112.5 lb,
  tracking 550107252101/112/123/134) = the invoice for brand applications (owner_data/orders/Kole-Invoice-CS210703-2026-12-04.pdf; owner OK, making repo private).
  API 2026-12-05: all 7 ASINs need brand approval; Barocity SILVER size 4 B091V6GQT6 (48 balls) ALSO needs 'Insurance approval'. 2026-12-05: owner resubmitted all 4 brand apps WITH invoice CS210703 -> ALL 4 REJECTED again: 'materials don't meet our verification standards for demonstrating valid supply chain relationships' (= Kole not an accepted source). Fix = brand LOA or direct/authorized invoice. Brand owners (web 2026-12-05): Barocity = Puzzled, Inc. (Chatsworth CA, TM 90536984); Sigalux = Sengled USA; LitezAll = Promier Products (inquiry sent Dec 1); Leisure Arts = Leisure Arts Inc. Owner EMAILED all 4 brand owners for LOA + direct terms 2026-12-05 (follow up ~Dec 9). Kole emailed 2026-12-05 too (FBA-program LOA or return authorization). Plan B if no LOA: sell on eBay/local; Kole SO355963 in Drive folder "Orders"
  (1VU3pP7wlLk7YhgBJZKsVkd8lOMn2spXd; sales order only, LOA requested in notes; Bill To Paul Capozza =
  Seller Central legal name/address, OK). NEXT: invoice arrives at ship -> apply for 4 brands;
  Barocity 82, Leisure Arts 18, Sigalux 24, LitezAll 24; ~$940 profit after ALL costs.
  "Inventory & Sales Tracker" Google Sheet in Orders folder (1UDx-3qTBzPpOKJfJ9dRmP47Hsp3xa-LAzYDyA_wDABk):
  tabs Expenses (owner logs date/vendor/amount/type; supplies spread over all units by weight,
  "Shipping to Amazon"+Order # replaces that order's estimate), Inventory (per line, formulas: landed cost incl. freight/ship-to-Amazon/supplies split by weight,
  profit, ROI, status, approval, units sold), Orders, Summary, How To Use. Owner edits it directly;
  add new orders there (read it before changing; Drive can't edit in place). Ships to the
  owner in Painesville OH (temporary home; owner preps/labels himself); bills to Fort Pierce.
- SUPPLIER STATUS 2026-12-02 (owner's board, 86 suppliers; another assistant "Muse" also works on this):
  OPEN: Kole (ordered), Whitman (Level 1 fails, no order), Weiner's (travel-size personal care, scored: not now),
  EE Distribution/Entertainment Earth (agreement signed, resale cert next, maybe $250 refundable fee),
  Nassau Candy (live: pull pricing, score), Frontier (reactivation pending; don't file duplicate app),
  DollarDays (existing), WebstaurantStore (open; 2026-12-02 catalog pull of 211 items scored by Keepa title search:
  nothing worth buying; best Cambro 4qt 2-pk ~$2.90/sale vs Amazon, Lysol Pro 32oz ~$1.85; house brands Choice/
  Noble/Lavex/EcoChoice have no Amazon sales; use WS for prep supplies, not inventory). Weiner's: Gold Bond 6-pk
  only lead, normal price $10.50-15 (spike to $38 temporary) -> not now (re-evaluate if price/terms change). Keepa search = 10 tokens/term.
  2026-12-02: PETRA APPROVED (awaiting welcome email/login; ask for price file w/ UPC). NASSAU CANDY APPROVED, no
  catalog download: owner asking rep for Excel price list w/ UPC (candy = Grocery gating, meltable window
  ~Oct 16-Apr 14, expiration dates). Nassau sent "Nassau Candy AZ UPC List.xlsx" (catalogs folder, 14,177 items,
  UPC but NO prices). Keepa lookup of 11,919 CT-unit UPCs running in resumable chunks (scratchpad nassau/,
  cache.jsonl, script nassau_run.py; ~2 tokens/UPC, ~19 h). Plan: per UPC compute max pay per piece; owner checks
  Nassau prices for the shortlist. STOPPED by owner after 700 UPCs (cache kept). Owner then added "Nassau Customer
  Quote File.xlsx" (hidden Data tab = prices, tier MG4D, dated 02/12/25: may be stale). Merged by Item Number ->
  Drive sheet "Nassau Candy Price List (merged) 2026-12-02" (1ArgBYa86Xhnt_cq3Ic9dBDcxXB6xGyvWizz72lirqA4):
  14,177 items, 10,152 priced (8,488 CT w/ UPC). Unit Price = per piece; order unit = inner box.
  2026-12-02: owner said don't skip soap/pasta/sauces (flags not filters). Full lookup of 8,043 UPCs (house
  barcodes 618645/099900 skipped, mega-brands last) running: nassau_run2.py + order.json, cache.jsonl; score cached
  items anytime with scratchpad/nassau_score.sh (no tokens). PAUSED by owner at 4,000/8,043 (2026-12-02 ~22 UTC) to review:
  94 paper passes live-vetted (scratchpad nassau_live.py/nassau_live_report.py -> live_vetted.csv) -> ~17 real (Guylian 12pk,
  Lavazza 6pk (Italian Roast vs Gran Selezione: confirm), Bigelow 48pk, Charleston Chew, Ghirardelli 86%, Krunchy Melts,
  Astronaut, Choc-Aid/Gumi-Aid = eligible now). Joe Tea/Bobo's/Bob's Red Mill = false matches. FINISHED 2026-12-03 00:10 UTC (8,291 UPCs, 14,272 listings,
  183 paper passes, 183 live-checked): Drive sheet "Nassau Candy Scored 2026-12-02" (1K6fs-e7_4V9yEjT4xQ3chpfbwoLKRjFKOA40vWHpxuI),
  tabs Shortlist (Group 1 sell now .. 7 rejected) + All Live Checked; script scratchpad nassau_final.py. New top picks: Godiva
  pearls 6-pk/dark bar, Pretzelized, Million Dollar Bar; Patsy's/Mackays/Sioux City heavy glass. DEEP CHECK of the 37 DONE 2026-12-03
  ~01 UTC (scratchpad deep_pull.py/deep_analyze.py -> deep/deep_results.csv; md Nassau-Full-Check-37): BUY 11 (Ghirardelli 86%, Rigoni
  wildflower/forest honey, Fiordifrutta orange, Lindt Chili, Godiva pearls, Charleston Chew, Guylian, Million Dollar Bar, Choc-Aid,
  Gumi-Aid; starter ~$483, ~$465 profit before Nassau freight), MAYBE 17, PASS 9 (Lavazza: no buy box + IP-complaint history).
  SP-API restriction reasons (2026-12-03): GROCERY CATEGORY approval = Rigoni honeys, Lindt Chili, Fiordifrutta;
  BRAND = Ghirardelli, Guylian, Tootsie Roll, Bartons; PRODUCT-only = Godiva pearls; Choc-Aid/Gumi-Aid none (amazon_api.restrictions()
  gives the message). Owner's answers 2026-12-03: Seller Central minimums Ghirardelli 200,
  Godiva 100 (+ on Nassau restricted-brands list), Tootsie Roll 200, Lindt 10, Rigoni di Asiago 10 combined, Guylian 10 (Nassau doesn't
  carry), Bartons 10 + Transparency codes needed, Grocery category 10 (invoice <=180 days, name/address match). Nassau account
  "Review Pending" (no prices until activated); $800 minimum for first two Amazon-program orders. REVISED PLAN (md Nassau-Revised-Plan):
  $804.76, ~$778 profit, built on Lindt (Swiss milk 4-pk B002RBOCIQ x33 bars, White Almond, Chili, 95%) + Rigoni (wildflower/forest
  honey, Fiordifrutta orange/cherry/blackberry) + Choc-Aid/Gumi-Aid; one invoice unlocks Grocery + Lindt + Rigoni. Million Dollar Bar on
  hold (Transparency). Owner must check Nassau restricted list for Lindt/Rigoni/With Love. CWR (marine/RV/outdoor) application DENIED 2026-12-03: not now, reapply once the store has more sales history. APPLIED: Harold Import Co (kitchen), S&S Pet, Blair Candy (code step),
  Bakell (needs Paul's EIN/sales answers), Wayne Herndon/Wizard Coin. Lemax maybe (Feb-Jul). 17 contacted, silent.
  NASSAU PLAN v3 (2026-12-03, all B rules incl. B8; scratchpad nassau_order_v3.py, md Order-Status-and-Nassau-Order-2026-12-03):
  cherry 30, wildflower 18, White Almond 28, Rigoni orange honey 985118/B00DG0ZA60 18 (new), 95% 36, Seville orange 12, Chili 12 =
  154 units $834.80, ~$1,037 landed (freight est $120), ~$862 profit. Not now: Lindt Swiss 4pk/single + blackberry (3.8-3.9 stars),
  forest honey (28% ROI), Choc-Aid (25%), Gumi-Aid ($2.25), Bigelow 48-case (25% ROI after freight; Nassau inner = 6 boxes).
  NASSAU RULES REVIEWED 2026-12-03 (owner_data/nassau_rules_2026.md): LINDT IS RESTRICTED (no e-commerce resale) -> v3 Lindt lines
  out; GLASS ships only on 300+ lb orders -> Rigoni honeys/Fiordifrutta can't ship in a small order; chocolate not Apr 10-Sep 20;
  free freight only to commercial addresses/listed prep centers (TOS Prep Orlando); prepay wire/Zelle; 60-day date guarantee only;
  no LOA/Transparency. Plan v3 is NOT orderable; next: re-score Nassau excluding restricted brands + glass (owner to decide).
  NASSAU RE-SCORE DONE 2026-12-03 (scratchpad nassau_rescore.py -> nassau_v4/, nassau_v4_live.py, fresh live pulls nassau_v4/fresh.json;
  md Nassau-Re-Score-2026-12-03): 137 paper passes -> minus 22 restricted, 19 glass -> 96 -> only 5 pass live (Mrs. Meyer's lotion
  Honeysuckle/Basil/Rainwater, Alba Mango Vanilla shave cream, Gumi-Aid; ~$250, ~$270 profit). Can't reach $800 with strong lines (B5)
  -> Nassau NOT NOW; re-evaluate with a current price file (ours is Feb 2025), Grocery approval, a 300+ lb order (glass), restricted-list change.
  Ghirardelli 86% strong but 200-unit brand minimum. Lesson: listings with no current offers/no BB history in 90 days = unproven price;
  variation families share sales rank (drops overstate one ASIN). TOS Prep fees ~$0.55-1.00/unit (directories); freight both ways ~equal.
  Owner asked 2026-12-03 "why not scale the best up to $800?": 90-day max (B7) per line = Honeysuckle (own rank, 27/mo) 40-81,
  Basil ~8/mo (rank shared with 3 scents) 24, Rainwater 12, Alba Mango ~4/mo (5 scents share rank) 12, Gumi-Aid 12 pcs -> $500-710 max;
  $800 needs ~100 Honeysuckle (~4 mo, >half the order, approval not yet checked). Offered: wait for new price list (rec) or bend B7.
  MRS. MEYER'S brand approval = 100 units combined (owner screenshot 2026-12-03, invoice on/after Jun 6 2026). Nassau carries 100 MM SKUs
  but only 3 lotions pass live (Plumberry $0.40 at $15.23; multipack listings lose money). 100 MM units = Honeysuckle 64 + Basil 24 +
  Rainwater 12 ($537) + Alba 12 + Gumi 12 = ~$623 (Honeysuckle 80 -> ~$706); still under $800. Mrs. Meyer's = SC Johnson (big-brand flag).
  OWNER 2026-12-03: "OK sliding outside 90 days for any product as long as it's profitable. All rules have some flexibility if presented
  properly" -> B7 is a flag: show sell-through months + price floor. NASSAU ORDER v4 (md Nassau-Order-v4-2026-12-03): Honeysuckle 90,
  Basil 36, Rainwater 12, Alba Mango 12, Gumi-Aid 1 box = 162 units $829.02, 138 Mrs. Meyer's (unlocks brand), ~$950 profit, ~$1,070 cash;
  TOS Prep recommended (lotions need bagging). Waiting on rep: current prices, MM/Alba allowed, ship to TOS; owner checks Alba minimum.
  NASSAU QUOTES REQUESTED 2026-12-03 from rep Lisa Fusaro (owner_data/Nassau-Emails-To-Lisa-2026-12-03.md): email 1 = v3 Rigoni/Lindt
  basket, email 2 = Mrs. Meyer's basket (H90/B36/R18 + Gumi-Aid "x12 boxes" = should be 1 box/12 pcs). Plan: when quote returns, merge into
  ONE order, re-check live, then decide prep center (TOS) vs Ohio. Watch: Lindt restricted, glass needs 300+ lb total (combined ~210-230 lb).
  300 LB MATH (2026-12-03, Keepa weights; wildflower fixed to 1.08 lb): both emails ~223 lb product, ~204 lb without Lindt. To hit 300 lb
  without Lindt: +78 Honeysuckle (if Nassau counts carton weight, ~10%) to +108 (product only) = $406-563; Honeysuckle total 168-198 =
  6-7 mo at 27/mo (past 181-day aged-stock fee). Better mix offered: +36 Rigoni orange blossom honey (sells ~18/mo, $316) + 36-66 Honeysuckle.
  Ask Lisa how 300 lb is measured.
  NEW UNITED quote (Muse, 2026-12-03) live-checked: Duck HD 6-pk B000GR5XCW ($14.42, Amazon 99% BB), Duck Tape B0000DH4ME ($7.16, Amazon
  100%), Loctite Ultra Gel B00ELV2D0Y ($4.49, Amazon 100%, hazmat UN3334) = lose money at ANY cost (fees > price) -> not now. Loctite 243
  B009I2UC3Q: Amazon out 98%, 9 FBA sellers rotate BB at $14-15.78, 4,000/mo, hazmat UN3082 (US unregulated); max cost $4.41/unit
  ($2.50 profit) -> likely too low vs wholesale. All 4 need brand approval (Duck/Shurtape, Loctite/Henkel = big brands). Ask for full price list.
  PETRA SCORED 2026-12-03: full list (Drive catalogs 'Petra-Product-List-2026-12-02.csv', 2,178 items, header row 3, latin-1)
  -> 2,002 matched, 26 paper passes; live vet (scratchpad petra_live.py/petra_analyze.py) -> only PIONEER car audio is real (all need
  Pioneer brand approval; 50 resellers/90d; Amazon sells most; Petra marks them discontinued, small stock). Best: TS-A6991FH, TS-A1601C.
  Starter $831 (5+6+1 TS-A1081F) ~$443 profit. Petra is Pioneer distributor only for AZ/CO/NM/OK/UT: owner asking rep. Non-Pioneer: pass
  (pack-size/brand mismatches, out of stock). Drive sheet 'Petra Scored 2026-12-03' (1U83Ggsntu67C436oCFMKOfctDvNIgJmfXtwbRtoIVv4).
  PETRA ON HOLD 2026-12-03: Seller Central says Pioneer approval needs a 100-unit combined Pioneer invoice (Muse checked); Petra's good
  Pioneer stock is ~42 units, discontinued -> not now; re-evaluate with each new Petra price file, new Pioneer stock, or if owner chooses a car-audio bet (~$3.9k+).
  CATALOG CHECK 2026-12-03 (md Catalog-Check-NewUnited-DollarDays): DOLLARDAYS 193 items (catalogs dollardays.csv) -> 0 pass after
  checking (paper passes = wrong size/brand; name brands priced ~Amazon) -> not now (supplies only; re-evaluate with new catalog/closeouts).
  NEW UNITED: owner converted PDF to Drive 'NewUnited-NP-Catalog-2026.md' (no prices except Klingspor sandpaper/plexi, no UPCs; item codes
  = maker part #s: R249058 = Rust-Oleum 249058, DAP12506 = DAP 12506). 207 name-brand items searched (scratchpad nu2/, cat_run2.py). Quote
  5 from Lynn (max cost): FrogTape 1358464 B01GWF7194 $6.83, Permatex 80633 B001REZ59E $11.14 ea (12-pk listing), RO 249098 $6.10, DAP
  Mouse Shield $4.41, RO 7715730 $4.53. Not now: Stops Rust spray (Amazon $6.48), Duck HVAC foil/carpet tape (Amazon BB), Klingspor/Majic
  not on Amazon, Allway/Linzer/Black Swan low. Lesson: pgrep -f wait loops match their own shell; Keepa search cache json gets huge (save every 10).
  REVERSE SOURCING 2026-12-04 (owner: 'constraints too tight?' -> no: Nassau live fails were mostly money-losers; 20% ROI adds ~1 item).
  Buy First/Yes products (203 live-checked, scratchpad bf/) = mostly store brands (EcoSmart/Commercial Electric=Home Depot, Equate/Spring
  Valley=Walmart, Grreat Choice=PetSmart, Ativa/TUL=Office Depot) or brand-only sellers -> few leads. 10-UNIT Apply To Sell brands (732, top 2
  ASINs each = 963, Keepa stats+buybox ~3 tok/ASIN, scratchpad t10/) -> 217 brands with 2-15 BB sellers, Amazon<50%, 100+/mo, max pay >=42%
  of price: owner_data/Reverse-Sourcing-10-Unit-Brands-2026-12-04.xlsx + Reverse-Sourcing-Plan-2026-12-04.md (email template). Contact first:
  Haydel's (318-746-3586), Chamois Butt'r, Partanna (United Olive Oil 212-346-0942), Sky Team, BugMD, Bala, Veepeak, Canfield, Tyler Candle,
  pet chews. Not now: Outdoor Edge (brick-and-mortar dealers only), CTEK (authorized distributors+MAP), Steramine (WS ~$7.25/bottle vs needs
  <=$3.58), Keurig descaler (WS $14.99 vs max $7.43). Next: owner emails 10-20 brands; score price lists that come back.
  NOT CONTACTED top picks: D&H Distributing, Creative Co-Op, Beistle, RINCO, Phillips Pet (call first).
- KEEPA USE (owner 2026-12-04: "we need to be using it"): bucket caps at 3,600 (1 h); unused tokens are lost. We used <25% before.
  NEWER-SELLER STALKING (owner idea 2026-12-04): seller lookup = 1 token and returns trackedSince, ratingCount [30d,90d,1y,life],
  address, shipsFromChina, top-10 sellerBrandStatistics and a competitors list -> crawl seller-to-seller. Pilot 3,099 sellers: most newer
  sellers are retail arbitrage (Bath & Body Works, Gap, Trader Joe's, Walmart/Home Depot store brands); filter keeps ~2% = newer
  wholesale-style (US, FBA, first seen 2025+, <500 ratings, 3+ brands, depth 3+/brand, <=1 retail brand). Examples: Fourpoint (Durvet,
  Ferti-lome, Espoma), New Century Supply (DuraVent, CRC, Diablo), Inventory Fixation (Spyderco, Bubba), Bluven (Dexter, Mercer, Vollrath,
  TableCraft). Scheduled task "Hourly Keepa job (newer sellers)" trig_013vRDXPLMKSf2WKASqmdiJj (:54 hourly, this session, 24h; silent
  11 PM-7 AM ET; morning report at first run after 7 AM). Scripts scratchpad keepa_hourly.py/ns_analyze.py (backup scripts/keepa_jobs/),
  data scratchpad ns/ (sellers.jsonl, newer_sellers.xlsx, enriched.jsonl, hourly.log). Next ideas: daily watchlist of Yes products,
  brand-wide reseller counts for Suppliers brands. If not used, downgrade Keepa plan before Dec 29 renewal.
- BIG-BRAND UNLOCK (owner 2026-12-04: "unlock major brands too... buying 100-400 units up to $2500"): big brands are now IN for this
  (overrides NO BIG BRANDS for approval baskets). Candidates = Apply To Sell brands with min 100-400 + big brands in Products (min unknown
  -> owner checks Seller Central). Paper pass (scratchpad unlock_paper.py -> unlock/paper.csv): 269 brands, 42 fit on paper. Live pass
  unlock_live.py (finder by brand, top 20 listings w/ buybox, ~60 tok/brand, 145 brands, resumable unlock/live.jsonl; run by the hourly
  job until done) -> unlock_analyze.py -> unlock/Big-Brand-Unlock.xlsx (strong line = max cost >=50% of price, Amazon BB <50%, 4+ stars;
  assumes wholesale 50%; fills the minimum with cheapest strong lines, 120-day cap). First 22 live: 21 fit (Angelus, Kurt S. Adler, Leviton,
  Kreg, Hanna, Kaweco, Piggy Paint, posca, Vallejo, Toyota, OLFA, Herm Sprenger, Copic, Taylor, Epson, Gutermann, Rotring, Game Mill,
  Liqui Moly, Ford). Next: authorized distributor + Amazon policy per top brand (web search), owner checks unknown minimums.
  Owner's Big Brands tab 2026-12-04: only 10 units for Kreg (or brand letter), ScotchBlue, BenQ, Chefman, iFixit (iFixit bans Amazon = not now)
  (50 if Amazon invoice); Leviton 100; Epson 'Not shown'. Still missing minimums -> owner_data/Big-Brands-To-Check-2026-12-04.md (43 brands,
  Group 1 = 13 worth checking). unlock_live.py now also scans 'owner checks' and tab-only brands.
- MERGED STATUS 2026-12-04 evening (owner merged both sessions' lists; source of truth = owner_data/Waiting-On-List-Merged-2026-12-04.md):
  Kole: still Pending Fulfillment; the 4 Amazon brand apps (Barocity, Leisure Arts, Sigalux, LitezAll) were DENIED for document type
  -> resubmit with the commercial invoice the day it lands (soccer balls may need Children's Toys approval). Kay Dee: email sent, call hit
  voicemail; owner told this session freight = $25 (other session hadn't seen it); floor $17.25 (this session) vs $17.50 (Muse). Nassau:
  owner's Dec 3 call = ONE combined order (~$1,308 trimmed / ~$1,640 quoted) vs this session's ~$829 Mrs. Meyer's basket: owner settles
  when Lisa replies; Lisa needs signed FAQ + FOB forms, EIN letter, resale cert; Gumi-Aid = 1 box. New United: 5-item quote SENT to Lynn
  Seese with targets FrogTape <=$6.83, Permatex <=$11.14, RO 249098 <=$6.00, RO 7715730 <=$4.15, DAP Mouse Shield <=$3.95.
  CLOSED/NOT NOW Dec 4: Classic Industries (no OER tape wholesale, no FBA resellers); Rhino USA = distributor-only (route: Turn 14
  Distribution, applied Dec 4, rep calls in 1-2 days, buy-in order required; Meyer Distributing app not sent: personal guarantee/SSN);
  Delphi Glass account active but Canfield solder $43.16 vs Amazon $36.99 (nothing to order); Liberty Mountain/Morakniv DECLINED (needs
  12+ months outdoor eCommerce); Speks at capacity (new year); Tyler Candle hostile; Studio M closed; Zebra cancelled. Blue Ridge Knives:
  website dealer form broken; application + resale cert emailed Dec 4. Muse runs an hourly supplier-reply inbox watch (not turn14/meyer).
- DEEP DIVE 2026-12-05 (owner: "we have so much info, find a profitable product + reputable supplier"): diagnosis = missing
  wholesale PRICES, not products. Brands carried by 3+ newer sellers -> brand-wide live check (scratchpad deep2/, scripts deep2_*.py in
  scripts/keepa_jobs) -> KNIVES win: KA-BAR 16/20 strong, Case 13, Spyderco 18 (Amazon absent, 4.6-4.9 stars, 20-38 sellers/listing);
  CRKT brand owns BB. Supplier = Blue Ridge Knives (pending; confirm it carries KA-BAR/Case/Spyderco + Amazon bans/MAP + Excel UPC list);
  also KA-BAR direct 800-282-0130. KA-BAR USMC B001H53Q6M max cost $66.60 vs MSRP ~$140-147 (dealer ~50% = tight). md Deep-Dive-What-To-Fix-2026-12-05.
  KNIFE STATUS (owner 2026-12-05): Case = dealer application submitted, awaiting review; Spyderco = dealer packet requested, awaiting
  email; KA-BAR = no direct dealer route, owner emailed asking for their distributor list; Blue Ridge = still waiting on alternate application route.
  AMAZON MINIMUMS (owner 2026-12-05): Case 10 units combined (maker/distributor invoice dated >= Jun 8 2026; 50 if Amazon invoice);
  KA-BAR 100 units combined (distributor invoice, same date rule). Case starter idea: Yellow Trapper B000IXDRHM, Rough Black B01BOSHJ8W,
  Small Texas Toothpick B004XVK8PE, Peanut Caribbean B07MVHRBY4 (~$250-290 at max cost). KA-BAR 100 needs cheap lines (Kaster kit, Last
  Ditch, spork, sheath, attachment ~$8-13 max cost, 50-100/mo) + some USMC; ~$1.9-2.4k at max cost; decide with distributor prices.
  BRAND-WIDE CHECK FINISHED 2026-12-05 21 UTC (932 brands, deep2/live.jsonl): 59 brands with 8+ strong; new fits = PPE diesel
  filters 19/20 (ask Turn 14 rep), Schluter 19, WAGO 14, Lansky 11 (Blue Ridge), Blum, Vessel; all need brand approval. md Brand-Wide-Check-Results-2026-12-05.
  SPYDERCO (owner 2026-12-05): Amazon is NOT accepting Spyderco approval applications right now -> Not now (closed by Amazon, not us or
  a supplier); re-check the Apply link in Seller Central every month or so; dealer packet can still come for later.
- NEVER WRITE OFF A SUPPLIER OR PRODUCT (owner, 2026-12-03: "We're never skipping or passing something and not going back.
  Things can change."): don't label suppliers/products Skip, Pass or Dead. Use "Not now" + why + what would make us
  re-evaluate (new price file, price change, new stock, approval change). Only scams (Royalmark, Nations Distributor) and
  Faire stay permanent no's. Re-check "Not now" suppliers when new price lists arrive or every few months.
- RULES ARE FLAGS, NOT FILTERS (owner, 2026-12-02: "Don't keep the rules from finding good products. I'm
  flexible. Present the idea and I'll consider it. Act like a business partner"). When reviewing a
  supplier list or opportunity, still evaluate items that break the owner's rules (health/beauty, big
  brands, sales range, etc.); present the good ones with each rule they break clearly labeled, plus a
  recommendation, and let the owner decide. Scams, Faire and real legal/IP risks stay hard no's.
- HEALTH/BEAUTY is a FLAG, not a hard pass (owner, 2026-12-03; replaces the 2026-11-29 'no health or beauty' rule):
  show good health/beauty items, labeled. Searches still skip those categories by default unless asked.
- MIN PROFIT PER SALE: $2.50 (owner, 2026-12-03). Rules + settings summary: scratchpad Ace-Rules-and-Settings-2026-12-03.md.
- Tools live in `sourcing/` (see README.md; `python -m sourcing --help`). Keepa plan upgraded 2026-12-02: 60 tokens/min
  (3,600/hr, EUR 129/mo, renews Dec 29). Keepa key is in the `KEEPA_API_KEY`
  environment variable. Never print it or ask them to paste it in chat.

## Amazon "Can you sell it?" check (SP-API)
- Code: `sourcing/amazon_api.py`. Needs env vars SPAPI_CLIENT_ID, SPAPI_CLIENT_SECRET,
  SPAPI_REFRESH_TOKEN, SPAPI_SELLER_ID, which the owner adds in the cloud environment's
  settings (never in chat). The app needs the "Product Listing" role.
- `python -m sourcing amazon` tests the connection. `find` checks every product
  automatically when it's set up. `python -m sourcing check` checks master products that
  weren't checked yet and fills blank Approved/Restricted cells (never overwrites the owner's).
- Hosts api.amazon.com and sellingpartnerapi-na.amazon.com are allowed in the environment.
- STATUS (2026-11-29): WORKING. App approved, SPAPI_* vars set, `amazon` and `check` tested.
  First `check` run: 599 products checked, 9 Yes. The owner had also hand-checked 112 products
  in Seller Central ("Restricted - ... (Seller Central, ...)" in Can You Sell?); `check` skips those.
- SAS Buy Sheets (SellerAmp saved products, 3 files in Drive, 268 unique ASINs) were Keepa-looked-up,
  Amazon-checked and added to the master on 2026-11-29 with Search "SAS Buy Sheets (Google Drive)".
  They were mostly health/grocery/beauty (63 Yes of 266), but a Keepa `find` in health, beauty,
  grocery ($15-75, 3-15 FBA, 500 products) on 2026-11-29 gave only 1 Yes of 370: most big
  brands there are gated. Searching by category alone gives about 1% Yes.
- BEST WAY TO FIND SELLABLE PRODUCTS: `python -m sourcing find --approved-brands` searches
  only brands that already have a "Yes" product in the master (all categories, skips
  health/beauty and ASINs already in the master). First run 2026-11-29 ($12-100, 30+ sold/mo,
  2-20 FBA): 129 new products, 71 Yes (55%). Re-run it as new Yes brands are added.
  `--brands NAME ...` searches specific brands.
- `python -m sourcing sellers` (2026-11-29): finds FBA buy-box sellers on approved products,
  pulls multi-brand sellers' storefronts and checks those products. Runs 1 & 2 were added to
  the master on 2026-11-29 (125 products, 20 sellers). Findings: E-Z Ink Pro and CEEBOO are only sold
  by their own seller accounts; uni-ball ZENTO sellers are Japanese importers. Real wholesale
  resellers found: National Hardware Supply (Cashel, Taylor, Martini, Imperial), USA HVAC Supply
  (Climatek, Amrad, Genteq, Jard, GE), Root Supply (Denso, Prothane, Spicer, Dexter Axle), Wizard
  Coin Supply (BCW, Whitman, Capital Plastics, Guardhouse). Next: `find --brands` on those.
- SECTION SEARCH (started 2026-11-29): `python -m sourcing sections --run 4` searches the next
  sub-categories in `sourcing/sections.py` (45 sections: tools, office, crafts, sports, pets,
  auto) for products selling 300-3,000/mo (owner's rule), $12-100, 2-20 FBA. It stops when Keepa
  tokens run low. Results wait in `results_pending/` (committed, one xlsx per section +
  status.json) until `python -m sourcing sections --merge` adds them to the master (deletes
  the files). Scheduled task "Hourly section search" (trig_01M8WLYXANsfhLHVJgSD45PS, :14 past the hour,
  7:14 AM-10:14 PM Eastern only, this session) runs the next batch and commits; delete it when all
  sections are done. QUIET HOURS (owner, 2026-11-30): no updates/messages 11 PM-7 AM Eastern, but
  the detached overnight script (`scripts/overnight_sections.sh`) did NOT work: the container
  sleeps when the session is idle, so the job died after starting (2026-11-30). Searches now
  run 7:14 AM-10:14 PM only.
  `sections --list` shows progress. Merge only after downloading the owner's Drive master.
  2026-11-30 14:46 UTC: owner asked to "merge now": 32 sections + the 16-brand results merged
  (master now 4,369 products, 201 Yes; Buy First 51 brands).
  FINISHED 2026-11-30 15:40 UTC: all 45 sections searched and merged (2,977 section products,
  33 Yes; master 5,054 products, 208 Yes, Buy First 56 brands, Apply To Sell 1,482). Hourly
  scheduled task deleted. Lesson: at 300-3,000 sold/mo almost everything sellable is an
  Amazon-only (Chinese private-label) brand; real wholesale leads were few (Lincoln Electric,
  HomeoPet, Treefrog, Crafty/Gyro-Cut).
- Category search pets, grocery, toys ($12-100, 30+ sold/mo, 2-20 FBA, 600 products) on
  2026-11-29: 0 Yes of 468 (toys mostly "not eligible", likely holiday toy rules). Don't
  repeat plain category searches; they cost tokens and find almost nothing sellable.
- The master has an "Apply To Sell" tab (rebuilt every time the master is saved): brands
  to ask Amazon for approval, best first, with an Apply Link per brand. The owner fills
  "Applied?" (Yes/No/Approved/Denied/Needs invoice); it's kept. After they get approved, run `check`
  (or `check --recheck`) then `find --approved-brands`.
- 2026-11-29: the owner went through Apply To Sell in Seller Central. "Applied?" = "No" (298
  brands) means not approved / needs an invoice; their own column "Minimum Order Needed (units)"
  is the invoice quantity Amazon asks for (216 brands need just 10 units; others 100/200/400).
  Ivtivfu marked "Approved" by the owner, but the API still said approval required at 22:18
  UTC; re-check it later. Any column the owner adds to Apply To Sell or Buy First is kept by
  brand when the tab is rebuilt. ALWAYS download the Drive master before saving it.
- "Suppliers" tab (added 2026-11-30, first tab): companies to contact, researched with web search
  (how to open an account, phone/email/website, terms, watch-outs), ranked by Max Cost % of Price
  (>=50% good, 40-50% needs a good deal, <40% unlikely). Owner tracks Status / Date Contacted /
  Notes. The owner wants to find manufacturers/distributors from our results and reach out
  directly (wholesale prices are behind logins; we can't look them up). Score any price list
  they get with `score`.
- Big-brand rows removed from Apply To Sell (32 brands, incl. the owner's Applied?/min-order
  entries for 3M, Honda, Stihl, SINGER, GE, YETI) are saved in
  `owner_data/apply_to_sell_big_brands_2026-11-29.csv` for when the owner revisits big brands.
- "Buy First" tab (rebuilt on every save): brands you can already sell, best first, with an
  owner "Notes" column (seeded from `marketing/buy_first_notes.json`). "Sellers" tab: sellers
  found by `sellers` (Store Type: single brand / importer / multi brand), owner Notes kept.

## Keep it to one of everything (owner's request, 2026-11-29)
- ONE session for this project, ONE GitHub branch: `main`. Commit and push straight to `main`
  (owner approved). Don't leave extra `claude/...` branches behind; if the session was started
  on one, merge it into main and delete it when done.
- ONE results sheet in Drive: "Master Brand Leads". Brand-search results go into the master
  only; don't upload separate per-search sheets or commit `brand_leads*.xlsx` (gitignored).
  Exception: a scored supplier price list (`score`) is uploaded as its own sheet,
  named "<supplier> Scored <date>".

## Google Drive
- Folder "Amazon seller tools" (folder ID `1L-QtawERfSvxXMu3XWrSUrrhjskvLs68`).
  If that folder is missing, search Drive for it by name before making a new one.
- Upload .xlsx with conversion on (it turns into a Google Sheet), then give the owner the link.

## Master Brand Leads sheet (everything in one place)
- `python -m sourcing find` also adds its results to `master_brand_leads.xlsx` (repo root),
  with "Date Added" and "Search" columns plus Approved / Restricted / Contacted (Yes/No,
  filled in by the owner; Products has Approved / Restricted). Brands/ASINs already in it
  are not re-added.
- Current Drive copy: "Master Brand Leads", file ID `1JhDx8HN1eXmcHfhOCQKmsx0oUYEC8668hiW7gcXHXIw`,
  synced from Drive at modifiedTime `2026-12-05T15:47:50.530Z` (Suppliers 127: +New United Duck/Loctite row, KA-BAR (distributor-only, email for list), Case (dealer app submitted), Spyderco (packet requested); Big Brands 84: +Case 10, KA-BAR 100, Spyderco not accepting). Earlier sync `2026-12-04T15:50:26.161Z` (Suppliers 123: +Kay Dee, OER/Classic Industries, Rhino USA; Blue Ridge Knives replied: works with online sellers, brand-by-brand Amazon bans/MAP, needs resale license + dealer app, $100 min, no prep; Delphi Glass OK for Amazon; Tyler Candle Not now (hostile); Studio M closed). Earlier sync `2026-12-04T03:58:32.435Z` (owner added tab "Big Brands": 81 brands after filling the 22 from the checklist; text values like "Not accepting applications" = blocked, Unit Minimum (Seller Central),
  Minimum Source (verified live vs 'Sheet grind, verify live'); unlock_paper.py reads it and its minimums win. Owner also set Zebra Pen = Not now
  (emails bounced) and Morakniv/Liberty Mountain = application submitted 2026-12-03. Earlier upload 2026-12-04T02:06:23.341Z: Suppliers 120 rows: rows 87-110 got price/max-cost/can-sell; added Not now Bala, Pura, Whisker, iFixit, Art Clay (published bans; Muse's other ~24 not-now names not received), Morakniv (Liberty Mountain, Paul's dealer app), Partanna, BugMD, Veepeak, Sky Team; blank brands 77-86 filled; Outdoor Edge = No go (owner 2026-12-04: storefront + MAP). Priority now numeric. Script scratchpad sup_update.py. LEAD: Tyler gallon B002GDLUTE says Yes ($73.99, max $37.13). Owner added a "Local Distributors" tab and a
  Suppliers "Sign In Info" column (no passwords, only vault notes + business email; never put passwords there: repo is public).
  2026-12-01 03:57 UTC: owner's Apply To Sell edits (all 957 "No" + min-order units) and Suppliers
  notes merged; storefront-stalking + supplier cross-check results merged (master 5,575 products,
  222 Yes; Apply To Sell 1,042, 85 new brands not yet origin-checked: run `brand-check`). Old copies trashed.
- The Drive tool can't edit a sheet in place, so after every `find` or `check` run:
  1. BEFORE running `find`: look up the Drive master's modifiedTime (search_files). If it's
     newer than the time above, the owner edited it: download it (download_file_content,
     exportMimeType xlsx) over `master_brand_leads.xlsx` so their edits are kept.
  2. Run `find` (or `check`) as usual.
  3. Upload `master_brand_leads.xlsx` to the folder as "Master Brand Leads", then trash the
     old master (check canTrash first). Update the file ID above, and the modifiedTime as
     search_files shows it a few seconds after upload (conversion bumps it). Commit.
  4. Give the owner the new master link (it changes each time).

## Website and branding (acehomeandoutdoors.com)
- Owner: Paul Capozza, Fort Pierce, Florida. Business email info@acehomeandoutdoors.com, phone
  860-460-6592 (both OK to show publicly). Started 2019, mostly offline, then online; was an
  operations manager for a retail craft manufacturer. Domain and email are at GoDaddy.
- Site: `website/` (static HTML, published by Netlify per `netlify.toml`). The contact form posts
  to FormSubmit (formsubmit.co -> info@acehomeandoutdoors.com, honeypot `_honey`, redirects to
  thanks.html). Netlify Forms needs their AI agent to turn on in the new UI, so we don't use it.
  FormSubmit sends an activation email on the first submission; the owner must click Activate.
  ISSUE (2026-11-29): activation email never arrived (not in inbox/junk/M365 quarantine).
  Owner will retry tonight on a laptop after adding formsubmit.co as a safe sender. If it
  still fails, switch to Formspree (owner signs up with info@, sends the form ID; action
  becomes https://formspree.io/f/<id>). Owner wants form email on Microsoft (info@), NOT Gmail.
  Logo files, colors, and the one-page PDF are described in `marketing/README.md`.
  The logo is the owner's own design (house, leaf, "ACE", HOME AND OUTDOORS). Don't redesign it.
- STATUS (2026-11-29): LIVE at https://acehomeandoutdoors.netlify.app (Netlify site
  "acehomeandoutdoors", team "ctjoey's team", publishes branch `main`; every push to main
  updates the site). Netlify made it private at first; the owner switched it to public.
  Domain: acehomeandoutdoors.com added in Netlify (primary). GoDaddy DNS changed 2026-11-29:
  A @ -> 75.2.60.5 (was "WebsiteBuilder Site"), CNAME www -> acehomeandoutdoors.netlify.app.
  Email is Microsoft 365 via GoDaddy (MX outlook, autodiscover, msoid, lync, sip, SPF, DMARC):
  never touch those records.
  This cloud session can't reach *.netlify.app (proxy 403), so ask the owner for screenshots.
- The GitHub repo is PUBLIC (master sheet and notes are visible to anyone). Suggested making
  it private; Netlify works with private repos.
