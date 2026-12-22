from cand import *; load_extra()
OUT=pickle.load(open(O+'out0.pkl','rb')); W_=collections.defaultdict(CC); OWN=collections.defaultdict(CC)
for s,(sx,L,on,K,W,a,b,p,un) in OUT.items():
    if not OT[s]['street_crowd']: continue
    for i,w in K:
        if i in G and G[i][1] in(10,18): W_[i,sx][w]+=1; OWN[i][s]+=1
print('layers worn in the street crowd',len(W_),CC((sx,GT[i]['type']) for i,sx in W_).most_common(40))
LAY={}; c=CC()
for (i,sx),v in W_.items():
    for w,n in v.most_common():
        x=worn(i,w)
        if x and x[2] is not None and x[3]==sx and not x[1]&(SHEER|PROXY) and i not in CHILD: LAY.setdefault((i,sx),(w,OWN[i].most_common(1)[0][0])); break
    else: c['not measured']+=1
print(len(LAY),c)
for sx in(1,2):
    q=[(i,LAY[i,sx][0]) for i,x in LAY if x==sx]; el=[(i,w) for i,w in q if not level(sx,worn(i,w)[4])[0]>=1 or not worn(i,w)[4]&LV[sx][0]]
    print('FM'[sx-1],len(q),'cover the elbows',len(el),'models',len({G[i][9] for i,_ in el}),'open',sum(bool(worn(i,w)[1]&OPEN) for i,w in el),'poor ok',CC(GT[i]['poor_ok'] for i,_ in el),'world',CC(GT[i]['world'].split(':')[0] for i,_ in el),CC(GT[i]['type'] for i,_ in el).most_common(12))
pickle.dump(LAY,open(O+'lay.pkl','wb'))
