import json,pandas as pd,time
S='/tmp/claude-0/-home-user-Amazon/1edf67c1-66c0-595e-a6d8-a4ac7c4cac71/scratchpad'
v=json.load(open(S+'/deep2/vet.json'))
live={}
for l in open(S+'/deep2/live.jsonl'):
    r=json.loads(l)
    if r.get('asin'): live[r['asin']]=r
now_km=(time.time()/60)-21564000
out=[]
def g(a,i):
    try:
        x=a[i]; return None if x is None or x<0 else x
    except Exception: return None
for a,p in v.items():
    s=p.get('stats') or {}; cur=s.get('current') or []; av=s.get('avg90') or []; mn=s.get('min') or []
    csv=p.get('csv') or []
    def last(i):
        h=csv[i] if i<len(csv) and csv[i] else None
        return h[-1] if h else None
    bb=s.get('buyBoxStats') or {}
    tot=sorted(bb.items(),key=lambda x:-x[1].get('percentageWon',0))
    amz=bb.get('ATVPDKIKX0DER',{}).get('percentageWon',0)
    offs=p.get('offers') or []
    liveo=[offs[i] for i in (p.get('liveOffersOrder') or []) if i<len(offs)]
    new_live=[o for o in liveo if o.get('condition')==1]
    fba=[o for o in new_live if o.get('isFBA')]
    recent=[o for o in offs if o.get('condition')==1 and o.get('lastSeen',0)>now_km-60*24*90]
    L=live.get(a,{})
    lp=g(cur,4) or last(4)
    out.append(dict(brand=L.get('_brand'),asin=a,title=(p.get('title') or '')[:55],sold=p.get('monthlySold'),
        bb_now=(g(cur,18) or 0)/100,bb_avg90=(g(av,18) or 0)/100, list_price=(lp or 0)/100,
        rating=(last(16) or 0)/10, reviews=last(17),
        amz_bb=amz, bb_winners=len(bb), top=f"{tot[0][1].get('percentageWon')}%" if tot else '',
        new_offers=len(new_live), fba_offers=len(fba), sellers_90d=len(recent),
        max_cost=round(L.get('max_unit_cost') or 0,2), fee=L.get('fba_fee')))
df=pd.DataFrame(out)
df['P']=df[['bb_now','bb_avg90']].replace(0,pd.NA).min(axis=1)
df['cost_at_half_list']=df.list_price/2
df['ok_at_half_list']=(df.cost_at_half_list>0)&(df.cost_at_half_list<=df.max_cost)
df=df.sort_values(['brand','sold'],ascending=[True,False])
pd.set_option('display.width',260)
print(df[['brand','asin','sold','P','list_price','max_cost','cost_at_half_list','ok_at_half_list','rating','reviews','amz_bb','bb_winners','top','new_offers','fba_offers','sellers_90d','title']].to_string(max_colwidth=40))
df.to_csv(S+'/deep2/vet.csv',index=False)
