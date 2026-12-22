"""build_people.py DIR : who wears what sort of clothes in the game. Run after build_ways.py, on its output.
Writes the garment's model family (its model without the colour) into garments.bin (u16 at 30) and people.bin:
  sets u32 | persons u32 | sets * (set u32, person u16) sorted | (persons + 1) * start u32 | families u16 (bit 15: only people further away wear it)
A person is one kind of NPC (a model with its wardrobe). Close: the clothes of their own wardrobe and of the 10 people most like them,
further: of the 40 most like them, by the tags and names the game gives its people and by the clothes they wear (folk.py: tested on hidden looks)."""
import sys,os; OUT_=sys.argv[1]
from folk import *
cl=[set().union(*[f for _,f in v]) if v else set() for v in looks]; S=sim(cl,.5)
fams=sorted({(row[i][4],fam(i)) for i in row if not fam(i).startswith('?')}); fid={f:n+1 for n,f in enumerate(fams)}; assert len(fams)<0x7fff
DRESS={1,2,3,4,5,6,7,8,9,11}
f_of={i:fid.get((row[i][4],fam(i)),0) for i in row}
def ids(j): return {f_of[x[0]] for s,_ in looks[j] for x in mem.get(s,()) if x[0] in row and row[x[0]][5] in DRESS}-{0}
OWN=[ids(j) for j in range(len(KS))]; T=[]
for i in range(len(KS)):
    nb=[j for j in np.argsort(-S[i])[:40] if S[i,j]>0.02]; a=set(OWN[i]).union(*[OWN[j] for j in nb[:10]]); b=set().union(*[OWN[j] for j in nb])-a if nb else set(); T.append((a,b))
pers={s:i for i,v in enumerate(looks) for s,_ in v}
# outfits in nobody's wardrobe (story scenes): the person whose clothes are most like them
voc=collections.defaultdict(set)
for i,c in enumerate(cl):
    for f in c: voc[f].add(i)
lone=0
for s in mem:
    if s in pers: continue
    v=[x[0] for x in mem[s] if x[0] in row and row[x[0]][5] in DRESS]; c=collections.Counter(j for i in v for j in voc.get(fam(i),()))
    if c: 
        best=max(c,key=lambda j:(c[j]/(len(cl[j])**.5),-j)); pers[s]=best; lone+=1
rows=sorted(pers.items()); off=[0]; ent=[]
for a,b in T: ent+=sorted(a)+[x|0x8000 for x in sorted(b)]; off.append(len(ent))
open(OUT_+'/people.bin','wb').write(struct.pack('<II',len(rows),len(T))+b''.join(struct.pack('<IH',*r) for r in rows)+struct.pack('<%dI'%len(off),*off)+struct.pack('<%dH'%len(ent),*ent))
g=bytearray(open(OUT_+'/garments.bin','rb').read())
for o in range(0,len(g),32): struct.pack_into('<H',g,o+30,f_of.get(struct.unpack_from('<I',g,o)[0],0))
open(OUT_+'/garments.bin','wb').write(g)
print('people',len(T),'outfits',len(rows),'of them in no wardrobe',lone,'families',len(fams),'close/further per person',np.median([len(a) for a,_ in T]),np.median([len(b) for _,b in T]),'bytes',os.path.getsize(OUT_+'/people.bin'))
