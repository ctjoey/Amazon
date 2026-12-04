import json, sys, os, datetime as dt
from collections import defaultdict
import pandas as pd
sys.path.insert(0, '/home/user/Amazon')
from sourcing.big_brands import is_big_brand
S = os.path.dirname(os.path.abspath(__file__))
def km2date(k): return dt.datetime.utcfromtimestamp((int(k) + 21564000) * 60).date()
CUT = (int(dt.datetime(2025, 1, 1).timestamp()) // 60) - 21564000
rows = []
for l in open(f'{S}/ns/sellers.jsonl'):
    v = json.loads(l); addr = v.get('address') or []
    bs = [b for b in (v.get('sellerBrandStatistics') or []) if isinstance(b, dict) and b.get('brand')]
    tot = sum(b.get('productCount') or 0 for b in bs) or 1
    rc = v.get('ratingCount') or [0, 0, 0, 0]
    sz = v.get('totalStorefrontAsins'); sz = sz[-1] if isinstance(sz, list) and sz else None
    rows.append(dict(id=v['sellerId'], name=v.get('sellerName') or '', country=str(addr[-1]).upper() if addr else '',
        state=str(addr[-3]) if len(addr) >= 3 else '', china=bool(v.get('shipsFromChina')), fba=bool(v.get('hasFBA')),
        since=v.get('trackedSince') or 0, life=rc[-1] if rc else 0, r30=v.get('ratingsLast30Days') or 0, size=sz,
        nbrands=len(bs), topshare=max([(b.get('productCount') or 0) / tot for b in bs] or [1]), brands=bs))
d = pd.DataFrame(rows)
d['first_seen'] = d['since'].map(lambda k: km2date(k) if k else None)
RETAIL = {'bath & body works','gap','trader joe\'s','ecosmart','husky','commercial electric','great value','athletic works',
 'better homes and gardens','banana republic factory','carter\'s','ryobi','victoria beckham','mainstays','up&up','hdx','kirkland signature',
 'member\'s mark','ozark trail','time and tru','wonder nation','george','pen+gear','cat & jack','room essentials','threshold','hyde & eek',
 'wondershop','sonoma','old navy','gap factory','j.crew','j.crew factory','loft','ann taylor','aerie','american eagle','abercrombie & fitch',
 'hollister','h&m','zara','forever 21','torrid','lane bryant','kohl\'s','so','lc lauren conrad','apt. 9','croft & barrow','tek gear',
 'jumping beans','sonoma goods for life','food lion','kroger','publix','h-e-b','365 by whole foods market','good & gather','favorite day',
 'market pantry','sam\'s choice','equate','spring valley','parent\'s choice','hart','hyper tough','glacier bay','home decorators collection',
 'project source','style selections','allen + roth','kobalt','origin 21','craftsman','dewalt','milwaukee','victoria\'s secret','pink',
 'disney','marvel','star wars','paw patrol','pokemon','lego','barbie','hot wheels','funko','nike','adidas','under armour','apple','samsung',
 'generic','unbranded','bambu lab','rhode','jellycat','dollar general','clover valley','wiggles & wags','wiggles and wags','top fin',
 'bluey','squishmallows','stanley','owala','yeti','hydro flask','sol de janeiro','drunk elephant','lululemon','crocs','skechers'}
d['retail_hits'] = d.brands.map(lambda bs: sum(str(b['brand']).lower().strip() in RETAIL for b in bs))
d['depth'] = d.brands.map(lambda bs: (sum(b.get('productCount') or 0 for b in bs) / len(bs)) if bs else 0)
newer = d[(d.retail_hits <= 1) & (d.depth >= 3) & (d.country == 'US') & ~d.china & d.fba & (d.since >= CUT) & (d.life < 500) & (d.nbrands >= 3) & (d.topshare < 0.6)]
print(f'{len(d)} sellers crawled; wholesale-style filter on; US {sum(d.country=="US")}; newer US multi-brand FBA sellers (first seen 2025+, <500 lifetime ratings): {len(newer)}')
origin = json.load(open('/home/user/Amazon/owner_data/brand_origin.json'))
M = '/home/user/Amazon/master_brand_leads.xlsx'
P = pd.read_excel(M, sheet_name='Products'); A = pd.read_excel(M, sheet_name='Apply To Sell'); SU = pd.read_excel(M, sheet_name='Suppliers')
yes = set(P.loc[P['Can You Sell?'].astype(str).str.startswith('Yes'), 'Brand'].astype(str).str.lower().str.strip())
inmaster = set(P['Brand'].astype(str).str.lower().str.strip())
amin = {str(b).lower().strip(): m for b, m in zip(A['Brand'], A['Minimum Order Needed (units)'])}
sup = ' '.join((SU['Brand'].astype(str) + ' ' + SU['Company'].astype(str)).str.lower())
agg = defaultdict(lambda: dict(sellers=set(), products=0, ranks=[], names=[]))
for _, r in newer.iterrows():
    for b in r.brands:
        k = str(b['brand']).lower().strip(); a = agg[k]
        a['sellers'].add(r['id']); a['products'] += b.get('productCount') or 0
        if b.get('avg30SalesRank'): a['ranks'].append(b['avg30SalesRank'])
        if len(a['names']) < 4: a['names'].append(r['name'])
out = []
for k, a in agg.items():
    o = origin.get(k, {})
    out.append({'Brand': k, 'Newer Sellers Carrying It': len(a['sellers']), 'Their Products': a['products'],
        'Avg Sales Rank': int(sum(a['ranks']) / len(a['ranks'])) if a['ranks'] else None,
        'Example Sellers': ', '.join(a['names']),
        'You Can Sell Now (some products)': 'Yes' if k in yes else '',
        'Apply To Sell Min Units': amin.get(k, ''), 'In Master': 'Yes' if k in inmaster else 'New',
        'On Suppliers Tab': 'Yes' if k in sup else '', 'Big Brand': 'Yes' if is_big_brand(k) else '',
        'Amazon-only Chinese': 'Yes' if o.get('amazon_only') else '', 'Retail-store brand': 'Yes' if k in RETAIL else ''})
B = pd.DataFrame(out).sort_values(['Newer Sellers Carrying It', 'Their Products'], ascending=False)
newer_out = newer.assign(**{'Top Brands': newer.brands.map(lambda bs: ', '.join(f"{b['brand']} ({b.get('productCount')})" for b in bs[:8])),
    'Store': newer.id.map(lambda s: f'https://www.amazon.com/s?me={s}')}).drop(columns=['brands', 'since', 'china', 'fba'])
with pd.ExcelWriter(f'{S}/ns/newer_sellers.xlsx') as w:
    B.to_excel(w, sheet_name='Brands', index=False); newer_out.sort_values('r30', ascending=False).to_excel(w, sheet_name='Newer Sellers', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 60)
print(B.head(40).to_string(index=False))
