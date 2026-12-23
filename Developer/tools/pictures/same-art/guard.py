"""re-read the built table: every picture has exactly its settled tags; and write the fixture of same-art groups the test checks"""
import pickle,struct,glob,collections
B=open('C:/NPC-Work/source/src/pictures.bin','rb').read(); n=struct.unpack_from('<I',B,8)[0]
K=dict(zip(struct.unpack_from('<%dQ'%n,B,24),struct.unpack_from('<%dI'%n,B,24+8*n))); F=pickle.load(open('final7.pkl','rb')); G=pickle.load(open('keys.pkl','rb'))
print('pictures',len(G),'wrong',sum(any(K.get(k,0)&0xffffff!=F[h] for k in ks) for h,ks in G.items()),'tagged without rows',sum(1 for h in F if F[h] and h not in G))
P=set()
for a,b,*_ in pickle.load(open('whole.pkl','rb')): P.add((a,b))
for f in ['areas.pkl',*glob.glob('b_*.pkl')]:
    for o in pickle.load(open(f,'rb')):
        if min(o[3][0],o[4][0])>.8: P.add((o[0],o[1]))
par={}
def root(x):
    while par.get(x,x)!=x: x=par[x]
    return x
for a,b in P:
    if a!=b and a in G and b in G and F[a]==F[b] and root(a)!=root(b): par[root(a)]=root(b)
five='bdc60c14feef7808 c4527caaccde6f26'.split()
M=collections.defaultdict(list); [M[root(x)].append(x) for x in {y for p in P for y in p} if x in G]
L=sorted([sorted(G[h][0] for h in g) for g in M.values() if len(g)>1]); open('C:/NPC-Work/source/fixtures/same_art.txt','w',newline='\n').write(''.join(' '.join('%x'%k for k in g)+'\n' for g in L)); print('groups',len(L),'pictures',sum(map(len,L)),len(P))
from tagsnow import T
for h in 'bdc60c14feef7808 c4527caaccde6f26 b417492aff689e6e 145b4743112fe2e3 35033519fa27d12d'.split(): print(h,'%06x > %06x'%(T[h][1],F[h]),{K[k]&0xffffff==F[h] for k in G[h]})
