"""seeds.bin: the outfits loaded ahead of need, 8 per sex: women's 4 plain ones and one each for the
beach, sport, evening and a dress; men's 8 as before. Rows as undies.bin."""
import struct,collections,pickle,re,json,sqlite3
S=r"C:\NPC-Work"
D=r"C:\NPC-Work\source\src"
CAT=["-","swim","underwear","lingerie","sleep","sport","casual","smart","formal","work","outer","costume"]
g=open(D+r'\garments.bin','rb').read();G={struct.unpack_from('<I',g,o)[0]:g[o:o+32] for o in range(0,len(g),32)}
M_,_=pickle.load(open(S+r'\link2\final2.pkl','rb'));al=pickle.load(open(S+r'\meshlink\all-items-link.pkl','rb'))
_,mem=pickle.load(open(S+r'\suits\db.pkl','rb'))
strip=lambda f:re.sub(r'^(player_story000_0\d_|cs_[a-z_]+?_(?=[a-z]+_[fmcik][a-z]\d))','',f)
def file(i):
 if i in M_ and M_[i][0]:return strip(M_[i][0][0])
 a=al.get(i);return strip(a[1][0]) if a and a[1] else ''
tag={int(k):v for k,v in json.load(open(r'C:\NPC-Work\Research164\tag_names.json')).items()}
nm=lambda h:tag.get(h) or tag.get(h-2**32 if h>=2**31 else h+2**32) or '%08x'%(h&0xffffffff)
import csv
C={int(r['item'],16):r for r in csv.DictReader(open(r'C:\NPC-Work\Catalog\catalog-v1.csv',encoding='utf-8'))}
def file2(i):
 f=file(i)
 if f:return f,'link'
 r=C.get(i)
 if r and r['mesh']:return strip(re.sub(r'\+\d+$','',r['mesh'].split(' | ')[0])),'mesh'
 if r and r['label']:return r['label'],'label'
 return '','none'
BEACH,STREET,PARTY,FORMAL,WORK,SPORT,SLEEP,UNDER,COSTUME=range(1,10)
CN=['-','beach','street','party','formal','work','sport','sleep','underwear','costume']
KN={0:'-',1:'briefs',2:'swim shorts',3:'sport shorts',4:'casual shorts',5:'short skirt',6:'pencil skirt',7:'loose skirt',8:'jeans',9:'casual trousers',10:'dress trousers',11:'track trousers',12:'leggings',13:'work trousers',14:'pyjama trousers',20:'bra',21:'sports bra',22:'crop top',23:'tank top',24:'sport tank',25:'t-shirt',26:'sport t-shirt',27:'polo',28:'casual shirt',29:'dress shirt',30:'blouse',31:'sweatshirt',32:'work shirt',33:'bodice',34:'pyjama top',40:'short dress',41:'day dress',42:'evening dress',43:'jumpsuit',44:'nightdress',45:'uniform dress',46:'swimsuit',47:'lingerie body',48:'overalls',49:'sport suit',50:'towel',51:'costume',60:'jacket',61:'vest'}
B,T,P,F,W,X,Z,U,C_=BEACH,STREET,PARTY,FORMAL,WORK,SPORT,SLEEP,UNDER,COSTUME
# model family -> kind, contexts (main first). First match wins.
RULES=[
 ('undies(boxers|briefs|gstring|thong|tanga|swimming)',1,None),('undiesjammers',3,(X,B)),('undieshipshorts',14,(Z,U)),
 ('brabikini|bratriangle|brabalcony|brastrapless|brafullcup',20,None),('brasports',21,(X,T)),('brabondage|costumebondage',33,(P,U)),
 ('bodice(corset|bustier)',33,(P,U)),('lingerie(bodysuit|teddy)',47,(U,P)),('swimsuit',46,(B,)),
 ('shortsswim|shortsboard',2,(B,T)),('shortssports|shortstrack|shortspajamax',3,(X,T,B)),('shortshotpants',3,(X,P,T,B)),
 ('shortspajama|pantspyjama',14,(Z,)),('shorts(work|tactical)',4,(W,T)),('shortsjeans',4,(T,B,P)),('shortschinos',4,(T,B)),('shorts',4,(T,B)),
 ('skirttube',5,(P,T,B)),('skirtpencil',6,(T,F,P)),('skirtboho',7,(T,B)),('skirtcustom',7,(C_,T)),('skirt',5,(T,P)),
 ('pantsjeans|pantsbiker',8,(T,P)),('pantscargo',9,(T,W)),('pantschinos',9,(T,F)),('pantscropped',9,(T,B,F)),('pantsdress',10,(F,P,T)),
 ('pantstrack',11,(X,T)),('pantsleggings',12,(X,T,P)),('basebottoms',12,(X,T)),('pants(tactical|duty|work|turnout|scrubs)',13,(W,)),('pants',9,(T,)),
 ('tanktopcropped',22,(T,B,P,X)),('tanktopsports',24,(X,B,T)),('tanktop|racerback',23,(T,B,P)),
 ('tshirtcrop',22,(T,P,B)),('shirtcrop',22,(T,P,B)),('tshirtoffshoulder',30,(T,B,P)),('tshirtsports',26,(X,T)),('tshirtscrubs',32,(W,)),('tshirtpolo',27,(T,W)),('tshirt',25,(T,)),
 ('basetops',26,(X,)),('shirtcuban',28,(T,B)),('shirtblouse',30,(T,F,P)),('shirtdress',29,(F,T,P)),('shirt(duty|tactical|scrubs)',32,(W,)),('shirtpajama',34,(Z,)),('shirt',28,(T,)),
 ('hoodie|sweatshirt',31,(T,X)),
 ('dressmini',40,(P,T)),('dress(sun|tunic|tank)',41,(T,B)),('dresswrap',41,(T,B,P,F)),('dresscocktail',42,(P,F)),('dressblouson',40,(P,T)),('dressjumpsuit',43,(P,T,F)),('dressplaysuit',43,(T,B)),
 ('dressnightgown',44,(Z,U)),('dress(uniform|hospital)',45,(W,)),('dress',41,(T,)),
 ('fullbody(sport|romper|bodysuit|scuba)|bodysuitsport',49,(X,)),('fullbody(boiler|over|flight)',48,(W,)),('towel',50,(Z,B)),('costume|legacy|fursuit|mascot',51,(C_,)),
 ('jacketrobe|robe',60,(Z,)),('jacket(suit|blazer)|vest(nolapel|shawl)',60,(F,T)),('jackettrack',60,(X,T)),('jacket|coat',60,(T,)),('gilet(lifevest|hivis|tactical)|armor|apron',61,(W,)),('gilet',61,(T,)),
 ('dirtycop',32,(W,)),
]
LAB=[('racerback',24,(X,T)),('fursuit|mascot',51,(C_,)),('leggings',12,(X,T)),('eris.*shorts|heat racer',3,(X,T,B)),('bikini bra',20,(B,)),(r'\bbra\b|purple bra',20,None),('bustier',33,(P,U)),('briefs|underwear',1,None),
 ('crop',22,(T,P,B)),('tank',23,(T,B,P)),('t-shirt',25,(T,)),('dress shirt',29,(F,T,P)),('shirt',28,(T,)),('track jacket',60,(X,T)),('jacket',60,(T,)),('denim pants',8,(T,P)),('cargo shorts|shorts',4,(T,B)),('dress',41,(T,)),('pants',9,(T,))]
R=r"C:\NPC-Work\source\src"
g=open(R+r'\garments.bin','rb').read();G={struct.unpack_from('<I',g,o)[0]:g[o:o+32] for o in range(0,len(g),32)}
rd=lambda f:open((S+r'\ctx\full_before\src' if f=='long.bin' else R)+'\\'+f,'rb').read()
gr=rd('groups.bin');P={struct.unpack_from('<I',gr,o)[0]:struct.unpack_from('<II',gr,o+4) for o in range(0,len(gr),12)}
ex=rd('exposure.bin');X_={struct.unpack_from('<I',ex,o)[0]:struct.unpack_from('<I',ex,o+4)[0] for o in range(0,len(ex),8)}
d=sqlite3.connect('file:C:/NPC-Work/Research164/garments.sqlite?mode=ro',uri=True)
el={(m,f&0xffffffff,l&0xffffffff,o&0xffffffff):e for m,f,l,o,e in d.execute('select model,filing,look_id,outfit,eligible from look')}
old=[struct.unpack_from('<QIIIB',rd('long.bin'),o) for o in range(0,924,21)]
c=rd('catalog165.bin');rows=[struct.unpack_from('<QIIIB',c,o) for o in range(0,len(c),21)]

M=rd('population.bin');K={}
import glob
n=open(R+r'\npc.rs',encoding='utf-8').read();mf=re.search(r'MODELS: &\[u8\] = include_bytes!\("([^"]+)"',n).group(1);b=rd(mf)
K={struct.unpack_from('<Q',b,o)[0]:b[o+8] for o in range(0,len(b),9)}
player={0x6b13b6b43f959856,0xfbf1dae41545b75d}
SM={1:0x3060ff,2:0x4f9f00}
ctxs=lambda i:G[i][28]|G[i][29]<<8
kids=set(struct.unpack('<%dI'%(len(rd('child.bin'))//4),rd('child.bin')))
L=0x3060ef
bitsof=lambda x:struct.unpack_from('<I',G[x],12)[0]
good=lambda x,sl:x in G and G[x][4]==1 and G[x][6]&1 and not G[x][6]&34 and G[x][5] in sl and bitsof(x)&L==0
LONG=1<<4
def pick(slots,x):return good(x,slots)
oldp=[(k,f,i,s) for k,f,i,s,_ in old if K.get(k,0)&3]
def before(sex):
 bin_=[]
 for extra in(0,1):
  for k,f,i,s in oldp:
   if K[k]&3!=sex or s not in P or X_.get(s,-1)&SM[sex]:continue
   t,b=P[s]
   if t and b and len(bin_)<8 and not any((not extra and x[0]==k) or x[3]==s or x[4:6]==(t,b) for x in bin_):bin_.append((k,f,i,s,t,b))
 return bin_
men=before(2);w=before(1)
plain=[x for x in w if KN[G[x[5]][27]]=='leggings'][:1]+[x for x in w if KN[G[x[5]][27]]=='jeans'][:2]
want=[('beach',1,(20,),lambda a:G[a][27] in(22,23,30),lambda b:G[b][27]==7),('beach',1,(20,),lambda a:G[a][27] in(22,23,30,28),lambda b:G[b][27] in(5,7)),
 ('sport',6,(),lambda a:G[a][27]==26,lambda b:G[b][27] in(12,11)),('evening',4,(),lambda a:G[a][27] in(30,29),lambda b:G[b][27] in(6,5,10,9)),('dress',0,(),None,None)]
out=[];usedk=set()
full=collections.Counter()
opts=collections.defaultdict(list)
for k,f,i,s,e in rows:
 if e!=1 or k in player or K.get(k,0)&3!=1 or s not in mem or any(x in kids for x,_,_ in mem[s]):continue
 on=[x for x,_,_ in mem[s] if x in G];amb=bool(K[k]&16)
 t=[x for x in on if good(x,(1,3))];b=[x for x in on if good(x,(4,5,6,11))]
 for n,(name,c,_,fa,fb) in enumerate(want):
  if fa is None:
   for x in on:
    if good(x,(7,)) and G[x][27]<44:opts[n].append((-bin(ctxs(x)).count('1'),bitsof(x)&LONG,not amb,len(mem[s]),k,f,i,s,x,0))
  else:
   for x in t:
    for y in b:
     if fa(x) and fb(y) and ctxs(x)>>c&1 and ctxs(y)>>c&1:opts[n].append((bitsof(x)&LONG,not amb,len(mem[s]),0,k,f,i,s,x,y))
setting=[]
for n in range(len(want)):
 o=sorted(opts[n]);print(want[n][0],n,len(o),[(('%08x'%r[4+3]),file(r[8]),file(r[9]) if r[9] else '-',r[:4],K[r[4]]) for r in o[:6]])
 if want[n][0]=='dress':
  o2=[r for r in o if file(r[8])!=file(o[0][8])] ;print('second dress',len(o2),file(o2[0][8]));setting.append(('dress',o2[0][4:]))
 if o and not(want[n][0]=='beach' and any(x[0]=='beach' for x in setting)):setting.append((want[n][0],o[0][4:]))
rows_=[]
L_=[x for _,x in setting];
import itertools
women=[y for p in itertools.zip_longest(plain,L_) for y in p if y][:8]
print(len(women),len(men),[(CN[G[x[4]][7]],file(x[4]),file(x[5]) if x[5] else '-') for x in women+men])
with open('ctx/seeds.bin','wb') as o:
 for sex,l in((1,women),(2,men)):
  for r in l:o.write(struct.pack('<QIIIIIB',*r,sex))
