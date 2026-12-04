"""Pilot: crawl sellers via Keepa (1 token/seller), starting from buy box sellers on our best
products + known Sellers tab, expanding through each seller's 'competitors' list."""
import json, sys, time, os
import pandas as pd
sys.path.insert(0, '/home/user/Amazon')
from sourcing.keepa_api import KeepaClient
S = os.path.dirname(os.path.abspath(__file__)); OUT = f'{S}/ns/sellers.jsonl'
MAX = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
c = KeepaClient(); c.log = lambda m: print(m, flush=True)
AMZ = {'ATVPDKIKX0DER', 'A2L77EE7U53NWQ'}
done = {}
if os.path.exists(OUT):
    for l in open(OUT): d = json.loads(l); done[d['sellerId']] = d
queue = []
if not done:
    t = pd.read_excel('/home/user/Amazon/master_brand_leads.xlsx', sheet_name='Sellers')
    queue += t['Seller ID'].astype(str).tolist()
    asins = pd.read_csv(f'{S}/t10/shortlist.csv')['asin'].tolist()
    p = pd.read_excel('/home/user/Amazon/master_brand_leads.xlsx', sheet_name='Products')
    asins += p[p['Can You Sell?'].astype(str).str.startswith('Yes')].sort_values('Sales/Mo (all sellers)', ascending=False)['ASIN'].head(150).tolist()
    for i in range(0, len(asins), 100):
        d = c._get('product', {'domain': 1, 'asin': ','.join(asins[i:i+100]), 'buybox': 1, 'days': 90})
        for pr in d.get('products') or []:
            queue += [k for k in (pr.get('buyBoxSellerIdHistory') or [])[1::2] if k and k not in AMZ and k != '-1']
            queue += [k for k in (pr.get('buyBoxStats') or {}) if k not in AMZ]
        print('seeds', len(set(queue)), 'tokens', c.tokens_left, flush=True)
else:
    for d in done.values():
        queue += [x['sellerId'] for x in d.get('competitors') or []]
queue = [q for q in dict.fromkeys(queue) if q not in done and q not in AMZ]
f = open(OUT, 'a'); n = 0
while queue and n < MAX:
    batch, queue = queue[:100], queue[100:]
    d = c._get('seller', {'domain': 1, 'seller': ','.join(batch)})
    for sid, v in (d.get('sellers') or {}).items():
        v.pop('csv', None); v.pop('recentFeedback', None)
        f.write(json.dumps(v) + '\n'); done[sid] = v; n += 1
        for x in v.get('competitors') or []:
            if x['sellerId'] not in done and x['sellerId'] not in AMZ: queue.append(x['sellerId'])
    queue = list(dict.fromkeys(q for q in queue if q not in done))
    f.flush(); print(f'{len(done)} sellers, queue {len(queue)}, tokens {c.tokens_left}', flush=True)
