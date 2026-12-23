"""whole shots (between two cuts) of the videos in which no reader has seen a frame -> vid/shots2.pkl [(id,middle,first,last)]"""
import pickle,csv,os,numpy as np,collections
from multiprocessing import Pool
S='../scenes/'; R,_,_=pickle.load(open('vid/list.pkl','rb')); by=collections.defaultdict(list); [by[i].append(f) for i,f in R]
def one(i):
    p=S+f'vtag/dense/{i}.npz'
    if not os.path.exists(p): return i,None,0
    a=np.load(p)['small'].astype('f4'); n=len(a); a=a.reshape(n,9,2,16,2,3).mean((2,4)).reshape(n,-1)
    d=abs(np.diff(a,axis=0)).mean(1); c=[0]+[int(x)+1 for x in np.nonzero(d>14)[0]]+[n]; out=[]; seen=[f for f in by.get(i,[]) if f<n]; al=0
    for x,y in zip(c[:-1],c[1:]):
        if y-x<6: continue
        al+=1
        if any(x<=f<y for f in seen): continue
        m=(x+y)//2
        if a[m].std()<6: continue
        if seen and abs(a[seen]-a[m]).mean(1).min()<7: continue
        out.append((i,m,x,y-1)); seen.append(m)
    return i,out,al
if __name__=='__main__':
    V=[r['id'] for r in csv.DictReader(open(S+'videos.csv',encoding='utf8'))]
    with Pool(16) as p: X=p.map(one,V,1)
    Q=[o for _,x,_ in X if x for o in x]; pickle.dump(Q,open('vid/shots2.pkl','wb')); print('no dense',sum(x is None for _,x,_ in X),'shots',sum(a for *_,a in X),'unseen',len(Q),'videos',len({q[0] for q in Q}),collections.Counter(q[0] for q in Q).most_common(12))
