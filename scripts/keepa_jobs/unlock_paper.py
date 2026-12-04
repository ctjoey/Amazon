import sys, re, pandas as pd, numpy as np
sys.path.insert(0, '/home/user/Amazon')
from sourcing.big_brands import is_big_brand
from sourcing.origin import is_amazon_only
M = '/home/user/Amazon/master_brand_leads.xlsx'
P = pd.read_excel(M, sheet_name='Products'); A = pd.read_excel(M, sheet_name='Apply To Sell')
BB = pd.read_csv('/home/user/Amazon/owner_data/apply_to_sell_big_brands_2026-11-29.csv')
norm = lambda s: re.sub(r'[^a-z0-9]', '', str(s).lower())
mins = {}
for df in (A, BB):
    for b, m in zip(df['Brand'], pd.to_numeric(df['Minimum Order Needed (units)'], errors='coerce')):
        if pd.notna(m): mins[norm(b)] = int(m)
TAB = pd.read_excel(M, sheet_name='Big Brands')  # owner's verified minimums (2026-12-04) win
for b, m in zip(TAB['Brand'], pd.to_numeric(TAB['Unit Minimum (Seller Central)'], errors='coerce')):
    if pd.notna(m): mins[norm(b)] = int(m)
TABN = {norm(b): b for b in TAB['Brand']}
TEXT = {norm(b): str(v) for b, v in zip(TAB['Brand'], TAB['Unit Minimum (Seller Central)'])
        if pd.notna(v) and not str(v).replace('.0', '').isdigit()}
P['_b'] = P['Brand'].map(norm); P = P[P['_b'] != '']
P['big'] = P['Brand'].map(is_big_brand)
cands = {b for b, m in mins.items() if 100 <= m <= 400} | set(P.loc[P.big, '_b']) | set(TABN)
WHOLESALE = 0.50   # assumed wholesale = 50% of Amazon price
DAYS = 120         # sell-through window (B7 is a flag; 90 target)
rows = []
for b in cands:
    g = P[P._b == b].copy()
    if g.empty:
        rows.append({'Brand': TABN.get(b, b), 'Big Brand': 'Yes', 'Min Units': mins.get(b, TEXT.get(b, 'owner checks')), 'Products In Master': 0,
                     'Can Fill Minimum': 'unknown', 'Total Sales/Mo (brand)': 0})
        continue
    name = g['Brand'].mode()[0]
    if is_amazon_only(name): continue
    g['price'] = g['Sell Price']; g['maxpay'] = g['Max You Can Pay']
    g['share'] = pd.to_numeric(g['Your Est. Sales/Mo'], errors='coerce').fillna(0)
    g['ratio'] = g.maxpay / g.price
    good = g[(g.ratio >= WHOLESALE) & (g.price >= 10)].sort_values('share', ascending=False)
    cap = (good.share * DAYS / 30).clip(upper=200).round()
    cost = good.price * WHOLESALE
    profit_u = good.maxpay * 1.0 - cost + 2.5   # maxpay already leaves $2.50; extra margin if cost < maxpay
    m = mins.get(b)
    need = m or 100
    # fill cheapest-first? fill by best margin % first until need units
    order = good.assign(cap=cap, cost=cost, pu=profit_u).sort_values('ratio', ascending=False)
    units = spend = prof = 0; lines = []
    for _, r in order.iterrows():
        if units >= need: break
        take = int(min(r.cap, need - units))
        if take <= 0: continue
        units += take; spend += take * r.cost; prof += take * r.pu
        lines.append(f"{r.ASIN} x{take} (${r.price:.2f}, max ${r.maxpay:.2f})")
    rows.append({'Brand': name, 'Big Brand': 'Yes' if g.big.any() else '', 'Min Units': m if m else TEXT.get(b, 'owner checks'),
        'Products In Master': len(g), 'Strong Lines (max cost >=50%)': len(good),
        'Units Sellable In 120 Days (strong lines)': int(cap.sum()),
        'Can Fill Minimum': 'Yes' if units >= need else 'No',
        'Est Order Cost (at 50% wholesale)': round(spend), 'Est Profit': round(prof),
        'Fits $2,500': 'Yes' if units >= need and spend <= 2500 else '',
        'Basket': '; '.join(lines[:8]), 'Can You Sell Any Now': 'Yes' if g['Can You Sell?'].astype(str).str.startswith('Yes').any() else '',
        'Total Sales/Mo (brand)': int(pd.to_numeric(g['Sales/Mo (all sellers)'], errors='coerce').fillna(0).sum())})
R = pd.DataFrame(rows)
R['_k'] = (R['Fits $2,500'] == 'Yes') * 1e6 + R['Est Profit']
R = R.sort_values('_k', ascending=False).drop(columns='_k')
R.to_csv(f'{sys.argv[1]}/paper.csv', index=False)
print(len(cands), len(R), (R['Fits $2,500'] == 'Yes').sum(), (R['Can Fill Minimum'] == 'Yes').sum())
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 40)
print(R.drop(columns=['Basket']).head(45).to_string(index=False))
