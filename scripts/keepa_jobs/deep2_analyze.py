import json, pandas as pd, sys
S='/tmp/claude-0/-home-user-Amazon/1edf67c1-66c0-595e-a6d8-a4ac7c4cac71/scratchpad'
rows=[json.loads(l) for l in open(S+'/deep2/live.jsonl')]
df=pd.DataFrame([r for r in rows if r.get('asin')])
for c in ['sell_price','max_unit_cost','max_cost_pct_of_price','monthly_sales','sellers','buybox_amazon_pct_90d','rating','review_count','your_est_monthly_sales']:
    df[c]=pd.to_numeric(df.get(c),errors='coerce')
df['amz']=df.amazon_sells.astype(bool).astype(int)*100
df['strong']=(df.max_cost_pct_of_price>=0.45)&(df.amz<50)&(df.monthly_sales>=50)&((df.rating.isna())|(df.rating>=4.0))&(df.sellers>=2)
g=df.groupby('_brand').agg(listings=('asin','count'),strong=('strong','sum'),
   sales=('monthly_sales','sum'),amz_avg=('amz','mean'),
   strong_sales=('monthly_sales',lambda s: s[df.loc[s.index,'strong']].sum()),
   yes=('can_you_sell',lambda s:(s.astype(str).str.startswith('Yes')).sum())).sort_values('strong_sales',ascending=False)
print(g.to_string())
if len(sys.argv)>1:
    for b in sys.argv[1:]:
        print('\n==',b)
        print(df[df._brand==b].sort_values('monthly_sales',ascending=False)[['asin','sell_price','max_unit_cost','max_cost_pct_of_price','monthly_sales','sellers','amz','rating','can_you_sell','strong','title']].head(12).to_string(max_colwidth=45))
