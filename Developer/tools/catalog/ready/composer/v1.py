import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
from eng import *; import time
load_extra(); print('extra way meshes',len(EXTRA),'imposed',len(IMPOSED),'regions',[(k,b) for k,(t,b,p,n) in enumerate(R[1])],[(k,b) for k,(t,b,p,n) in enumerate(R[2])])
PO=csv.DictReader(open(T+'people/outfits.csv',encoding='utf-8')); SX={int(r['outfit'],16):{'F':1,'M':2}.get(r['sex'],0) for r in PO}
# sim
t0=time.time(); LV_=collections.defaultdict(set); own={}; cnt=CC(); ch=CC(); ex=[]
OUT={}
for s,sx in SX.items():
    L=list(leaves(s)); kinds=[kind(i,w) for i,w,_ in L]; on=stay(kinds,[l for *_,l in L]); cnt['pieces off by the check in designer outfits']+=on.count(False); cnt['outfits']+=1
    K=[(i,w) for (i,w,_),o in zip(L,on) if o]; W=waypass(K)
    gs=[(i,w,x) for (i,w),x in zip(K,W) if i in G]
    if not sx:
        f=sum(G[i][0]==1 for i,_,_ in gs); m=sum(G[i][0]==2 for i,_,_ in gs); sx=1 if f>m else 2 if m>f else 0
    if any(i in CHILD for i,_,_ in gs): cnt['child']+=1; continue
    if any(i in WHOLE for i,_ in K): cnt['whole character']+=1; continue
    if not sx: cnt['no sex']+=1; continue
    ask=judge(sx,[worn(i,w) for i,w,_ in gs]); wo=judge(sx,[worn(i,x) for i,_,x in gs])
    cnt['garment way changed']+=any(a!=b for _,a,b in gs); cnt['bits change by way pass']+=ask[0]!=wo[0]; cnt['shows more after way pass']+=bool(wo[0]&~ask[0]); cnt['unknown clothing']+=wo[5]>0
    OUT[s]=(sx,L,on,K,W,ask[0],wo[0],wo[4],wo[5])
print(dict(cnt),'%.0fs'%(time.time()-t0)); pickle.dump(OUT,open('out0.pkl','wb'))
# against the mod's own simulator
import glob
c=CC(); bad=[]
for f in sorted(glob.glob(OLD+'allsets/Vall/out[0-9]*.txt')):
    for l in open(f):
        p=l.split(' '); s=int(p[0],16)
        if s not in OUT: c['not mine '+p[2]]+=1; continue
        sx,*_,a,b,pr,un=OUT[s]; m=int(p[1],16)&SEXM[sx]; me=bool(a&m); ok=p[2]!='C'; c['sim blocked' if ok else 'sim clean','mine blocked' if me else 'mine clean']+=1
        if me!=ok and len(bad)<8: bad.append((p[0],p[1],p[2],hex(a),un))
print(c); print(bad)
