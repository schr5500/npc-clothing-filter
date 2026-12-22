import sys; sys.path.insert(0,"C:/NPC-Work/tags/fix")
from guard import *; import glob,random,time; load_extra(); random.seed(4)
OUT=pickle.load(open(O+'out0.pkl','rb')); T0=time.time(); c=CC()
RD=pickle.load(open(O+'ready_%s.pkl'%sys.argv[1],'rb')); CELL={sx:dict(ST[sx]) for sx in(1,2)}
al=[(s,k) for s,v in RD.items() for k in v if v[k][0]]; random.shuffle(al)
for s,k in al:
    if time.time()-T0>70: break
    sx,L,on,*_=OUT[s]; m=CELL[sx][k]; e=random.choice(RD[s][k][0]); off=set(e[2])
    rows=[(i,w,l) for (i,w,l),x in zip(L,on) if x and i not in off]+[(i,w,None) for i,w in zip(e[0],e[1])]
    o2=stay([kind(i,w) for i,w,_ in rows],[q for *_,q in rows]); keep=[(i,w) for (i,w,_),x in zip(rows,o2) if x]; W=waypass(keep)
    b=judge(sx,[worn(i,w) for (i,_),w in zip(keep,W) if i in G]); c['checked']+=1; c['shows blocked']+=bool(b[0]&m); c['unknown']+=bool(b[5]); c['given falls']+=not all(o2[-len(e[0]):]); c['child item']+=any(i in CHILD for i in e[0]); c['wrong sex']+=any(G[i][8] not in(0,sx,3) and False for i in e[0])
print(dict(c))
