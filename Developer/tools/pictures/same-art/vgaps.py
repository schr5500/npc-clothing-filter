"""frames of a shot that look like no frame a reader has seen, in shots where something is tagged -> vid/gaps.pkl [(id,first,last,shot first,shot last,tag before,tag after)]"""
import csv,os,pickle,collections,numpy as np
from multiprocessing import Pool
S='../scenes/'; R,keep,same=pickle.load(open('vid/list.pkl','rb')); rows={r[0] for r in pickle.load(open('vid/rows.pkl','rb'))}; no={i:n for n,i in enumerate(keep)}
by=collections.defaultdict(list)
for j,(i,f) in enumerate(R):
    k=j if j in no else same.get(j)
    if k is not None and no[k] in rows: by[i].append(f)
for i,m,a,b,_ in pickle.load(open('vid/r.pkl','rb')): by[i].append(m)
SRC='vid/spans_v5.csv'
T=collections.defaultdict(list)
for r in csv.DictReader(open(SRC)): T[r['id']].append((int(r['first']),int(r['last']),int(r['info'])))
def shots(i):
    a=np.load(S+f'vtag/dense/{i}.npz')['small'].astype('f4'); n=len(a); s=a.reshape(n,9,2,16,2,3).mean((2,4)).reshape(n,-1); d=abs(np.diff(s,axis=0)).mean(1); c=[0]+[int(x)+1 for x in np.nonzero(d>14)[0]]+[n]
    return a.reshape(n,-1),list(zip(c[:-1],c[1:]))
def one(i):
    if not os.path.exists(S+f'vtag/dense/{i}.npz'): return i,[],0,0
    a,C=shots(i); n=len(a); e=np.zeros(n+1,'i8')
    for x,y,v in T.get(i,[]): e[x:y+1]=v
    F=sorted({f for f in by.get(i,[]) if f<n}); ok=np.zeros(n,bool)
    if F: ok=np.min(np.stack([abs(a-a[f]).mean(1) for f in F],1),1)<11
    out=[]; un=0
    for x,y in C:
        if y-x<3 or a[(x+y)//2].std()<6: continue
        g=[f for f in range(x,y) if not ok[f]]; un+=len(g)
        k=0
        while k<len(g):
            z=k
            while z+1<len(g) and g[z+1]==g[z]+1: z+=1
            p,q=g[k],g[z]; k=z+1
            out.append((i,p,q,x,y-1,int(e[p-1]) if p>x else -1,int(e[q+1]) if q<y-1 else -1,sorted(set(e[x:y].tolist())),sorted(set(e[p:q+1].tolist()))))
    return i,out,un,n
if __name__=='__main__':
    V=[r['id'] for r in csv.DictReader(open(S+'videos.csv',encoding='utf8'))]
    with Pool(14) as p: X=p.map(one,V,1)
    Q=[o for x in X for o in x[1]]; pickle.dump(Q,open('vid/gaps.pkl','wb')); L=lambda q:q[2]-q[1]+1
    print('frames',sum(x[3] for x in X),'unlike any read frame',sum(x[2] for x in X),'stretches',len(Q))
    for name,f in {'shot has tags':lambda q:q[7]!=[0],'has tags, stretch untagged':lambda q:q[7]!=[0] and q[8]==[0],'nothing tagged in the shot':lambda q:q[7]==[0]}.items():
        W=[q for q in Q if f(q)]; print(name,len(W),'frames',sum(map(L,W)),{t:sum(L(q)>=t for q in W) for t in(1,3,6,12,30,90)},'videos',len({q[0] for q in W}))
