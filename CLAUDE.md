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
- Tools live in `sourcing/` (see README.md; `python -m sourcing --help`). Keepa key is in the `KEEPA_API_KEY`
  environment variable. Never print it or ask them to paste it in chat.

## Amazon "Can you sell it?" check (SP-API)
- Code: `sourcing/amazon_api.py`. Needs env vars SPAPI_CLIENT_ID, SPAPI_CLIENT_SECRET,
  SPAPI_REFRESH_TOKEN, SPAPI_SELLER_ID, which the owner adds in the cloud environment's
  settings (never in chat). The app needs the "Product Listing" role.
- `python -m sourcing amazon` tests the connection. `find` checks every product
  automatically when it's set up. `python -m sourcing check` checks master products that
  weren't checked yet and fills blank Approved/Restricted cells (never overwrites the owner's).
- Hosts api.amazon.com and sellingpartnerapi-na.amazon.com are allowed in the environment.
- STATUS (2026-11-29): developer profile was approved Jun 2026 but needed re-registration
  (Production app type was greyed out). Owner resubmitted it today as Private developer
  with roles Product Listing + Pricing; now "under review". Old app "FBA Opportunity
  Finder" is Suppressed; ignore it. NEXT when owner says "approved": Developer Central >
  + Add new app client > name "Ace Sourcing Check", SP API, Production, roles Product
  Listing + Pricing > Save. Then LWA credentials "View" (client ID + secret) and
  Authorize (refresh token); Merchant Token from Seller Central > Settings > Account Info
  > Business Information. Owner saves the 4 values as SPAPI_* env vars in the cloud
  environment settings (not in chat), starts a new session, then run
  `python -m sourcing amazon` and `python -m sourcing check`.

## Results go to Google Drive automatically
- Every time you run a tool that saves an .xlsx (`find`, `score`), upload it to
  Google Drive as a Google Sheet right away, without being asked.
- Put it in the "Amazon seller tools" folder (folder ID `1L-QtawERfSvxXMu3XWrSUrrhjskvLs68`).
  If that folder is missing, search Drive for it by name before making a new one.
- Name it by tool and date, e.g. "Brand Leads 2026-11-29" or "<supplier> Scored 2026-11-29".
  Upload the .xlsx with conversion on (it turns into a Google Sheet).
- Then give the owner the sheet link.

## Master Brand Leads sheet (everything in one place)
- `python -m sourcing find` also adds its results to `master_brand_leads.xlsx` (repo root),
  with "Date Added" and "Search" columns plus Approved / Restricted / Contacted (Yes/No,
  filled in by the owner; Products has Approved / Restricted). Brands/ASINs already in it
  are not re-added.
- Current Drive copy: "Master Brand Leads", file ID `1Ojxhjg9C7tC2FNSSm5DEYlMTkLYZn6V7uvDPaEfaadA`,
  modifiedTime after last upload `2026-11-29T12:48:19.975Z`.
- The Drive tool can't edit a sheet in place, so after every `find` run:
  1. BEFORE running `find`: look up the Drive master's modifiedTime (search_files). If it's
     newer than the time above, the owner edited it: download it (download_file_content,
     exportMimeType xlsx) over `master_brand_leads.xlsx` so their edits are kept.
  2. Run `find` as usual and upload its own dated sheet (see above).
  3. Upload `master_brand_leads.xlsx` to the folder as "Master Brand Leads", then trash the
     old master (check canTrash first). Update the file ID above, and the modifiedTime as
     search_files shows it a few seconds after upload (conversion bumps it). Commit.
  4. Give the owner the new master link (it changes each time) as well as the new sheet.
