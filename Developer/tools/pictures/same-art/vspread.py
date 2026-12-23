"""a correction read on one frame holds for its whole shot: frames of the shot that look like no read frame (a moving camera)
get the same correction as the read frame nearest in time. vid/spans_v4.csv -> vid/spans_v4s.csv; what changed -> vid/spread.pkl [(id,first,last,old,new,read frame)]"""
import csv,os,pickle,collections,numpy as np
from multiprocessing import Pool
S='../scenes/'; R,keep,same=pickle.load(open('vid/list.pkl','rb')); by=collections.defaultdict(list); [by[i].append(f) for i,f in R]
V=[r['id'] for r in csv.DictReader(open(S+'videos.csv',encoding='utf8'))]; NF={r['id']:int(r['frames'] or 0) for r in csv.DictReader(open(S+'videos.csv',encoding='utf8'))}
def spans(p):
    T=collections.defaultdict(list)
    for r in csv.DictReader(open(p)): T[r['id']].append((int(r['first']),int(r['last']),int(r['info'])))
    return T
O,E=spans(S+'vtag/spans_v3.csv'),spans('vid/spans_v4.csv')
SEEN=[('m233',149,177,0xff00),('m238',2767,2786,4)]
def one(i):
    N=NF[i]; o=np.zeros(N,'i8'); e=o.copy()
    for a,b,v in O.get(i,[]): o[a:b+1]|=v
    for a,b,v in E.get(i,[]): e[a:b+1]=v
    p=S+f'vtag/dense/{i}.npz'; ch=[]
    if os.path.exists(p):
        a=np.load(p)['small'].astype('f4'); n=min(N,len(a)); a=a[:n]; s=a.reshape(n,9,2,16,2,3).mean((2,4)).reshape(n,-1); d=abs(np.diff(s,axis=0)).mean(1); c=[0]+[int(x)+1 for x in np.nonzero(d>14)[0]]+[n]; a=a.reshape(n,-1); new=e.copy()
        for x,y in zip(c[:-1],c[1:]):
            F=[f for f in by.get(i,[]) if x<=f<y]
            if not F or all(o[f]==e[f] for f in F): continue
            f=np.array(F); D=np.stack([abs(a[x:y]-a[g]).mean(1) for g in F],1).min(1); near=f[abs(np.arange(x,y)[:,None]-f).argmin(1)]
            for t in range(x,y):
                if D[t-x]<11: continue
                g=near[t-x]; add,cut=int(e[g]&~o[g]),int(o[g]&~e[g]); new[t]=(int(e[t])&~cut)|add
        for j,x,y,b in SEEN:                  # looked at by eye: what the read frame shows is not in these
            if j==i: new[x:y+1]&=~b|e[x:y+1]
        for t in np.nonzero(new!=e)[0]:
            if ch and ch[-1][2]==t-1 and ch[-1][3:]==[int(e[t]),int(new[t])]: ch[-1][2]=int(t)
            else: ch.append([i,int(t),int(t),int(e[t]),int(new[t])])
        e=new
    out=[]; x=0
    while x<N:
        y=x
        while y+1<N and e[y+1]==e[x]: y+=1
        if e[x]: out.append((i,x,y,int(e[x])))
        x=y+1
    return out,ch
if __name__=='__main__':
    with Pool(14) as p: X=p.map(one,V,1)
    C=[tuple(c) for _,ch in X for c in ch]; pickle.dump(C,open('vid/spread.pkl','wb')); L=lambda q:q[2]-q[1]+1
    g=csv.writer(open('vid/spans_v4s.csv','w',newline='')); g.writerow(['id','first','last','info']); [g.writerow(s) for o,_ in X for s in o]
    st=0xc8c800; print('stretches',len(C),'frames',sum(map(L,C)),'videos',len({q[0] for q in C}),'a strong level more',sum(L(q) for q in C if q[4]&st&~q[3]),'less',sum(L(q) for q in C if q[3]&st&~q[4]),'long ones',{t:sum(L(q)>=t for q in C) for t in(6,12,30,60,120)}); print([q for q in C if q[0]=='m235'])
