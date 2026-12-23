"""settled video tags -> vid/spans_v4.csv: today's spans + the reading of every different shot, spread over all frames that look like the read one"""
import pickle,csv,os,collections,numpy as np
from multiprocessing import Pool
S='../scenes/'
def rng(t):
    o=set()
    for x in t.split():
        a,_,b=x.partition('-'); o|=set(range(int(a),int(b or a)+1))
    return o
# unsure readings accepted after looking (everything unsure and not here changes nothing)
OKC=rng('306-312 354 355 405 420 529 532-535 610 611 613 625-631 659 667-669 687 706 753 865 866 1052 1182-1185 1795 1885 1924 1927 1962-1965 2009 2069-2117 2349 2367 2526 2541 2547 2686 2687 2980 2981 3471 3472 4725-4766 5017 5024 5025 5291 5292 5317 5352-5357 5452-5461 5487 5494 5575 5991 6209 6237 7067 7126 7127 7220 7221 7528 7660 7661 8610 8611 8629 8637 8638 8640 8789 8847 8861 9069')
OKL=rng('753 1012 1013 1159 1165 1529 1545-1553 1805 1857-1979 2103 2105 2448 702 703 667 4530-4545 5362 7126 7127 7522 7531 8832 8835 9065')
NOL=rng('1431-1446 1725 6075-6244 7054-7068')          # sports bras read as bras
KEEP4=rng('625-627 1962 1963 2104 2106 5575 5760 7082-7084 7204-7247 8604 8649 8651 8652 8837 8860')
R,keep,same=pickle.load(open('vid/list.pkl','rb')); rows={r[0]:r for r in pickle.load(open('vid/rows.pkl','rb'))}; no={i:n for n,i in enumerate(keep)}
V={r['id']:r for r in csv.DictReader(open(S+'videos.csv',encoding='utf8'))}
now=collections.defaultdict(list)
for r in csv.DictReader(open(S+'vtag/spans_v3.csv')): now[r['id']].append((int(r['first']),int(r['last']),int(r['info'])))
by=collections.defaultdict(list)
for j,(i,f) in enumerate(R):
    k=j if j in no else same.get(j); by[i].append((f,None if k is None else no[k]))
FX=pickle.load(open('vid/fix.pkl','rb')); DANCE=rng('1885 1901 1962-1965 1970 1971 7204-7247'); HINT={4969:8,9065:8}
def settle(n,old):
    v=settle0(n,old)
    if n in FX: v=v&~0xc8c80f|FX[n][0]&0xc8c800|FX[n][1]
    if n in DANCE and v&4: v|=8
    return v|HINT.get(n,0)
def settle0(n,old):
    """info of a frame that looks like read frame n; None = nothing read"""
    r=rows.get(n)
    if r is None: return old
    _,_,_,w,m,k,s,_,_=r; c=old&15
    if s=='1' or n in OKC:
        c=(c&3)|(k&3)|(k&12)
        if old&4 and n in KEEP4: c|=12 if n not in(5760,7082,7083,7084) else 4
    if (s=='1' or n in OKL) and n not in NOL: old|=w<<8|m<<16
    return old&~15|c
def one(i):
    N=int(V[i]['frames'] or 0); p=S+f'vtag/dense/{i}.npz'; o=np.zeros(N,'i8')
    for a,b,v in now.get(i,[]): o[a:b+1]|=v
    F=by.get(i,[]); near=np.full(N,-1)
    if not any(x[1] in rows or x[1] in FX or x[1] in HINT for x in F): F=[]   # nothing was read in this video: today's spans stay
    if F:
        f=np.array([x[0] for x in F])
        if os.path.exists(p):
            a=np.load(p)['small'].astype('f4'); n=min(N,len(a)); a=a[:n].reshape(n,-1); D=np.stack([abs(a-a[x]).mean(1) if x<n else np.full(n,99.) for x in f],1); j=D.argmin(1); near[:n]=np.where(D[np.arange(n),j]<11,j,-1)
        else: j=abs(np.arange(N)[:,None]-f).argmin(1); near=np.where(abs(np.arange(N)-f[j])<=60,j,-1)
    e=o.copy()
    for x in range(N):
        if near[x]>=0 and F[near[x]][1] is not None: e[x]=settle(F[near[x]][1],int(o[x]))
    for b in range(24):                       # no flicker: close gaps of up to 10 frames in a tag
        q=np.nonzero(e>>b&1)[0]
        for u,v in zip(q[:-1],q[1:]):
            if 1<v-u<=11: e[u:v]|=1<<b
    out=[]; x=0
    while x<N:
        y=x
        while y+1<N and e[y+1]==e[x]: y+=1
        if e[x]: out.append((i,x,y,int(e[x])))
        x=y+1
    return i,out,collections.Counter((int(a&15),int(b&15)) for a,b in zip(o,e) if a!=b),int(((e&0xc8c800)&~o>0).sum()),int((o&~e&0xffff00>0).sum())
if __name__=='__main__':
    with Pool(12) as p: X=p.map(one,V,4)
    c=collections.Counter(); [c.update(x[2]) for x in X]; print('spans',sum(len(x[1]) for x in X),'videos',sum(1 for x in X if x[1]),'changed videos',sum(1 for x in X if x[2])); print('frames cats now>new',sorted((f'{a:x}>{b:x}',n) for (a,b),n in c.items())); print('frames with a new strong level',sum(x[3] for x in X),'lost levels',sum(x[4] for x in X))
    g=csv.writer(open('vid/spans_v4.csv','w',newline='')); g.writerow(['id','first','last','info']); [g.writerow(s) for x in X for s in x[1]]
    L=[(x[0],V[x[0]]['name'].split('/')[-1],len(x[1]),sum(x[2].values())) for x in X if x[2]]; print(sorted(L,key=lambda t:-t[3])[:25])
