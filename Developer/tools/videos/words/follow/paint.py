"""paint.py k K : decodes, covers the words exactly by vwords.bin's rows, saves frames for reading again"""
import sys,json,os; sys.path.insert(0,'.'); from reel import *; from PIL import Image,ImageDraw
R=json.load(open('rows.json')); k,K=int(sys.argv[1]),int(sys.argv[2]); os.makedirs('p',exist_ok=True)
ONLY=sys.argv[3].split(',') if len(sys.argv)>3 else None
vs=sorted((v for v in R if not ONLY or v in ONLY),key=lambda v:-sum(1 for _ in R[v]))[k::K]; L=[]
for v in vs:
    by={}
    for a,n,b,*q in R[v]:
        for g in range(a,a+n): by.setdefault(g,[]).append(q)
    N=int(V[v]['frames']) if V[v]['frames'].isdigit() else 10**6; near={g+d for g in by for d in range(-14,15)}
    pick=sorted(g for g in near if 0<=g<N); step=1 if len(pick)<=900 else 4
    pick=set(pick[1::step])|{g for g in pick if any((g+d in by)!=(g in by) for d in(-1,1))}
    for i,p in decode(v,max(pick),True):
        if i in pick:
            m=rgb(p); W,H=m.size; d=ImageDraw.Draw(m)
            for x0,y0,x1,y1 in by.get(i,[]): d.rectangle([x0*W//65535,y0*H//65535,-(-x1*W//65535),-(-y1*H//65535)],fill=(72,72,72))
            if W<1000: m=m.resize((W*2,H*2),Image.BICUBIC)
            elif W>1920: m=m.resize((1920,H*1920//W),Image.BOX)
            f=os.path.abspath('pass3/%s_%05d.jpg'%(v,i)); m.save(f,quality=88); L.append(f)
open('pass3/pl%d.txt'%k,'w').write('\n'.join(L)); print(k,len(L))
