"""hem.py SRC GRID : a woman's stomach is judged on a dense grid of points (grid.py) kept in the free bits of her masks: how far each garment's own hem or waistband reaches, so that the strip between a short top and the trousers counts.
Rewrites regions.bin (her stomach region), garments.bin, ways.bin, worn.bin (mask, stomach %, its bit) and masks.bin. Run once, on tables without it."""
import sys,struct,pickle,collections,re
import numpy as np
S=sys.argv[1]+'/'; T,IT,NEAR,N0,(GX,GY)=pickle.load(open(sys.argv[2],'rb')); B=0x44e21c90; NG=len(GX)
m=bytearray(open(S+'masks.bin','rb').read()); n,st=struct.unpack_from('<II',m); raw=[bytes(m[8+i*st:8+(i+1)*st]) for i in range(n)]; idx={}; out=[]
rg=bytearray(open(S+'regions.bin','rb').read()); rst=struct.unpack_from('<I',rg,4)[0]; o=8+5*rst; TH,BIT=rg[o],rg[o+1]; NEW=3; old=np.unpackbits(np.frombuffer(rg[o+4:o+rst],np.uint8)); assert (TH,BIT,int(old.sum()))==(6,1,137)
assert all(not np.unpackbits(np.frombuffer(x[4:],np.uint8))[N0:].any() for x in raw if x[0]==1) and N0+NG<=(st-4)*8
rg[o]=NEW; P=np.zeros(len(old),np.uint8); P[N0:N0+NG]=1; q=np.packbits(P).tobytes(); rg[o+4:o+4+len(q)]=q; open(S+'regions.bin','wb').write(rg)
c=collections.Counter(); memo={}
def put(x):
    if x not in idx: idx[x]=len(out); out.append(x)
    return idx[x]
def reach(i,w):
    x=IT.get((i,w))
    if not x or re.search(r'_alt|_cull|gilet',x[0]) or x[0] not in T or T[x[0]]['score']>.035: c['by the body points only']+=1; return None
    t=T[x[0]]; return np.stack([t['reach'],t['seen']])
def close(g):
    """a single point between two covered ones is a gap between the model's vertices, not skin; a hole counts only where the body points see it too"""
    a=g.astype(bool).reshape(14,-1); r=a.any(1)[:,None]
    for _ in range(2): h=np.pad(a,1,'edge'); a=a|(h[1:-1,:-2]&h[1:-1,2:]&r)|(h[:-2,1:-1]&h[2:,1:-1])
    return a.ravel()
def fix(r,i,w,k,sl):
    q=struct.unpack_from('<H',r,k)[0]
    if q==0xffff: return
    if raw[q][0]!=1:
        struct.pack_into('<H',r,k,put(raw[q])); return
    f=reach(i,w); bare=sl in(1,2,3,8,10,14) and 6<r[21]<100; whole=r[21]<=6; key=(q,bare,whole,None if f is None else f.tobytes())
    if key not in memo:
        v=np.unpackbits(np.frombuffer(raw[q][4:],np.uint8)); g=v[NEAR[:,0]] if f is None else close(v[NEAR].any(1)&f[0]&(f[1]|v[NEAR[:,0]]|whole))  # a hole only where the body points saw a real one
        if bare: g=g&v[NEAR[:,0]]  # skin the body points saw stays seen
        v=v.copy(); v[N0:N0+NG]=g; memo[key]=(put(raw[q][:4]+np.packbits(v).tobytes()),100*(~g.astype(bool)).sum()/NG)
    z,sh=memo[key]; struct.pack_into('<H',r,k,z)
    if r[4]!=1 and len(r)==32: return
    half=sl in(0,1,2,3,7,8,10,12,13,14,16,17,18); was=r[21]; r[21]=int(sh); bits=struct.unpack_from('<I',r,12)[0]
    if half:
        new=bits|1<<BIT if sh>NEW else bits&~(1<<BIT); c['now shows' if new&~bits else 'no longer' if bits&~new else 'same']+=1; struct.pack_into('<I',r,12,new)
g=bytearray(open(S+'garments.bin','rb').read()); SL={}
for k in range(0,len(g),32):
    r=bytearray(g[k:k+32]); i=struct.unpack_from('<I',r)[0]; SL[i]=(r[4],r[5])
    fix(r,i,B,8,r[5]); g[k:k+32]=r
open(S+'garments.bin','wb').write(g); print('garments',dict(c)); c.clear()
for f in('ways.bin','worn.bin'):
    g=bytearray(open(S+f,'rb').read())
    for k in range(4,len(g),28):
        r=bytearray(g[k:k+28]); i,w=struct.unpack_from('<II',r)
        fix(r,i,w,8,SL.get(i,(0,0))[1]); g[k:k+28]=r
    open(S+f,'wb').write(g); print(f,dict(c)); c.clear()
struct.pack_into('<I',m,0,len(out)); open(S+'masks.bin','wb').write(bytes(m[:8])+b''.join(out)); print('masks',n,'->',len(out))
