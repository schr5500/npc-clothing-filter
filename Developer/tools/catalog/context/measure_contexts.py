"""How well replacements keep the setting and sort, and how varied they are: measure.py OUTDIR..."""
import sys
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
g=open('ctx/garments.bin','rb').read();G={struct.unpack_from('<I',g,o)[0]:g[o:o+32] for o in range(0,len(g),32)}
ctxs=lambda i:G[i][28]|G[i][29]<<8
side=lambda s:'U' if s in(1,2,3,8,14) else 'L' if s in(4,5,6,9,11,15) else 'F'
OK=lambda s:s not in(0,10,18)
APART=1<<5|1<<7|1<<8|1<<9
for d in sys.argv[1:]:
 for K in __import__('os').environ.get('MK','3070ef,3010ea,7fffff').split(','):
  tot=collections.Counter();by=collections.defaultdict(collections.Counter);kk=collections.defaultdict(collections.Counter);dis=collections.defaultdict(collections.Counter);lost=collections.Counter()
  for l in open(d+'/all.txt'):
   o,ma,v,gone,new=l.split()
   if ma!=K or v!='R' or new=='-':continue
   gi=[int(x,16) for x in gone.split(',')] if gone!='-' else [];ids=[i for i,_,_ in mem[int(o,16)]];ni=[int(x,16) for x in new.split(',')]
   for i in ni:
    if i not in G or not OK(G[i][5]):continue
    s=side(G[i][5]);q=[j for j in gi if j in G and OK(G[j][5]) and (side(G[j][5])in(s,'F') or s=='F')]
    q=[j for j in q if G[j][5] not in(8,9,14,15)] or q
    if not q:q=[j for j in ids if j in G and OK(G[j][5]) and (side(G[j][5])in(s,'F') or s=='F')]
    if not q:tot['was bare']+=1;continue
    j=max(q,key=lambda j:sum(G[j][16:27]));a=G[j][7];c=ctxs(i)
    r='kept' if c>>a&1 else 'shares' if c&ctxs(j)&~APART else 'LOST'
    tot[r]+=1;tot['pieces']+=1
    if r=='LOST':lost[CN[a],KN[G[j][27]],CN[G[i][7]],KN[G[i][27]]]+=1
    by[CN[a]][r]+=1;kk[G[j][4],KN[G[j][27]],s][KN[G[i][27]]]+=1;dis[G[j][4],KN[G[j][27]],s][i]+=1
  n=tot['pieces'];print('==',d,K,n,{k:round(100*v/n,1) for k,v in tot.items() if k not in('pieces','was bare')})
  print('  by setting kept%',{k:(sum(v.values()),round(100*v['kept']/sum(v.values()))) for k,v in by.items()});print('  lost',lost.most_common(6))
  if 'DET' in __import__('os').environ:
   for k in sorted(kk,key=lambda k:-sum(kk[k].values()))[:34]:
    m=sum(kk[k].values());print('   ',*k,m,'| pieces used',len(dis[k]),'top share %d%%'%(100*dis[k].most_common(1)[0][1]/m),'|',', '.join('%s %d%%'%(a,100*b/m) for a,b in kk[k].most_common(5)))
