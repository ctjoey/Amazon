"""Owner-facing workbook of the newer-seller research: owner_data/Newer-Sellers-Research.xlsx.
Usage: python scripts/keepa_jobs/make_research_xlsx.py <scratchpad dir>"""
import json, sys, gzip, pandas as pd
S = sys.argv[1]
rows = [json.loads(l) for l in open(S + '/ns/enriched.jsonl')]
P = pd.DataFrame([r for r in rows if r.get('asin')]).rename(columns={
    'brand': 'Brand', 'asin': 'ASIN', 'title': 'Title', 'category': 'Category', 'sell_price': 'Amazon Price',
    'max_unit_cost': 'You Can Pay Up To', 'max_cost_pct_of_price': 'Max Cost % of Price', 'monthly_sales': 'Sold/Mo (listing)',
    'sellers': 'Sellers', 'can_you_sell': 'Can You Sell?', 'your_est_monthly_sales': 'Your Est. Sales/Mo', 'fba_fee': 'FBA Fee'})
P['Amazon Link'] = 'https://www.amazon.com/dp/' + P.ASIN
for c in ['Max Cost % of Price', 'You Can Pay Up To', 'Your Est. Sales/Mo']: P[c] = P[c].astype(float).round(2)
P['_y'] = P['Can You Sell?'].astype(str).str.startswith('Yes')
P = P.sort_values(['_y', 'Max Cost % of Price'], ascending=False)
P = P[['Can You Sell?', 'Brand', 'ASIN', 'Title', 'Amazon Price', 'You Can Pay Up To', 'Max Cost % of Price', 'Sold/Mo (listing)',
       'Your Est. Sales/Mo', 'Sellers', 'Category', 'FBA Fee', 'Amazon Link']]
x = pd.ExcelFile(S + '/ns/newer_sellers.xlsx'); B = pd.read_excel(x, 'Brands'); N = pd.read_excel(x, 'Newer Sellers')
n_sellers = sum(1 for _ in open(S + '/ns/sellers.jsonl'))
last = open(S + '/ns/hourly.log').read().strip().splitlines()[-1][:20]
yes = int(P['Can You Sell?'].astype(str).str.startswith('Yes').sum())
info = pd.DataFrame({'About this file': [
    f'Newer-seller research from Keepa. Last updated {last}. The hourly job adds to it; nothing is checked twice.',
    f'Sellers looked at: {n_sellers:,} (every seller ID checked is saved, so none are re-checked)',
    f'Newer wholesale-style sellers found: {len(N):,} (tab "Newer Sellers")',
    f'Brands those sellers carry: {len(B):,} (tab "Brands")',
    f'Products checked with Amazon "Can you sell it?": {len(P):,} (tab "Products Checked"); Yes = {yes}',
    'You Can Pay Up To = the most you can pay per unit and still make $2.50 profit and 30% return after Amazon fees.']})
with pd.ExcelWriter('owner_data/Newer-Sellers-Research.xlsx') as w:
    info.to_excel(w, sheet_name='About', index=False); P.to_excel(w, sheet_name='Products Checked', index=False)
    B.to_excel(w, sheet_name='Brands', index=False); N.to_excel(w, sheet_name='Newer Sellers', index=False)
print(len(P), len(B), len(N), yes)
