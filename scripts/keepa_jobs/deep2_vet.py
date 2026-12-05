import sys,json,time,os
sys.path.insert(0,'/home/user/Amazon')
from sourcing.keepa_api import KeepaClient
S=sys.argv[1]; asins=[a.strip() for a in open(S+'/vet_asins.txt') if a.strip()]
c=KeepaClient(); c.log=lambda m:None
out=S+'/vet.json'; res=json.load(open(out)) if os.path.exists(out) else {}
todo=[a for a in asins if a not in res]
for i in range(0,len(todo),5):
    chunk=todo[i:i+5]
    d=c._get('product',{'domain':1,'asin':','.join(chunk),'stats':90,'buybox':1,'offers':20,'rating':1})
    for p in d.get('products',[]):
        res[p['asin']]=p
    json.dump(res,open(out,'w')); print(i+len(chunk),'tokens',d.get('tokensLeft'),flush=True)
    if d.get('tokensLeft',999)<60: time.sleep(70)
