"""The kind the game counts a garment as, by how it is worn (kinds.bin).

The game's own check of an outfit (0x2791bb0) takes off every piece whose kind is on the list of
another piece's kind, going from the last piece to the first. The kind of a piece is trait
0xd4a5bd74 of the way it is worn (its own, else its parents'), else the piece's category.
The lists themselves are read from the game while it runs (rules.rs).

python -I build_kinds.py PACKS_RPF INDEX_CSV_DIR GARMENTS_BIN OUT
  kinds.bin : u32 count, rows (item, kind) sorted; u32 count, rows (item, way, kind) sorted, only
              the ways that make it another kind
"""
import sys,struct,csv,zlib
packs,idx,gbin,out=sys.argv[1:5]
PIECE=0xf795e8ba; FIT=0xd4a5bd74
u=lambda b,p:struct.unpack_from('<I',b,p)[0]; q8=lambda b,p:struct.unpack_from('<Q',b,p)[0]
f=open(packs,'rb'); index=list(csv.DictReader(open(idx+'/packs-index.csv',encoding='utf-8-sig')))
def fetch(p):
    f.seek(p); z=zlib.decompressobj(); v=z.decompress(f.read(65536))
    while not z.eof:
        x=f.read(65536)
        if not x: raise ValueError(p)
        v+=z.decompress(x)
    return v
def blocks(b):
    if b[16:20]!=b'0DRP': return []
    s=u(b,56)-0x50000000; n=u(b,76)&65535
    if not(0<s<len(b) and n<4096 and s+n*16<=len(b)): return []
    return [(u(b,j),u(b,j+8)-0x50000000,u(b,j+4)) for j in range(s,s+n*16,16)]
G=open(gbin,'rb').read(); STEP=32
P={}   # piece -> (parent, category, {way: category as worn that way})
def read(ix):
    b=fetch(int(index[ix]['offset'],16)); B=blocks(b)
    end=u(b,56)-0x50000000+16*(u(b,76)&65535) if len(b)>=80 else 0
    if not 0<end<16777216: return
    for c in index[ix+1:ix+9]:
        B=blocks(b)
        if (B and max(i+n for _,i,n in B)<=len(b)) or c['type']=='30445250': break
        b+=fetch(int(c['offset'],16))
    B=blocks(b)
    if not any(k==PIECE for k,_,_ in B): return
    def at(q):
        s=(q&4095)-1
        return B[s][1]+(q>>20) if 0<=s<len(B) and (q>>20)<B[s][2] else None
    def fit(o,n):
        for k in range(n if o is not None else 0):
            e=o+24*k
            if u(b,e)==FIT and u(b,e+8):
                a=at(q8(b,e+16)); return u(b,a) if a is not None else 0
        return 0
    for k,i,s in B:
        if k!=PIECE: continue
        for r in range(i,i+s,88):
            if u(b,r) in P: continue
            w=at(q8(b,r+16)); ways={}
            for j in range(u(b,r+8) if w is not None else 0):
                e=w+j*0xb8; ways[u(b,e)]=fit(at(q8(b,e+168)),u(b,e+176)&0xffff)
            P[u(b,r)]=(u(b,r+4),u(b,r+24),ways)
bad=0
for ix,x in enumerate(index):
    if x['type']!='30445250': continue
    try: read(ix)
    except (struct.error,IndexError,ValueError,zlib.error): bad+=1

def chain(i):
    seen=[]
    while i in P and i not in seen: seen.append(i); i=P[i][0]
    return seen
kinds=[]; others=[]
for i in sorted(u(G,k) for k in range(0,len(G)//STEP*STEP,STEP)):
    c=chain(i); kind=next((P[x][1] for x in c if P[x][1]),0)
    if not kind: continue
    kinds.append((i,kind))
    for w in sorted({w for x in c for w in P[x][2]}):
        as_worn=next((P[x][2][w] for x in c if P[x][2].get(w)),kind)
        if as_worn!=kind: others.append((i,w,as_worn))
with open(out,'wb') as o:
    o.write(struct.pack('<I',len(kinds))+b''.join(struct.pack('<II',*x) for x in kinds))
    o.write(struct.pack('<I',len(others))+b''.join(struct.pack('<III',*x) for x in others))
print('pieces read',len(P),'unreadable',bad,'garments',len(kinds),'of',len(G)//STEP,'ways that change the kind',len(others))
