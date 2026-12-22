"""how many ready substitutes per outfit a crowd needs: people drawn by wardrobe, each takes the first on his list nobody wears yet"""
from guard import *; import random,glob
OUT=pickle.load(open(O+'out0.pkl','rb')); RD={}
for f in glob.glob(O+'ready_*.pkl'): RD.update(pickle.load(open(f,'rb')))
BY=collections.defaultdict(lambda:collections.defaultdict(list))
for s,o in OT.items():
    if o['street_crowd'] and s in OUT and (s in RD or not o['settings_blocked']):
        for n,ok in(('any street',True),('beach',o['place']=='beach'),('night out',o['occasion'] in('night out','party','evening wear')),('street poor',o['poor']),('police',o['person_group']=='police')):
            if ok: BY[n][o['wardrobe']].append(s)
wear_=lambda s:[i for i in MEMB[s] if i in GT and GT[i]['is_body_garment'] and GT[i]['role'] in('top','bottom','dress or full','layer','swimsuit','suit or overalls')]
def run(place,N,cell,K,rng):
    ws=sorted(BY[place]); ppl=[rng.choice(BY[place][rng.choice(ws)]) for _ in range(N)]; own=CC(i for s in ppl for i in set(wear_(s)))
    ref=sum(any(own[i]>1 for i in wear_(s)) for s in ppl)/N; use=CC(); mod=CC(); ch=0; rk=0; new=[]; st=0
    for s in ppl:
        c=RD.get(s,{}).get(cell); 
        for i in wear_(s) if not c else []: use[i]+=1; mod[G[i][9]]+=1
    for s in ppl:
        c=RD.get(s,{}).get(cell)
        if not c or not c[0]: continue
        e=min(range(min(K,len(c[0]))),key=lambda n:(max(use[i] for i in c[0][n][0]),max(mod[G[i][9]] for i in c[0][n][0])//max(2,N//40),n))
        x=c[0][e]; ch+=1; rk+=e; st+=x[5]; new.append(x[0])
        for i in x[0]: use[i]+=1; mod[G[i][9]]+=1
    same=sum(any(use[i]>1 for i in g) for g in new)/max(1,ch); allsame=CC(new); look=sum(allsame[g]>1 for g in new)/max(1,ch)
    big=max((sum(1 for g in new if any(G[i][9]==m for i in g)) for m in {G[i][9] for g in new for i in g}),default=0)/max(1,ch)
    return dict(changed=ch/N,share_same_garment=same,share_same_look=look,biggest_model=big,mean_place=rk/max(1,ch),steps=st/max(1,ch),designers_same=ref)
if __name__=='__main__':
    cov=len(RD); rng=random.Random(5); rows=[]
    for place,N in(('any street',80),('any street',1000),('beach',80),('beach',1000),('night out',80),('street poor',80),('police',80)):
        for cell in((0,0),(1,1),(3,2)):
            for K in(1,4,8,12,16,24):
                r=[run(place,N,cell,K,rng) for _ in range(12 if N==80 else 4)]; a={k:sum(x[k] for x in r)/len(r) for k in r[0]}; rows.append(dict(place=place,people=N,setting='%d,%d'%cell,K=K,**{k:round(v,3) for k,v in a.items()}))
                if K in(1,8,16,24): print(place,N,cell,'K',K,' '.join('%s %.2f'%(k,v) for k,v in a.items()))
    w=csv.DictWriter(open(O+'crowd.csv','w',newline=''),list(rows[0])); w.writeheader(); w.writerows(rows)
    n=[len(c[0]) for v in RD.values() for c in v.values()]; d=[len({e[0] for c in v.values() for e in c[0]}) for v in RD.values()]; print('outfits',len(RD),'cells',len(n),'full 24: %.3f'%(sum(x==24 for x in n)/len(n)),'under 8: %.4f'%(sum(x<8 for x in n)/len(n)),'none',sum(x==0 for x in n),'different entries per outfit mean %.0f'%(sum(d)/len(d)),'all',sum(d))
