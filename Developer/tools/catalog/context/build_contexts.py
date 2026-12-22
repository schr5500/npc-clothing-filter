"""Context (what a garment is worn for) and kind (what it is) of every garment -> garments.bin
bytes 7 (main context), 27 (kind), 28-29 (all contexts, a bit each)."""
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
old=open(S+r'\ctx\full_before\src\garments.bin','rb').read();G={struct.unpack_from('<I',old,o)[0]:bytearray(old[o:o+32]) for o in range(0,len(old),32)}
tags=pickle.load(open('ctx/tags.pkl','rb'))
def joaat(s,h=0):
 for c in s.encode():h=(h+c)&0xffffffff;h=(h+(h<<10))&0xffffffff;h^=h>>6
 h=(h+(h<<3))&0xffffffff;h^=h>>11;return (h+(h<<15))&0xffffffff
fab=lambda n:tags.get((next(a for a,x in tags if x==joaat(n)),joaat(n)),set())
def tagset(v):return set().union(*[s for (a,x),s in tags.items() if x==joaat(v)] or [set()])
RICH=tagset('sequin')|tagset('latex');NIGHT=RICH|tagset('satin')|tagset('lace')|tagset('snakeskin')
FIX={12:(46,(B,)),8:(20,None),9:(1,None),17:(50,(Z,B)),18:(61,(W,)),10:(60,(T,))}
st=collections.Counter();why={}
def base(i):
 g=G[i];f,h=file2(i)
 cat=CAT[g[7]]
 und=(B,U) if cat=='swim' else (X,T) if cat=='sport' else (U,B)
 r=None
 if h in('link','mesh'):
  low=f.split('_')[0]
  for rx,k,c in RULES:
   if re.search(rx,low):r=(k,c);break
 elif h=='label':
  for rx,k,c in LAB:
   if re.search(rx,f.lower()):r=(k,c);break
 st[h if r else 'by slot']+=1
 if not r:r=FIX.get(g[5]) or {1:(25,(T,)),2:(23,(T,)),3:(28,(T,)),4:(9,(T,)),5:(4,(T,)),6:(5,(T,)),11:(9,(T,)),7:(41,(T,)),13:(48,(W,)),14:(26,(X,)),15:(12,(X,)),16:(47,(U,))}[g[5]]
 k,c=r
 if c is None:c=und
 if k==12 and g[26]>60:k=3 # tights that end above the knee are cycling shorts
 if k in(25,28) and g[17]>50 and B not in c:c=tuple(c)+(B,);st['short sleeves suit a beach']+=1
 # the slot is certain: a bottom's name on a top (or the reverse) is not
 top,low,full=g[5] in(1,2,3,14),g[5] in(4,5,6,11,15),g[5]==7
 if (top and not 20<=k<40) or (low and not 1<=k<20):
  st['kind against slot']+=1;why[i]=(f,g[5],k)
 return k,list(c)
R={i:base(i) for i in G if G[i][5]}
# what the game wears it with: only pieces that show (swim briefs are everyone's underwear)
U_=(1,2,3,7,12,13,14,16);L_=(4,5,6,7,11,12,13)
FA={}
def famof(i):
 if i not in FA:FA[i]=file2(i)[0]
 return FA[i]
use=collections.defaultdict(collections.Counter)
for o,x in mem.items():
 ids={i for i,_,_ in x};cl=[i for i in ids if i in R]
 top=any(G[i][5] in U_ for i in cl);low=any(G[i][5] in L_ for i in cl)
 a=set()
 for i in ids:
  f=famof(i)
  if i in R:
   k=R[i][0]
   if (k==20 and R[i][1][0]==B and not top) or (k==1 and R[i][1][0]==B and not low) or k in(2,46):a.add((B,i))
   if k in(21,24,26,3,49):a.add((X,i))
   if k==42 or k==33 or i in RICH:a.add((P,i))
   if G[i][5]==10 and R[i][1][0]==F:a.add((F,i))
  elif re.search('shoesflipflops',f):a.add((B,i))
  elif re.search('shoescourts',f):a.add((P,i))
  elif re.search('neckweartie|shoes(brogues|oxford|derby)',f):a.add((F,i))
 for i in cl:
  use[i]['n']+=1
  for c in {c for c,j in a if j!=i}:use[i][c]+=1
LINEN=tagset('linen')
for i,(k,c) in R.items():
 u=use[i];n=u['n']
 if i in RICH and k<60 and P not in c[:1]:c.insert(0,P);st['sequin or latex: party']+=1
 elif i in NIGHT and P not in c and k not in(1,20):c.append(P);st['satin/lace adds party']+=1
 if i in LINEN and B not in c and c[0]==T:c.append(B);st['linen adds beach']+=1
 if n>=2 and c[0] in(T,P,F,U):
  for x,t in((B,.34),(P,.5),(X,.5),(F,.5)):
   if x not in c and u[x]>=t*n:c.append(x);st['usage adds '+CN[x]]+=1
out=bytearray(old)
for o in range(0,len(old),32):
 i=struct.unpack_from('<I',old,o)[0]
 if i in R:
  k,c=R[i];out[o+7]=c[0];out[o+27]=k;struct.pack_into('<H',out,o+28,sum(1<<x for x in set(c)))
 else:out[o+7]=0;out[o+27]=0;struct.pack_into('<H',out,o+28,0)
open(r'ctx\garments.bin','wb').write(out)
print(st);print(len(R));print('main',collections.Counter(CN[c[0]] for k,c in R.values()));print('any',collections.Counter(CN[x] for k,c in R.values() for x in set(c)))
for s in(1,2):print(s,collections.Counter(KN[R[i][0]] for i in R if G[i][4]==s).most_common())
v=collections.Counter((re.split('_|#',f)[0],s,KN[k]) for f,s,k in why.values());print(len(why),v.most_common(40))
