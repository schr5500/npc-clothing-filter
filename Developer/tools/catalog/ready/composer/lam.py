"""how much weight the story distance gets beside the learnt score: held-out test B"""
from cand import *; import glob
SH={}; res=collections.defaultdict(lambda:np.zeros(2)); LAM=(0,.25,.5,.75,1,1.5,2,4,50)
tot=0
for f in sorted(glob.glob(O+'z_*.pkl')):
    sex,src,dst=re.search(r'z_(.)_(\w+?)_(\w+)\.pkl',f).groups(); Q,C,OK,Z,we,ZP=pickle.load(open(f,'rb')); sx={'F':1,'M':2}[sex]; sh=SH.setdefault((sx,dst),Shelf(sx,dst))
    ci={c:j for j,c in enumerate(C)}; mj=np.array([ci.get(m,-1) for m in sh.model]); per=collections.defaultdict(lambda:np.zeros(2)); W=we.sum(); st_g=np.zeros(3)
    rng=np.random.default_rng(0); pick=rng.permutation(len(Q))[:900]; W=we[pick].sum()
    for a in pick:
        s,i,t=Q[a]; o=OT[s]; rest=[j for j in MEMB.get(s,()) if j!=i]; S=steps(sh,o,i,rest); gd=sh.guard(o); S=S+np.where(gd==2,50,np.where(gd==1,3,0))
        best=np.full(len(C)+1,99.); np.minimum.at(best,mj,S); best=best[:-1]; z=Z[a]-np.log(np.exp(Z[a]-Z[a].max()).sum())-Z[a].max()
        ok=OK[a]&(best<99); tt=set(t)
        for l in LAM:
            q=np.where(ok,(z if l<50 else 0)-min(l,50)*best,-1e9); top=np.argsort(-q,kind='stable')[:8]; h=[x in tt for x in top]; per[l]+=we[a]*np.array([h[0],any(h)])/W
        q=np.where(ok&(best<50),z,-1e9); top=np.argsort(-q,kind='stable')[:8]; h=[x in tt for x in top]; per['guards only']+=we[a]*np.array([h[0],any(h)])/W
        top=np.argsort(-np.where(OK[a],Z[a],-1e9))[:8]; h=[x in tt for x in top]; per['score only']+=we[a]*np.array([h[0],any(h)])/W
        st_g+=we[a]/W*np.array([np.mean([best[x]>=50 for x in top]),np.mean([best[x]<50 for x in tt]),0])
    n=len({OT[Q[a][0]]['wardrobe'] for a in range(len(Q))}); tot+=n
    print(sex,src,dst,len(sh.a),'garments; score picks the guard refuses %.0f%%, designers\' own garments it lets through %.0f%%'%(100*st_g[0],100*st_g[1]),' '.join('%s:%.0f/%.0f'%(k,100*v[0],100*v[1]) for k,v in per.items()))
    for k,v in per.items(): res[k]+=n*v
print('all, by wardrobes:'); [print('  weight',k,'first %.1f one of 8 %.1f'%tuple(100*v/tot)) for k,v in res.items()]
