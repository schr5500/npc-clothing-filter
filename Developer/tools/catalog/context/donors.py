"""donors.bin: which wardrobe to load for each garment. outfits.bin: the garments of each outfit.
donors.bin: nf ni ne nt (u32) | nf * (model key u64, filing u32, preset id u32, set u32) | nt * type u32
  | (ni+1) * (item u32, first entry u32) sorted by item | ne * (owner set u32, wardrobe u16, type u16)
outfits.bin: n (u32) | (n+1) * (set u32, first u32) sorted by set | garment rows (u16, index in garments.bin)
Only presets the street population may wear (eligible), never the two protagonists' wardrobes."""
import sqlite3,struct,collections
d=sqlite3.connect('file:C:/NPC-Work/Research164/garments.sqlite?mode=ro',uri=True)
S='C:/NPC-Work/Research175/source/src/'
OUT='ctx/'; KEEP=3; COMMON=0x44e21c90; PLAYERS={0xe472b687,0xae2449ef}
u=lambda x:x&0xffffffff
g=open(S+'garments.bin','rb').read(); G={}; IDX={}
for n,i in enumerate(range(0,len(g),32)):
    it,sex,slot,fl,ctx=struct.unpack_from('<IBBBB',g,i); bits=struct.unpack_from('<I',g,i+12)[0]; ex=g[i+16:i+27]
    G[it]=(sex,slot,fl,bits,sum(min(e,100) for e in ex)); IDX[it]=n
child=open(S+'child.bin','rb').read(); child={struct.unpack_from('<I',child,i)[0] for i in range(0,len(child),4)}
whole={0x1a7ae6cb,0x1f563958,0x2eb4ca65,0x356158ca,0x3ddf9446,0x409eed4b,0x4159cacb,0x5a8595d4,0x6a6ec0d0,0x6bc9e542,0x76151e8c,0x8a993cdd,0x9014fec3,0x92a736a5,0x99e7d31f,0xac166e6b,0xbea8e1ae,0xcb2c6456,0xd1b30b93,0xe62e722a,0xf84cd3b3}
c=open(S+'catalog165.bin','rb').read()
rows=[struct.unpack_from('<QIIIB',c,i) for i in range(0,len(c),21)]
ms=collections.defaultdict(dict); skip=set()
for o,it,l in d.execute('select outfit,item,library from member order by outfit,pack,ordinal'):
    o,it=u(o),u(it)
    if it in child or it in whole: skip.add(o)
    if it in G: ms[o].setdefault(it,u(l))
wear=lambda i:1<=G[i][1]<=17 and G[i][1]!=10
def shows(s):
    a=[G[i][4] for i in ms[s] if G[i][1] in(1,2,3,7,13)]; b=[G[i][4] for i in ms[s] if G[i][1] in(4,5,6,11,7,13)]
    return min(a,default=900)+min(b,default=900)
fs=collections.defaultdict(list)
for k,f,i,s,e in rows:
    if e and f not in PLAYERS: fs[f].append((k,i,s))
rep={f:min(v,key=lambda x:(shows(x[2]),x[2])) for f,v in fs.items()}
has=collections.defaultdict(dict)                      # filing -> item -> (owner,type)
for f,v in fs.items():
    for k,i,s in v:
        for it,l in ms[s].items():
            if wear(it): has[f].setdefault(it,(s,l))
# The common type first, then the wardrobes that hold the most garments: few loads serve many.
items=collections.defaultdict(list)
for f,h in has.items():
    for it,(s,l) in h.items(): items[it].append((l!=COMMON,-len(h),f,s,l))
used=sorted({f for v in items.values() for _,_,f,_,_ in sorted(v)[:KEEP]}); fi={f:n for n,f in enumerate(used)}
types=sorted({l for v in items.values() for *_,l in sorted(v)[:KEEP]}); ti={t:n for n,t in enumerate(types)}
ent=[];idx=[]
for it in sorted(items):
    idx.append((it,len(ent)))
    for _,_,f,s,l in sorted(items[it])[:KEEP]: ent.append((s,fi[f],ti[l]))
idx.append((0xffffffff,len(ent)))
b=struct.pack('<4I',len(used),len(idx)-1,len(ent),len(types))
for f in used: k,i,s=rep[f]; b+=struct.pack('<QIII',k,f,i,s)
b+=b''.join(struct.pack('<I',t) for t in types)+b''.join(struct.pack('<II',*x) for x in idx)+b''.join(struct.pack('<IHH',*x) for x in ent)
open(OUT+'donors.bin','wb').write(b)
print('wardrobes',len(used),'garments',len(idx)-1,'entries',len(ent),'types',len(types),'bytes',len(b))
sets=sorted(s for s in ms if s not in skip and any(wear(i) for i in ms[s]))
o=[];ix=[]
for s in sets: ix.append((s,len(o))); o+=[IDX[i] for i in ms[s]]
ix.append((0xffffffff,len(o)))
b=struct.pack('<I',len(sets))+b''.join(struct.pack('<II',*x) for x in ix)+struct.pack(f'<{len(o)}H',*o)
open(OUT+'outfits.bin','wb').write(b); print('outfits',len(sets),'skipped children/one-model',len(skip),'bytes',len(b))
