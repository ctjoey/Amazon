"""Build minimum-order baskets from live data (unlock/live.jsonl) -> unlock/Big-Brand-Unlock.xlsx"""
import sys, json, re, pandas as pd, numpy as np
sys.path.insert(0, '/home/user/Amazon')
from sourcing.big_brands import is_big_brand
D = sys.argv[1]; WH = 0.50; DAYS = 120; BUDGET = 2500
paper = pd.read_csv(f'{D}/paper.csv').set_index('Brand')
L = pd.DataFrame([json.loads(l) for l in open(f'{D}/live.jsonl')]); L = L[L.asin.notna()].drop_duplicates('asin')
for k in ('sell_price', 'max_unit_cost', 'monthly_sales', 'sellers', 'your_est_monthly_sales', 'buybox_amazon_pct_90d', 'rating', 'fba_fee'):
    L[k] = pd.to_numeric(L[k], errors='coerce')
L['ratio'] = L.max_unit_cost / L.sell_price
L['rating'] = L.rating.where(L.rating <= 5, L.rating / 10)
L['amz'] = L.buybox_amazon_pct_90d.fillna(0)
L['flag_txt'] = ''
L.loc[L.amz >= 50, 'flag_txt'] += 'Amazon wins buy box; '
L.loc[L.rating < 4.0, 'flag_txt'] += 'under 4 stars; '
L.loc[L.hazmat.astype(str).isin(['True', '1']), 'flag_txt'] += 'hazmat; '
L.loc[L.category.astype(str).str.contains('Health|Beauty', case=False, na=False), 'flag_txt'] += 'health/beauty; '
L.loc[L.category.astype(str).str.contains('Grocery', case=False, na=False), 'flag_txt'] += 'grocery; '
L['strong'] = (L.ratio >= WH) & (L.amz < 50) & (L.rating.fillna(4.5) >= 4.0) & (L.sell_price >= 10) & (L.max_unit_cost > 0)
L['cost'] = L.sell_price * WH
m = L.max_unit_cost
L['profit_u'] = np.maximum(1.05 * m + 2.5, 1.35 * m) - 1.05 * L.cost
L['cap'] = (L.your_est_monthly_sales.fillna(0) * DAYS / 30).clip(upper=300).round()
rows, lines = [], []
for b, g in L.groupby('_brand'):
    need_raw = paper.loc[b, 'Min Units'] if b in paper.index else 'owner checks'
    blocked = not str(need_raw).isdigit() and str(need_raw) != 'owner checks' and not str(need_raw).startswith('0')
    need = int(need_raw) if str(need_raw).isdigit() else (1 if str(need_raw).startswith('0') else 100)
    s = g[g.strong].sort_values('cost')  # cheapest strong lines first = most units per dollar
    units = spend = prof = 0; picked = []
    for _, r in s.iterrows():
        if units >= need: break
        t = int(min(r.cap, need - units))
        if t <= 0: continue
        units += t; spend += t * r.cost; prof += t * r.profit_u
        picked.append((r, t))
        lines.append({'Brand': b, 'ASIN': r.asin, 'Title': str(r.title)[:80], 'Units': t, 'Amazon Price': round(r.sell_price, 2),
            'Max Cost': round(r.max_unit_cost, 2), 'Max Cost %': round(r.ratio, 2), 'Est Cost (50%)': round(r.cost, 2),
            'Est Profit/Unit': round(r.profit_u, 2), 'Sold/Mo': r.monthly_sales, 'Sellers': r.sellers,
            'Your Share/Mo': round(r.your_est_monthly_sales or 0, 1), 'Months To Sell': round(t / max(r.your_est_monthly_sales or 0.1, 0.1), 1),
            'Amazon BB %': r.amz, 'Stars': r.rating, 'Flags': r.flag_txt})
    share = sum((r.your_est_monthly_sales or 0) for r, t in picked)
    rows.append({'Brand': b, 'Big Brand': 'Yes' if is_big_brand(b) else '', 'Min Units': need_raw,
        'Listings Checked': len(g), 'Strong Listings': int(g.strong.sum()),
        'Can Fill Min With Strong Lines': 'Yes' if units >= need else f'No ({units} of {need})',
        'Est Order (50% wholesale)': round(spend), 'Est Profit': round(prof),
        'Months To Sell': round(units / share, 1) if share else None,
        'Fits $2,500': ('No: ' + str(need_raw)) if blocked else ('Yes' if units >= need and spend <= BUDGET else ''),
        'Lines Used': len(picked), 'Best Listing': f"{g.sort_values('monthly_sales', ascending=False).iloc[0].asin}"})
R = pd.DataFrame(rows)
R['_k'] = (R['Fits $2,500'] == 'Yes') * 1e6 + R['Est Profit']
R = R.sort_values('_k', ascending=False).drop(columns='_k')
with pd.ExcelWriter(f'{D}/Big-Brand-Unlock.xlsx') as w:
    R.to_excel(w, sheet_name='Brands', index=False)
    pd.DataFrame(lines).to_excel(w, sheet_name='Basket Lines', index=False)
    L.drop(columns=['strong']).to_excel(w, sheet_name='All Listings', index=False)
pd.set_option('display.width', 250)
print(len(R), 'brands live;', (R['Fits $2,500'] == 'Yes').sum(), 'fit $2,500')
print(R.head(25).to_string(index=False))
