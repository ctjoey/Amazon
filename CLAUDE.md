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
- Tools live in `sourcing/` (see README.md). Keepa key is in the `KEEPA_API_KEY`
  environment variable. Never print it or ask them to paste it in chat.

## Results go to Google Drive automatically
- Every time you run a tool that saves an .xlsx (`find`, `score`), upload it to
  Google Drive as a Google Sheet right away, without being asked.
- Put it in the "Amazon seller tools" folder (folder ID `1L-QtawERfSvxXMu3XWrSUrrhjskvLs68`).
  If that folder is missing, search Drive for it by name before making a new one.
- Name it by tool and date, e.g. "Brand Leads 2026-11-29" or "<supplier> Scored 2026-11-29".
  Upload the .xlsx with conversion on (it turns into a Google Sheet).
- Then give the owner the sheet link.
