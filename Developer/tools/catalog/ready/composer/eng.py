"""Exposure engine: the mod's measure (Layers::bits) judged on the way really worn, after the game's conflict check (F7b)
and way pass (F7c). Python integers as body-point sets."""
import struct,pickle,collections,functools,csv,re,sys,os
B0='C:/NPC-Work/'; S=B0+'dress/'; T=B0+'tags/'; O=T+'fix/'
OLD='C:/NPC-Work/work/'
A='C:/NPC-Work/'; D=A+'Research175/source/src/'
CC=collections.Counter; COMMON=0x44e21c90
P,FULL,SETS,TRAIT,order,keys=pickle.load(open(S+'packs.pkl','rb')); CATT,CAT=pickle.load(open(S+'cat.pkl','rb')); MAP=pickle.load(open(S+'maps.pkl','rb')); PC=pickle.load(open(O+'pcat.pkl','rb'))
rd=lambda f:open(D+f,'rb').read()
u=lambda b,o:struct.unpack_from('<I',b,o)[0]; I_=lambda b:int.from_bytes(b[:484],'little')
g_=rd('garments.bin')
# sex slot flags context mask bits exposure kind contexts family
G={u(g_,o):(g_[o+4],g_[o+5],g_[o+6],g_[o+7],struct.unpack_from('<H',g_,o+8)[0],u(g_,o+12),tuple(g_[o+16:o+27]),g_[o+27],struct.unpack_from('<H',g_,o+28)[0],struct.unpack_from('<H',g_,o+30)[0]) for o in range(0,len(g_),32)}
m_=rd('masks.bin'); mn,mst=u(m_,0),u(m_,4); MK=[I_(m_[8+i*mst+4:8+(i+1)*mst]) for i in range(mn)]; MS=[m_[8+i*mst] for i in range(mn)]
r_=rd('regions.bin'); rn,rs=u(r_,0),u(r_,4); R={}
for s in(1,2):
    R[s]=[]
    for k in range(rn):
        a=8+((s-1)*rn+k)*rs; p=I_(r_[a+4:a+rs]); R[s].append((r_[a],r_[a+1],p,p.bit_count()))
w_=rd('ways.bin'); WAYS={}
for i in range(u(w_,0)):
    o=4+i*28; WAYS[u(w_,o),u(w_,o+4)]=(struct.unpack_from('<H',w_,o+8)[0],w_[o+10],u(w_,o+12),tuple(w_[o+16:o+27]))
w_=rd('worn.bin')   # the ways the game itself puts a garment in, as the mod judges them
for i in range(u(w_,0)):
    o=4+i*28; WAYS.setdefault((u(w_,o),u(w_,o+4)),(struct.unpack_from('<H',w_,o+8)[0],w_[o+10],u(w_,o+12),tuple(w_[o+16:o+27])))
p_=rd('parts.bin'); PARTS={(u(p_,o+4),u(p_,o)):p_[o+8] for o in range(0,len(p_),9)}
c_=rd('conflicts.bin'); LISTS={}; at=4
for _ in range(u(c_,0)):
    n=u(c_,at+4); LISTS[u(c_,at)]=frozenset(struct.unpack_from('<%dI'%n,c_,at+8)); at+=8+n*4
ch_=rd('child.bin'); CHILD={u(ch_,i) for i in range(0,len(ch_),4)}
WHOLE={0x1a7ae6cb,0x1f563958,0x2eb4ca65,0x356158ca,0x3ddf9446,0x409eed4b,0x4159cacb,0x5a8595d4,0x6a6ec0d0,0x6bc9e542,0x76151e8c,0x8a993cdd,0x9014fec3,0x92a736a5,0x99e7d31f,0xac166e6b,0xbea8e1ae,0xcb2c6456,0xd1b30b93,0xe62e722a,0xf84cd3b3}
d_=rd('donors.bin'); nf,ni,ne,nt=struct.unpack_from('<4I',d_,0); ty0=16+nf*20; it0=ty0+nt*4; en0=it0+(ni+1)*8
DONOR={}   # item -> (way, owner set)
for i in range(ni):
    a,b=u(d_,it0+i*8+4),u(d_,it0+i*8+12)
    if b>a: own,_,ty=struct.unpack_from('<IHH',d_,en0+a*8); DONOR[u(d_,it0+i*8)]=(u(d_,ty0+ty*4),own)
KNOWN,SHEER,OPEN,UNDER,PROXY=1,2,4,8,32
def chain(i):
    for _ in range(8):
        yield i
        i=P[i][0] if i in P else 0
        if not i: return
@functools.lru_cache(None)
def layer(i,w,RANK={h:i for i,h in enumerate(order)}):
    for x in chain(i):
        for n,r,t in FULL.get(x,()):
            if n==w:
                v=u(r,0x40)
                if v: return RANK.get(v,0)
    return 0
@functools.lru_cache(None)
def tokens(i,w):
    for x in chain(i):
        for n,r,t in FULL.get(x,()):
            if n==w and t: return tuple(t)
    return ()
@functools.lru_cache(None)
def owned(i): return frozenset(n for x in chain(i) for n,_,_ in FULL.get(x,()))
@functools.lru_cache(None)
def trans(i,w):
    o={}
    for x in chain(i):
        for n,m in MAP.get(x,()):
            if n==w: return m
    return o
@functools.lru_cache(None)
def kind(i,w):
    for x in chain(i):
        v=PC[x][2].get(w,0) if x in PC else 0
        if v: return v
    return next((PC[x][1] for x in chain(i) if x in PC and PC[x][1]),0)
def waypass(rows):
    """rows (piece, asked way) that stayed on -> worn ways"""
    ix=sorted(range(len(rows)),key=lambda k:layer(*rows[k])); T_=[]
    for k in ix:
        for t in tokens(*rows[k]):
            if t not in T_: T_.append(t)
    out=[w for _,w in rows]
    if T_:
        for k,(i,w) in enumerate(rows):
            ow=owned(i)
            if len(ow)<2: continue
            m=trans(i,w)
            for t in T_:
                t=m.get(t,t)
                if t in ow: out[k]=t; break
    return out
def stay(kinds,groups=None):
    """F7b: later wins; kinds in list order"""
    on=[True]*len(kinds); ex=set()
    for i in range(len(kinds)-1,-1,-1):
        k=kinds[i]
        if not k or not on[i]: continue
        if k in ex:
            on[i]=False
            if groups and groups[i] is not None:
                for j,q in enumerate(groups):
                    if q==groups[i]: on[j]=False
        else: ex|=LISTS.get(k,frozenset())
    return on
def slot_of(i,w): return PARTS.get((i,w)) or (G[i][1] if i in G else 0)
# meshes the way pass brings that ways.bin does not hold: measured in dress/expo.pkl
EXTRA={}
def load_extra():
    ex=pickle.load(open(S+'expo.pkl','rb')); C={}
    import numpy as np
    for f in(OLD+'geo/classified.pkl',OLD+'suits/classified_suits.pkl',OLD+'link2/all_meas.pkl',S+'measw.pkl'):
        for k,v in pickle.load(open(f,'rb')).items(): C.setdefault(k,v)
    for (i,w),(fa,fb,d) in ex.items():
        if (i,w) in WAYS or fb not in C: continue
        cv=np.packbits(np.unpackbits(np.asarray(C[fb]['cov'],np.uint8))[:484*8]); EXTRA[i,w]=I_(cv.tobytes().ljust(484,b'\0'))
    return EXTRA
IMPOSED=pickle.load(open(S+'imposed.pkl','rb'))
@functools.lru_cache(None)
def worn(i,w):
    """(slot, flags, mask int or None, sex of the mask, bits, exposure): None mask = not measured"""
    g=G.get(i)
    if g is None: return None
    sl=slot_of(i,w) or g[1]
    if (i,w) in WAYS: m,f,b,e=WAYS[i,w]
    else: m,f,b,e=g[4],g[2],g[5],g[6]
    if (i,w) not in WAYS and w!=COMMON and (i,w) in IMPOSED:
        if (i,w) in EXTRA: return sl,f,EXTRA[i,w],MS[g[4]] if g[4]!=0xffff else g[0],b,e
        return sl,f,None,0,b,e
    if not f&KNOWN or m==0xffff or m>=mn: return sl,f,None,0,b,e
    return sl,f,MK[m],MS[m],b,e
def judge(sex,ws):
    """ws: list of worn() rows. bits shown, uncovered percent, slots present, unknown clothing"""
    al=ou=cl=0; pres=0; unk=0
    low=R[sex][8][2]
    for x in ws:
        sl,f,m,ms,_,_=x
        if sl<32: pres|=1<<sl
        if m is None or ms!=sex:
            if 1<=sl<=17 and sl!=10: unk+=1
            continue
        al|=m
        if not f&UNDER:
            ou|=m
            if not f&OPEN: cl|=m
        elif sl==12: ou|=m&~low; cl|=m&~low
    return bits(sex,al,ou,cl),al,ou,cl,pres,unk
def unc(sex,m): return [((n-(p&m).bit_count())*100//n) if n else 0 for _,_,p,n in R[sex]]
def bits(sex,al,ou,cl):
    b=0; sh=[]
    for t,bit,p,n in R[sex]:
        sh.append(bool(n) and (n-(p&al).bit_count())*100>t*n)
    for i,(t,bit,p,n) in enumerate(R[sex]):
        if bit<32 and sh[i] and not(i==8 and not sh[9] and not sh[7]): b|=1<<bit
    def un(k,m): _,_,p,n=R[sex][k]; return ((n-(p&m).bit_count())*100//n) if n else 0
    u4=un(4,ou)
    if sex==1 and (u4>50 or(u4>15 and un(4,cl)>50)): b|=1<<20
    if un(8,ou)>50: b|=1<<21 if sex==1 else 1<<22
    return b
LV={1:[1<<4,1|1<<13|1<<14,1<<1,1<<20,1<<2,1<<3,1<<5|1<<21,1<<6|1<<7],2:[1<<15,1<<8|1<<17|1<<19,1<<18,1<<16,1<<9,1<<10,1<<11|1<<22,1<<12]}
SEXM={1:0x3060ff,2:0x4f9f00}; UPPER={1:LV[1][0]|LV[1][1]|LV[1][2]|LV[1][3]|1<<7,2:0}
def states(L):
    o=[]
    for t in range(5):
        for b in range(4):
            m=0
            for k in range(t,4): m|=L[k]
            for k in range(4+b,7): m|=L[k]
            if m: o.append(((t,b),m|L[7]))
    return o+[((4,3),L[7])]
ST={s:states(LV[s]) for s in(1,2)}
def level(sex,b):
    """most revealing level shown on each half: 0 covered, 1.. (upper 1-4, lower 1-3)"""
    a=next((k+1 for k in range(3,-1,-1) if b&LV[sex][k]),0); c=next((k-3 for k in range(6,3,-1) if b&LV[sex][k]),0); return a,c
def leaves(s,d=0,lock=None):
    for i,w in SETS.get(s,()):
        if i in SETS and i not in P:
            if d<8: yield from leaves(i,d+1,lock if lock is not None else (i if locked(i) else None))
        elif i in P: yield i,w,lock
@functools.lru_cache(None)
def locked(s):
    for _ in range(8):
        if s not in TRAIT: return False
        p,v=TRAIT[s]
        if v: return v==0x3df4026d
        s=p
    return False
