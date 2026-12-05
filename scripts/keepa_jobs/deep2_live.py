import sys, os, json, pandas as pd
sys.path.insert(0, '/home/user/Amazon')
from sourcing.keepa_api import KeepaClient, products_to_frame
from sourcing.finder import build_selection, enrich
from sourcing.scoring import Settings
D = sys.argv[1]; brands = [b.strip() for b in open(f'{D}/brands.txt') if b.strip()]
out = f'{D}/live.jsonl'
done = {json.loads(l)['_brand'] for l in open(out)} if os.path.exists(out) else set()
c = KeepaClient(); c.log = lambda m: None; s = Settings()
with open(out, 'a') as f:
    for b in brands:
        if b in done: continue
        if c.tokens_left is not None and c.tokens_left < 150: print('low tokens, stop'); break
        try:
            asins = c.finder(build_selection([], 8, 400, 20, 1, 60, brands=[b]), per_page=50)[:20]
            prods = c.products(asins, by='asin', buybox=True) if asins else []
            df = enrich(products_to_frame(prods), s) if prods else pd.DataFrame()
        except Exception as e:
            print('ERR', b, str(e)[:200], flush=True); continue
        if df.empty: f.write(json.dumps({'_brand': b, 'asin': None}) + '\n')
        for _, r in df.iterrows():
            f.write(json.dumps({'_brand': b, **{k: (None if (not isinstance(v, (list, dict)) and pd.isna(v)) else v) for k, v in r.items()
                    if k in ('asin','brand','title','category','sell_price','max_unit_cost','max_cost_pct_of_price','monthly_sales','sellers',
                             'your_est_monthly_sales','buybox_amazon_pct_90d','amazon_sells','fba_fee','weight_g','rating','review_count',
                             'hazmat','package_qty','can_you_sell','list_price')}}, default=str) + '\n')
        f.flush(); print(b, len(df), 'tokens', c.tokens_left, flush=True)
