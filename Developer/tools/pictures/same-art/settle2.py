"""after looking at every pair that looks alike yet differed, and at everything that became weaker -> final2.pkl"""
import pickle,collections
T=pickle.load(open('tags.pkl','rb')); F=pickle.load(open('final.pkl','rb')); keep,left=pickle.load(open('left.pkl','rb')); X=pickle.load(open('left_x.pkl','rb')); W=[h for h,_ in pickle.load(open('weak_i.pkl','rb'))]
OTHER={3,10,13,18,20,27,30,32,34,40,52,55,61,62,63,66,68,82,83,89,91,92,96,99,112,124,125,133,136}   # another person or caption
P=[p for n,(p,v) in enumerate(X) if n not in OTHER]; seen={p for p,v in X}; far=[p for p,v in left if p not in seen]
P+=[p for p,v in left if p not in seen and v<=30]
# weaker: the old strong level was right
for n,o in {4:0x400000,6:0x400000,2:0x800000,12:0x800000,24:0x8000}.items(): F[W[n]]|=o
for n in (46,47,48,49,50,53,57): F[W[n]]=T[W[n]][1]
full=lambda s:[h for h in F if h.startswith(s)]
par={}
def root(x):
    while par.get(x,x)!=x: x=par[x]
    return x
for a,b in P:
    if root(a)!=root(b): par[root(a)]=root(b)
# copies that are already equal stay together with their group
G=collections.defaultdict(list); [G[root(x)].append(x) for x in {y for p in P for y in p}]
for g in G.values():
    v=0
    for h in g: v|=F[h]
    for h in g: F[h]=v
for s in 'ead238 036e17 51d55a a81524 c9262d 6f88d0 eaf6ed c47392 2d6f71'.split():
    for h in full(s): F[h]&=~8
for s in '43180c f8a4a6'.split():
    for h in full(s): F[h]=0x200
for h in F:
    if F[h]&0x800000: F[h]|=0x080000
pickle.dump(F,open('final2.pkl','wb')); print('groups',len(G),'pictures',sum(map(len,G.values())),'not merged, differ in small things',len(far)-sum(1 for p in far if p in P))
C=collections.Counter('same' if F[h]==T[h][1] else 'new' if not T[h][1] else 'emptied' if not F[h] else 'changed' for h in F); print(C)
# a picture lying whole inside another: its tags must be in the bigger one's
import glob
O=[]
for f in ['areas.pkl',*glob.glob('b_*.pkl')]: O+=pickle.load(open(f,'rb'))
bad=[]
for o in O:
    for a,b,sa,sb in((o[0],o[1],o[3],o[4]),(o[1],o[0],o[4],o[3])):
        if sa[0]>.85 and sb[0]<=.8 and sa[2]>.15 and F[a]&~F[b]&0xc8c80f: bad.append((a,b,sa[0],sb[0]))
bad=sorted(set(bad),key=lambda x:x[1]); print('inside, tag missing in the bigger',len(bad),len({x[1] for x in bad})); pickle.dump(bad,open('bad_in.pkl','wb'))
