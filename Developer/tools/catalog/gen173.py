"""Builds the Research173 data files from catalog-v1 + coverage masks. Read-only on game data.
Outputs (in argv[1]):
 garments.bin  sorted by item: 32-byte rows
   u32 item | u8 sex(1 F,2 M,0 ?) | u8 slot | u8 flags | u8 category | u16 mask(0xffff none) | u16 pad
   | u32 bits (20-bit layout, own half, own sex; unknown = whole half) | u8 exp[11] (percent) | u8 kind | 2 pad... see ROW
 masks.bin     u32 count | u32 stride | then count * (u8 sex, pad[3], bits[stride-4])
 regions.bin   for sex f,m: 11 * (u8 threshold%, pad[3], bits[stride-4])
 exposure.bin  sorted set -> u32 bits (layered, conservative)
"""
import sys;sys.dont_write_bytecode=True
sys.path.insert(0,r'C:\NPC-Work\geo')
import csv,pickle,struct,re,collections,sqlite3,numpy as np,os
from vis import bodysamples
from regions import regions
SC=r'C:\NPC-Work'+'\\'
A=r'C:/NPC-Work'
OUT=sys.argv[1]
REG=['nipples','elbow','shoulders','chest_line','breasts','stomach','back','buttocks','intimate','thighs','knees']
T=dict(nipples=0.3,elbow=0.5,shoulders=0.3,chest_line=0.3,breasts=0.15,stomach=0.2,back=0.25,buttocks=0.25,intimate=0.15,thighs=0.12,knees=0.85)
# bit layout shared with the mod's settings (old 20-category layout)
BITS={'f':dict(shoulders=0,stomach=1,knees=2,thighs=3,elbow=4,buttocks=5,intimate=6,nipples=7,chest_line=13,back=14),
      'm':dict(shoulders=8,knees=9,thighs=10,buttocks=11,intimate=12,elbow=15,breasts=16,chest_line=17,stomach=18,back=19)}
UPPER_R={'nipples','elbow','shoulders','chest_line','breasts','stomach','back'}
LOWER_R={'buttocks','intimate','thighs','knees'}
CL=pickle.load(open(SC+r'geo\classified.pkl','rb'))
NPTS={s:len(bodysamples(s)[0]) for s in 'fm'}
STRIDE=4+(max(NPTS.values())+7)//8
STRIDE=(STRIDE+7)//8*8
def cov(f):
 o=CL[f];return np.unpackbits(o['cov'])[:NPTS[o['sex']]].astype(bool)
REGM={}
for s in 'fm':
 S,_=bodysamples(s);R=regions(S,s);REGM[s]={k:R[k] for k in REG}
def bits_of(c,s,scope):
 b=0
 for k in REG:
  if k not in BITS[s] or k not in scope:continue
  r=REGM[s][k]
  if not r.any():continue
  if 1-c[r].mean()>T[k]:b|=1<<BITS[s][k]
 return b
def half_bits(s,half):
 sc=UPPER_R if half=='upper' else LOWER_R if half=='lower' else UPPER_R|LOWER_R
 return sum(1<<BITS[s][k] for k in sc if k in BITS[s])
# ---- slots from the mod's parts table
P=r'../../source/src/'
d=open(P+'parts.bin','rb').read()
parts={struct.unpack_from('<I',d,j)[0]:d[j+8] for j in range(0,len(d),9)}
CAT={c:i for i,c in enumerate(['','swim','underwear','lingerie','sleep','sport','casual','smart','formal','work','outer','costume'])}
def key(f):
 b=re.sub(r'^(player_story000_0\d_|cs_[a-z]+_|[a-z]_[a-z]_[a-z]_\w+?_)','',f);p=b.split('_')
 return (p[0],p[-1]) if len(p)>2 else None
SIB=collections.defaultdict(list)
for f,o in CL.items():
 k=key(f)
 if k:SIB[k+(o['sex'],)].append(f)
masks=[];mindex={}
def addmask(c,s):
 kb=(s,np.packbits(c).tobytes())
 if kb not in mindex:mindex[kb]=len(masks);masks.append(kb)
 return mindex[kb]
rows=[];stat=collections.Counter();kinds={};HALF={}
cat_rows=list(csv.DictReader(open(A+'/Catalog/catalog-v1.csv',encoding='utf-8')))
for r in cat_rows:
 it=int(r['item'],16);sx={'F':'f','M':'m'}.get(r['sex'])
 half=r['half'];HALF[it]=half;slot=parts.get(it,0)
 if not slot:slot={'upper':1,'lower':4,'full':7}.get(half,0)
 if r['slot']=='underwear':slot=parts.get(it) or (8 if half=='upper' else 9)
 if r['slot']=='jackets':slot=parts.get(it) or 10
 fams=[f for f in r['mesh'].split(' | ') if f]
 c=None
 if r['source'] in('geometry','geometry-variant'):
  fs=[f for f in fams if f in CL and (sx is None or CL[f]['sex']==sx)]
  if fs:
   sx=sx or CL[fs[0]]['sex'];fs=[f for f in fs if CL[f]['sex']==sx]
   c=np.logical_and.reduce([cov(f) for f in fs])
 elif r['source'].startswith('sibling'):
  for sxx in ([sx] if sx else ['f','m']):
   fs=[g for f in fams if key(f) for g in SIB.get(key(f)+(sxx,),[])]
   if fs:sx=sxx;c=np.logical_and.reduce([cov(f) for f in fs]);break
 flags=0;m=0xffff;b=0
 if r['sheer']=='yes' and c is not None and sx:
  c=c&REGM[sx]['knees'];flags|=2
 if r['open']=='1':flags|=4
 if slot in(8,9):flags|=8
 if slot==10:flags|=16
 scope=UPPER_R if half=='upper' else LOWER_R if half=='lower' else UPPER_R|LOWER_R
 if c is not None and sx:
  flags|=1;m=addmask(c,sx);b=bits_of(c,sx,scope);stat['mask']+=1
 elif sx:
  b=half_bits(sx,half if half in('upper','lower','full') else 'full');stat['unknown']+=1
 else:stat['nosex']+=1
 exp=[int(r['exp_'+k]) if r.get('exp_'+k,'')!='' else 255 for k in REG]
 kind=r['kind'];kinds.setdefault(kind,len(kinds)+1)
 rows.append((it,{'f':1,'m':2}.get(sx,0),slot,flags,CAT.get(r['category'],0),m,b,exp,min(kinds[kind],255)))
rows.sort()
with open(os.path.join(OUT,'garments.bin'),'wb') as o:
 for it,sx,slot,fl,cat,m,b,exp,kind in rows:
  o.write(struct.pack('<IBBBBHHI11BB',it,sx,slot,fl,cat,m,0,b,*exp,kind)+b'\0'*4)
ROWSIZE=4+4+2+2+4+11+1+4
with open(os.path.join(OUT,'masks.bin'),'wb') as o:
 o.write(struct.pack('<II',len(masks),STRIDE))
 for s,bb in masks:o.write(bytes([{'f':1,'m':2}[s],0,0,0])+bb.ljust(STRIDE-4,b'\0'))
with open(os.path.join(OUT,'regions.bin'),'wb') as o:
 o.write(struct.pack('<II',len(REG),STRIDE))
 for s in 'fm':
  for k in REG:
   bb=np.packbits(REGM[s][k]).tobytes()
   bit=BITS[s].get(k,255)
   o.write(bytes([int(round(T[k]*100)),bit,0,0])+bb.ljust(STRIDE-4,b'\0'))
# ---- per-set layered exposure for the population/refresh tables
G={r[0]:r for r in rows}
MK=[(s,np.unpackbits(np.frombuffer(bb,np.uint8))[:NPTS['f' if s=='f' else 'm']].astype(bool)) for s,bb in masks]
db=sqlite3.connect(f'file:{A}/Research164/garments.sqlite?mode=ro',uri=True)
members=collections.defaultdict(set)
for o_,it in db.execute('select outfit,item from member where library=?',(0x44e21c90,)):members[o_].add(it)
old=open(P+'exposure.bin','rb').read()
oldb={struct.unpack_from('<I',old,j)[0]:struct.unpack_from('<I',old,j+4)[0] for j in range(0,len(old),8)}
setbits={};sc=collections.Counter()
for s_,its in members.items():
 garms=[G[i] for i in its if i in G]
 if not garms:continue
 sexes=collections.Counter(g[1] for g in garms if g[1]);
 if not sexes:continue
 sx=sexes.most_common(1)[0][0];sl='f' if sx==1 else 'm'
 c=np.zeros(NPTS[sl],bool);unk=0
 for g in garms:
  if g[1]!=sx:continue
  if g[5]!=0xffff and MK[g[5]][0]==sl:c|=MK[g[5]][1]
  else:unk+=1
 # an unknown piece covers nothing: the regions it would cover stay exposed.
 # A set may hold one half only (the look combines several sets): judge the halves it dresses.
 scope=set()
 for g in garms:
  if g[1]!=sx:continue
  h=HALF.get(g[0])
  if h=='upper':scope|=UPPER_R
  elif h=='lower':scope|=LOWER_R
  elif h=='full':scope|=UPPER_R|LOWER_R
 # Men: a set without a top is a bare chest. Women: judged on the halves the set dresses
 # (an underlayer from another record type may complete the look); the game-time check sees all.
 if sl=='m':scope=UPPER_R|LOWER_R
 b=bits_of(c,sl,scope)
 setbits[s_]=b;sc['sets']+=1;sc['with_unknown']+=bool(unk)
 if s_ in oldb:sc['same' if (oldb[s_]&(0x60ff if sx==1 else 0xf9f00))==b else 'diff']+=1
with open(os.path.join(OUT,'exposure.bin'),'wb') as o:
 for s_ in sorted(set(setbits)|set(oldb)):
  o.write(struct.pack('<II',s_,setbits.get(s_,oldb.get(s_,0))))
print('garments',len(rows),stat,'masks',len(masks),'stride',STRIDE,'points',NPTS,'kinds',len(kinds))
print('sets',sc)
