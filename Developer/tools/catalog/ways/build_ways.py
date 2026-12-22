"""build_ways.py SRC OUT : how a garment is worn (open, half open, tied, sleeves rolled) changes what it covers.
Every piece of an outfit is stored as (garment, way of wearing, place). The way is a joaat hash of words such as
o_untucked_short_shirt, tied_long_jacket, cc_tucked_rolled_shirt (names.pkl: cracked names; ways_seen.txt: judged by photo).
Writes ways.bin (n, then rows sorted by garment and way: garment u32, way u32, mask u16, flags u8, pad u8, bits u32, exposure 11, pad),
and garments/masks/exposure/outfits.bin that go with it. Run after build_sheer.py and usage.py, on tables without this step (before-ways)."""
import sys,os; SRC_,OUT_=sys.argv[1:3]
os.environ['ANA_SRC']=os.path.abspath(SRC_)+'/' # the tables before this step, also for the checker's rule
from draw import *
W_OPEN,W_HALF=.06,.03
rd=lambda f:open(SRC_+'/'+f,'rb').read()
g=bytearray(rd('garments.bin')); mk_=rd('masks.bin'); nm_,st_=struct.unpack_from('<II',mk_); masks=[mk_[8+i*st_:8+(i+1)*st_] for i in range(nm_)]; idx={b:i for i,b in enumerate(masks)}
at_={struct.unpack_from('<I',g,o)[0]:o for o in range(0,len(g),32)}
# seen_opaque.txt: garments whose fabric name says see-through (crochet) but which are not in the game: measured like the other colours
if os.path.exists('seen_opaque.txt'):
    for l in open('seen_opaque.txt'):
        if not l.split('#')[0].strip(): continue
        i=int(l.split()[0],16); o=at_[i]
        t=[p for j,p in at_.items() if j!=i and full(j)==full(i) and g[p+4]==g[o+4] and not g[p+6]&34 and g[p+6]&1]
        assert t,l; q=t[0]; print('not see-through',l.split()[0],full(i),'was',g[o+6],struct.unpack_from('<I',g,o+12)[0],'like',struct.unpack_from('<I',g,q+12)[0]); g[o+6]=g[o+6]&~2; g[o+8:o+10]=g[q+8:q+10]; g[o+12:o+27]=g[q+12:q+27]
# This shirt's collar and shoulder yoke are missing from the measured model; in the game it is an ordinary closed shirt (photos p021, p044).
_q=next(p for i,p in at_.items() if (full(i) or '').startswith('shirtdress_fr1_006_slim_c_oc_tu_long') and g[p+4]==1 and g[p+6]&1 and not g[p+6]&34)
for i,o in at_.items():
    if (full(i) or '').startswith('shirtdress_fr1_000_slim_c_cc') and g[o+4]==1 and g[o+18]: g[o+8:o+10]=g[_q+8:_q+10]; g[o+12:o+27]=g[_q+12:_q+27]
print('collar shirt now like',g[_q+16:_q+27].hex())
rows0={i:bytes(g[o:o+32]) for i,o in at_.items()}
NAMES={k:sorted(v,key=len)[0] for k,v in pickle.load(open('names.pkl','rb')).items()}; NAMES={k:v for k,v in NAMES.items() if len(v)<27}
SEEN={}
if os.path.exists('ways_seen.txt'):
    for l in open('ways_seen.txt',encoding='utf8'):
        l=l.split('#')[0].split()
        if l: SEEN[int(l[0],16)]=l[1]
pt=lambda b:ptsof(int.from_bytes(b,'little'),SX)
name=lambda i:full(i) or ''
CLO=re.compile(r'_([och])(_|$)'); LEN=re.compile(r'_(short|mid|long|roll|rolled|non|cap)(_|$)')
def own(i):
    a,b=CLO.search(name(i)),LEN.search(name(i)); return (a.group(1) if a else ''),(b.group(1).replace('rolled','roll') if b else '')
def way(s):
    """closure o/h/c or '', tied '', 'belly', 'waist' or 'all', length"""
    n_=SEEN.get(s) or NAMES.get(s) or ''
    if not n_: return '','',''
    t='_'+n_+'_'; cl='o' if re.search('_(o|open)_',t) else 'h' if re.search('_(h|half_open|halfopen)_',t) else 'c' if re.search('_(c|cc|oc|closed)_',t) else ''
    ti='belly' if n_.startswith('belly') else 'all' if 'tied_long_jacket' in n_ or n_=='tied_all' else 'waist' if 'tied_waist' in n_ else 'belly' if '_tied_' in t or '_belly_' in t else ''
    m=re.search('_(short|mid|long|rolled|non|cap)_',t) if re.search('_(shirt|tshirt|sweatshirt|basetop|sleeves)_',t) else None
    return cl,ti,(m.group(1).replace('rolled','roll') if m else '')
XC={}; WAIST={}
for s in(1,2):
    x=B_[s][:,0]; q=np.sort(x[RG[s,3]]); XC[s]=q[int(len(q)*.4)]; WAIST[s]=np.sort(x[RG[s,5]])[int(RG[s,5].sum()*.15)]
def shape(m,s,cl,ti,ln,own_cl,own_ln):
    p=B_[s]; x,y,z_=p[:,0],abs(p[:,1]),p[:,2]; front=z_<0; m=m.copy()
    if ti=='all': return np.zeros_like(m)
    if ti=='waist': m&=x<WAIST[s]; return m
    if cl=='o': m&=~((y<W_OPEN)&front&~RG[s,0])
    elif cl=='h': m&=~((y<W_HALF)&front&(x>XC[s])&~RG[s,0])
    elif cl=='c' and own_cl=='o':
        near=m&front&(y<.12)
        if near.any(): m|=front&(y<W_OPEN)&(x>x[near].min())&(x<x[near].max())
    if ti=='belly': m&=~RG[s,5]
    if ln and own_ln and ln!=own_ln:
        if ln in('short','roll','non','cap'): m&=~RG[s,1]
        else: m|=RG[s,1]
        if ln=='non': m&=~RG[s,2]
        elif own_ln=='non': m|=RG[s,2]
    return m
def pack(m,s):
    b=bytes([s,0,0,0])+np.packbits(np.concatenate([m,np.zeros(3872-len(m),bool)]),bitorder=ORD).tobytes(); b+=bytes(st_-len(b))
    if b not in idx: idx[b]=len(masks); masks.append(b); MK.append(int.from_bytes(b[4:488],'little')); MS.append(s)
    return idx[b]
def row_of(r0,m,s,m0):
    """the row's mask, own bits and exposure after the change; only regions that changed move"""
    r=bytearray(r0); r[8:10]=struct.pack('<H',pack(m,s)); b=struct.unpack_from('<I',r,12)[0]
    for k in range(11):
        n1=RG[s,k].sum(); e=int(100*(RG[s,k]&~m).sum()/n1)
        if (RG[s,k]&(m^m0)).any():
            r[16+k]=e; bt=R[s,k][1]
            if bt<32 and k!=8: b=b|1<<bt if (RG[s,k]&~m).sum()*100>R[s,k][0]*n1 else b&~(1<<bt)
    struct.pack_into('<I',r,12,b); return r
def able(i):
    r=rows0.get(i); return r and r[4] in(1,2) and r[6]&1 and not r[6]&2 and r[5] in(1,2,3,10,13,14,18) and struct.unpack_from('<H',r,8)[0]!=0xffff
# seen_holes.txt: net fabric, tears and gaps seen in the game that the shape of the model does not have
PART=dict(elbows=1,shoulders=2,cleavage=3,breasts=4,stomach=5,thighs=9,knees=10)
nets={r[4]:r for r in rows0.values() if r[6]&2 and not r[6]&40 and all(x==100 for x in r[16:26]) and not any(masks[struct.unpack_from('<H',r,8)[0]][4:488])}
for l in open('seen_holes.txt',encoding='utf8'):
    l=l.split('#')[0].split()
    if not l: continue
    hit=[i for i in rows0 if ('%08x'%i==l[0] or name(i).startswith(l[0])) and rows0[i][4] in(1,2)]; assert hit,l
    for i in hit:
        r=bytearray(rows0[i]); s=r[4]
        if l[1]=='sheer': t=nets[s]; r[6]=(r[6]|2)&~32; r[8:10]=t[8:10]; r[12:27]=t[12:27]
        elif r[6]&2: continue
        else:
            m0=ptsof(int.from_bytes(masks[struct.unpack_from('<H',r,8)[0]][4:488],'little'),s); m=m0.copy()
            for w in l[1].split('+'):
                if w.startswith('cover-'): m|=RG[s,PART[w[6:]]]
                else: m&=~RG[s,PART[w]]
            r=row_of(r,m,s,m0)
        rows0[i]=bytes(r); g[at_[i]:at_[i]+32]=r
    print('seen',l[0],l[1],len(hit),'garments')
# Limits set by what the photographed people show: a woman's belly is seen as bare from 7% (crop tops); nothing but crop tops lies between 6% and 20%.
LIMITS=[(1,5,6)]
rg_=bytearray(rd('regions.bin')); rn_,rs_=struct.unpack_from('<II',rg_); R_OLD=dict(R); R_NEW=dict(R)
for s,k,v in LIMITS:
    rg_[8+((s-1)*rn_+k)*rs_]=v; R_NEW[s,k]=(v,)+tuple(R[s,k][1:]); n_=0
    for i,r in rows0.items():
        q_=struct.unpack_from('<H',r,8)[0]
        if r[4]==s and not r[6]&2 and q_!=0xffff and v<100*(RG[s,k]&~ptsof(int.from_bytes(masks[q_][4:488],'little'),s)).sum()/RG[s,k].sum() and r[5] in(1,2,3,10,13,14,18):
            r=bytearray(r); b_=struct.unpack_from('<I',r,12)[0]; n_+=not b_>>R[s,k][1]&1; struct.pack_into('<I',r,12,b_|1<<R[s,k][1]); rows0[i]=bytes(r); g[at_[i]:at_[i]+32]=r
    print('limit',s,k,'->',v,'garments now over it',n_)
R.update(R_NEW)
new={}; stat=collections.Counter()
for i in rows0:
    if not able(i): continue
    r=rows0[i]; s=r[4]; cl,ln=own(i); m0=ptsof(int.from_bytes(masks[struct.unpack_from('<H',r,8)[0]][4:488],'little'),s)
    m=shape(m0,s,cl,'','',cl,ln) if cl in('o','h') and r[5]!=13 else m0
    q=row_of(r,m,s,m0) if (m!=m0).any() else bytearray(r); q[6]=(q[6]&~4)|(4 if cl=='o' else 0); new[i]=bytes(q); stat['base changed']+=(m!=m0).any()
pairs={}
for v in mem.values():
    for x in v:
        if able(x[0]) and x[1]!=0x44e21c90 and (x[0],x[1]) not in pairs:
            i,w=x[0],x[1]; r=rows0[i]; s=r[4]; ocl,oln=own(i); cl,ti,ln=way(w); recs={t[0] for t in rec(i)[1]}
            if not(cl or ti or ln): pairs[i,w]=None; continue
            m0=ptsof(int.from_bytes(masks[struct.unpack_from('<H',r,8)[0]][4:488],'little'),s)
            m=shape(m0,s,cl or ocl,ti,ln,ocl,oln); q=row_of(r,m,s,m0); q[6]=(q[6]&~4)|(4 if (cl or ocl)=='o' and not ti else 0)
            pairs[i,w]=bytes(q) if q[8:27]!=new[i][8:27] or q[6]!=new[i][6] else None; stat[(cl or ocl)+'|'+ti+'|'+(ln if ln!=oln else '')]+=pairs[i,w] is not None
for i,q in new.items(): g[at_[i]:at_[i]+32]=q
P_=sorted((i,w) for i,w in pairs if pairs[i,w]); wi={p:n for n,p in enumerate(P_)}
os.makedirs(OUT_,exist_ok=True)
open(OUT_+'/regions.bin','wb').write(rg_)
open(OUT_+'/ways.bin','wb').write(struct.pack('<I',len(P_))+b''.join(struct.pack('<II',*p)+pairs[p][8:10]+bytes([pairs[p][6],0])+pairs[p][12:16]+pairs[p][16:27]+b'\0' for p in P_))
open(OUT_+'/garments.bin','wb').write(g); open(OUT_+'/masks.bin','wb').write(struct.pack('<II',len(masks),st_)+b''.join(masks))
print('masks',nm_,'->',len(masks),'pairs',len(P_),dict(stat))
# what each outfit shows, before and after
import ana
G0=dict(G); mkrow=lambda r:(r[4],r[5],r[6],r[7],struct.unpack_from('<H',r,8)[0],struct.unpack_from('<I',r,12)[0]); G1={i:mkrow(g[o:o+32]) for i,o in at_.items()}
def bits2(v,s):
    ana.G={x[0]:(mkrow(pairs[x[0],x[1]]) if pairs.get((x[0],x[1])) else G1.get(x[0])) for x in v if x[0] in G1}; ids=[x[0] for x in v]; b=bits(ids,s)
    if s==1 and not b>>20&1:
        op=[i for i in ids if i in ana.G and ana.G[i][2]&4]
        if op:
            al=cl=0
            for i in ids:
                w=ana.G.get(i)
                if not w or not w[2]&1 or w[4]==0xffff or MS[w[4]]!=s: continue
                x_=MK[w[4]] if not w[2]&8 else MK[w[4]]&~R[s,8][2] if w[1]==12 else 0
                al|=x_
                if not w[2]&4: cl|=x_
            if pc(s,4,cl)//R[s,4][3]>50 and pc(s,4,al)//R[s,4][3]>15: b|=1<<20
    return b
e=bytearray(rd('exposure.bin')); ea={struct.unpack_from('<I',e,o)[0]:o for o in range(0,len(e),8)}; cn=collections.Counter(); blk=[]; unb=[]; perbit=collections.Counter()
for k,v in mem.items():
    ids=[x[0] for x in v]; s=sex(ids)
    if k not in ea or s not in(1,2) or set(ids)&child: continue
    ana.G=G0; ana.R.update(R_OLD); p=bits(ids,s); ana.R.update(R_NEW); b=bits2(v,s)
    if p==b: continue
    cn[s,'shows more' if b&~p else 'shows less']+=1
    for q in range(24):
        if (p^b)>>q&1: perbit[s,q,'+' if b>>q&1 else '-']+=1
    if s==1 and not p&0x3010ea and b&0x3010ea: blk.append(k)
    if s==1 and p&0x3010ea and not b&0x3010ea: unb.append(k)
    o_=struct.unpack_from('<I',e,ea[k]+4)[0]; struct.pack_into('<I',e,ea[k]+4,((o_|b&~p)&~(p&~b))&0xfffff)
open(OUT_+'/exposure.bin','wb').write(e); print(dict(cn),'at your setting: newly blocked',len(blk),'no longer',len(unb)); print(sorted(perbit.items(),key=lambda t:-t[1]))
# outfits.bin: rows are indexes of garments, from now on also of ways (count of garments + index)
f=bytearray(rd('outfits.bin')); n_=struct.unpack_from('<I',f)[0]; order=[struct.unpack_from('<I',g,o)[0] for o in range(0,len(g),32)]; nG=len(order); a0=4+(n_+1)*8; amb=0
for q in range(n_):
    k,a=struct.unpack_from('<II',f,4+q*8); z1=struct.unpack_from('<I',f,4+q*8+12)[0]; by=collections.defaultdict(list)
    for x in mem[k]: by[x[0]].append(x[1])
    for j in range(a,z1):
        r_=struct.unpack_from('<H',f,a0+j*2)[0]; i=order[r_]; l_=by[i]; amb+=len(l_)>1
        w=next((w for w in l_ if (i,w) in wi),None)
        if w is not None and len(l_)==1: struct.pack_into('<H',f,a0+j*2,nG+wi[i,w])
open(OUT_+'/outfits.bin','wb').write(f); print('outfit rows with two ways',amb,'max index',nG+len(P_)); pickle.dump((blk,unb),open('ways/changed.pkl','wb'))
