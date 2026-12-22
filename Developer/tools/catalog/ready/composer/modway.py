"""the shipped mod's picks (simulator of 22 December) after the conflict check and the way pass: does anything blocked show?"""
from guard import *; import glob; load_extra()
OUT=pickle.load(open(O+'out0.pkl','rb')); c=CC(); ex=[]
CK={}
for fn in sorted(glob.glob(OLD+'allsets/Vall/out[0-9]*.txt'))[int(sys.argv[1])::3]:
    for l in open(fn):
        p=l.split()
        if p[2]!='R': continue
        s=int(p[0],16)
        if s not in OUT: continue
        sx,L,on,*_=OUT[s]; m=int(p[1],16)&SEXM[sx]; gone={int(x,16) for x in p[3].split(',')} if p[3]!='-' else set(); new=[int(x,16) for x in p[4].split(',')] if p[4]!='-' else []; wy=dict((int(x.split(':')[0],16),int(x.split(':')[1],16)) for x in p[5].split(',')) if p[5]!='-' else {}
        k=(s,tuple(new),tuple(gone))
        if k not in CK:
            rows=[(i,w,l_) for (i,w,l_),x in zip(L,on) if x and i not in gone]+[(i,wy.get(i,COMMON),None) for i in new]; o2=stay([kind(i,w) for i,w,_ in rows],[q for *_,q in rows]); keep=[(i,w) for (i,w,_),x in zip(rows,o2) if x]; W=waypass(keep)
            a=judge(sx,[worn(i,w) for i,w in keep if i in G]); b=judge(sx,[worn(i,w) for (i,_),w in zip(keep,W) if i in G]); CK[k]=(a[0],b[0],b[5],all(o2[-len(new):]) if new else True)
        a,b,un,al=CK[k]; c['pairs']+=1; c['shows blocked as asked']+=bool(a&m); c['shows blocked as worn']+=bool(b&m); c['unknown mesh']+=bool(un); c['given piece falls']+=not al
print(dict(c))
