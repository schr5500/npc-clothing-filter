import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
from eng import *; import glob
OUT=pickle.load(open('out0.pkl','rb')); PO={int(r['outfit'],16):r for r in csv.DictReader(open(T+'people/outfits.csv',encoding='utf-8'))}
c=CC(); d=CC(); q=CC(); seen=set(); miss=CC()
for s,(sx,L,on,K,W,a,b,pr,un) in OUT.items():
    for (i,w,_),o in zip(L,on):
        if not o: c['garment' if i in G and 1<=G[i][1]<=17 else 'other','%08x'%kind(i,w)]+=1
print(c.most_common(6), sum(v for k,v in c.items() if k[0]=='garment'))
for f in sorted(glob.glob(OLD+'allsets/Vall/out[0-9]*.txt')):
    for l in open(f):
        p=l.split(' '); s=int(p[0],16)
        if s not in OUT: miss[s]+=1; continue
        sx,L,on,K,W,a,b,pr,un=OUT[s]; m=int(p[1],16)&SEXM[sx]
        if bool(a&m)!=(p[2]!='C'):
            if s in seen: continue
            seen.add(s); n=sum(1 for i,_ in K if i in G and 1<=G[i][1]<=17); d[n,sx,PO[s]['sex'],len(K)//5]+=1; q[PO[s]['person'],PO[s]['garment_occasion']]+=1
print(len(seen),d.most_common(12)); print(q.most_common(8)); print('sim outfits not mine',len(miss),CC(PO.get(s,{}).get('sex','-') for s in miss),[ '%08x'%s for s in list(miss)[:4]])
