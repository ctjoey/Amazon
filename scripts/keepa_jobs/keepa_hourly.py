"""Hourly Keepa job: spend the hour's token bucket.
1) Crawl more sellers (1 token each) via competitor lists -> ns/sellers.jsonl
2) Re-run ns_analyze.py (newer wholesale-style sellers -> brands)
3) Enrich new brands they carry: top products, max pay, Can You Sell -> ns/enriched.jsonl"""
import json, sys, os, subprocess, datetime as dt
sys.path.insert(0, '/home/user/Amazon')
import pandas as pd
from sourcing.keepa_api import KeepaClient
from sourcing.finder import build_selection, lookup_products
from sourcing.scoring import Settings
S = os.path.dirname(os.path.abspath(__file__)); N = f'{S}/ns'
AMZ = {'ATVPDKIKX0DER', 'A2L77EE7U53NWQ'}
CRAWL_RESERVE = int(os.environ.get('CRAWL_RESERVE', 1500)); END_RESERVE = 150
# 0) big-brand unlock live pass first (resumable; skipped once finished or if already running)
if subprocess.run(['pgrep', '-f', '[u]nlock_live.py'], capture_output=True).returncode != 0:
    try:
        subprocess.run([sys.executable, '-W', 'ignore', f'{S}/unlock_live.py', f'{S}/unlock'], cwd='/home/user/Amazon',
                       timeout=2400, capture_output=True)
    except subprocess.TimeoutExpired:
        pass
    subprocess.run([sys.executable, '-W', 'ignore', f'{S}/unlock_analyze.py', f'{S}/unlock'], cwd='/home/user/Amazon', capture_output=True)
c = KeepaClient(); c.log = lambda m: None
start = c.token_status()['tokensLeft']
# 1) crawl
done, queue = set(), []
for l in open(f'{N}/sellers.jsonl'):
    v = json.loads(l); done.add(v['sellerId']); queue += [x['sellerId'] for x in v.get('competitors') or []]
queue = [q for q in dict.fromkeys(queue) if q not in done and q not in AMZ]
n = 0
with open(f'{N}/sellers.jsonl', 'a') as f:
    while queue and (c.tokens_left or start) > CRAWL_RESERVE + 100:
        batch, queue = queue[:100], queue[100:]
        d = c._get('seller', {'domain': 1, 'seller': ','.join(batch)})
        for sid, v in (d.get('sellers') or {}).items():
            v.pop('csv', None); v.pop('recentFeedback', None); v.pop('sellerCategoryStatistics', None)
            f.write(json.dumps(v) + '\n'); done.add(sid); n += 1
            queue += [x['sellerId'] for x in v.get('competitors') or [] if x['sellerId'] not in done and x['sellerId'] not in AMZ]
        queue = list(dict.fromkeys(q for q in queue if q not in done))
# 2) analyze
subprocess.run([sys.executable, '-W', 'ignore', f'{S}/ns_analyze.py'], cwd='/home/user/Amazon', capture_output=True)
# 3) enrich
B = pd.read_excel(f'{N}/newer_sellers.xlsx', sheet_name='Brands')
checked = set()
if os.path.exists(f'{N}/enriched.jsonl'):
    checked = {json.loads(l)['_brand'] for l in open(f'{N}/enriched.jsonl')}
cand = B[(B['In Master'] == 'New') & (B['Big Brand'] != 'Yes') & (B['Retail-store brand'] != 'Yes')
         & (B['Amazon-only Chinese'] != 'Yes') & ~B['Brand'].isin(['generic', 'unbranded', 'nan'])
         & ((B['Newer Sellers Carrying It'] >= 2) | (B['Their Products'] >= 8))
         & ~B['Brand'].isin(checked)]
from sourcing.amazon_api import AmazonClient, configured
amz = AmazonClient() if configured() else None
s = Settings(); nb = 0
with open(f'{N}/enriched.jsonl', 'a') as f:
    for b in cand['Brand']:
        if (c.tokens_left or 0) < END_RESERVE + 60:
            break
        sel = build_selection([], 10, 150, 30, 1, 30, brands=[b])
        try:
            asins = c.finder(sel, per_page=50)[:5]
            prods = lookup_products(c, asins, s, buybox=True, amazon=amz, drop_big_brands=False) if asins else pd.DataFrame()
        except Exception as e:
            print('ERR', b, e); continue
        nb += 1
        if prods.empty:
            f.write(json.dumps({'_brand': b, 'asin': None}) + '\n')
        for _, r in prods.iterrows():
            f.write(json.dumps({'_brand': b, **{k: (None if pd.isna(v) else v) for k, v in r.items()
                    if k in ('asin', 'brand', 'title', 'category', 'sell_price', 'max_unit_cost', 'max_cost_pct_of_price',
                             'monthly_sales', 'sellers', 'your_est_monthly_sales', 'can_you_sell', 'fba_fee', 'weight_g')}}, default=str) + '\n')
        f.flush()
end = c.token_status()['tokensLeft']
msg = f"{dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC crawled {n} sellers (total {len(done)}), enriched {nb} brands ({len(cand)-nb} waiting), tokens {start}->{end}"
open(f'{N}/hourly.log', 'a').write(msg + '\n'); print(msg)
# refresh the owner-facing workbook (owner_data/Newer-Sellers-Research.xlsx)
try:
    import subprocess
    subprocess.run(['python3', '/home/user/Amazon/scripts/keepa_jobs/make_research_xlsx.py', '/tmp/claude-0/-home-user-Amazon/1edf67c1-66c0-595e-a6d8-a4ac7c4cac71/scratchpad'],
                   cwd='/home/user/Amazon', capture_output=True, timeout=300)
except Exception as e:
    print('research xlsx error', e)
# when the seller crawl has nothing left, use the hour's tokens for brand-wide checks (deep2: top 20 listings per brand)
if n == 0:
    import subprocess
    r = subprocess.run(['timeout', '2700', 'python3', '-W', 'ignore', '/tmp/claude-0/-home-user-Amazon/1edf67c1-66c0-595e-a6d8-a4ac7c4cac71/scratchpad/deep2_live.py',
                        '/tmp/claude-0/-home-user-Amazon/1edf67c1-66c0-595e-a6d8-a4ac7c4cac71/scratchpad/deep2'], cwd='/home/user/Amazon', capture_output=True, text=True)
    done_b = len({__import__('json').loads(l)['_brand'] for l in open('/tmp/claude-0/-home-user-Amazon/1edf67c1-66c0-595e-a6d8-a4ac7c4cac71/scratchpad/deep2/live.jsonl')})
    open(f'{N}/hourly.log', 'a').write(f"{dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC brand-wide checks: {done_b} brands done\n"); print('brand-wide checks done', done_b)
