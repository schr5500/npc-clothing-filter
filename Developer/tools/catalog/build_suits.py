"""Adds the garment kinds the first catalog left out (it only took ten kinds): boilersuits, overalls,
flight and diving suits, rompers, one-piece swimsuits, base layers, lingerie bodies, towels, vests,
body armour, aprons, work coats, corsets. Measured like every other garment (measure_suits.py).
Also lists the items made for child and infant bodies (child.bin): their wearers are never changed.
Usage: build_suits.py BEFORE OUT   (BEFORE: garments.bin masks.bin exposure.bin; reads the prepared pickles)"""
import sys,pickle,struct,re,json,collections,numpy as np
A=r'C:/NPC-Work';S=r"C:\NPC-Work"
B,O=sys.argv[1:3]
TAG,mem=pickle.load(open(S+r'\suits\db.pkl','rb'));L=pickle.load(open(S+r'\meshlink\all-items-link.pkl','rb'))
CL=pickle.load(open(S+r'\suits\classified_suits.pkl','rb'));strict,_=pickle.load(open(S+r'\suits\kids.pkl','rb'))
j=json.load(open(A+'/Research164/tag_names.json'));nm=lambda v:j.get(str(v),'%08x'%v)
PT=next(int(k) for k,v in j.items() if v=='pedtype');ST=next(int(k) for k,v in j.items() if v=='style');MAT=0xc38b05c5
KNOWN,SHEER,OPEN,UNDER,JACKET,PROXY=1,2,4,8,16,32
REG=['nipples','elbow','shoulders','chest_line','breasts','stomach','back','buttocks','intimate','thighs','knees']
g=open(B+'/garments.bin','rb').read();G={struct.unpack_from('<I',g,o)[0]:bytearray(g[o:o+32]) for o in range(0,len(g),32)};base=set(G)
m=open(B+'/masks.bin','rb').read();n,stride=struct.unpack_from('<II',m,0);masks=[m[8+i*stride:8+(i+1)*stride] for i in range(n)];MI={x:i for i,x in enumerate(masks)}
r=open(A+'/Research175/source/src/regions.bin','rb').read();rn,rs=struct.unpack_from('<II',r,0);R={}
for s in (1,2):
 for k in range(rn):
  a=8+((s-1)*rn+k)*rs;R[s,k]=(r[a]/100,r[a+1],np.unpackbits(np.frombuffer(r[a+4:a+rs],np.uint8)).astype(bool))
def bits(c,s,scope):
 b=0
 for k in scope:
  t,bit,p=R[s,k]
  if bit<32 and p.any() and 1-c[p].mean()>t:b|=1<<bit
 return b
UP,LO=range(0,7),range(7,11);ALL=range(11)
def add(c,s):
 x=bytes([s,0,0,0])+np.packbits(c).tobytes()
 if x not in MI:MI[x]=len(masks);masks.append(x)
 return MI[x]
NB=(stride-4)*8
P=open(A+'/Research175/source/src/parts.bin','rb').read();PART={struct.unpack_from('<I',P,o)[0]:P[o+8] for o in range(0,len(P),9)}
# category -> slot, mod category (swim 1, lingerie 3, sport 5, casual 6, work 9, outer 10, costume 11), what it dresses
CAT={0xac82ad6b:(13,9,ALL),0x908852af:(13,6,ALL),0x1fa32872:(12,1,ALL),0xb26e035d:(16,3,ALL),0x93d8d754:(17,4,LO),0x34596ce1:(14,5,UP),0x4e347dc1:(15,5,LO),
 0xac641c9a:(18,10,UP),0x485ee834:(10,7,UP),0xf8bb65be:(0,9,UP),0x76f0e272:(0,9,LO),0xe06d30ce:(0,10,ALL),0x96b79275:(0,3,UP),0x596dbab8:(7,11,ALL)}
def ped(i):return {nm(b) for a,b in TAG.get(i,()) if a==PT}
MALE,FEM={'male','male_xxl','ec8426cf'},{'female','female_xxl','581034ce'};CHILD={'63c8ca33','df3d37b1'}
child={i for i in TAG if ped(i) and ped(i)<=CHILD}|strict
def style(i):return tuple(sorted(nm(b) for a,b in TAG.get(i,()) if a==ST))
def mats(i):return {nm(b) for a,b in TAG.get(i,()) if a==MAT}
rows={};todo=[];stat=collections.Counter()
for i,(cat,fs) in L.items():
 if cat not in CAT or i in base or i in child:continue
 p=ped(i)
 if 'animal' in p and not p&(MALE|FEM) or any(f.startswith(('crm','crb','crf','crr','cra','crc')) for f in fs):stat['animal']+=1;continue
 sx={2} if p&MALE and not p&FEM else {1} if p&FEM and not p&MALE else set()
 use=[f for f in fs if f in CL]
 if not sx and use:sx={1 if CL[f]['sex']=='f' else 2 for f in use}
 if len(sx)!=1:stat['no sex']+=1;continue
 s=sx.pop();slot,mc,scope=CAT[cat];slot=PART.get(i) or slot
 first=fs[0] if fs else ''
 if cat==0x93d8d754 and 'towelneck' in first:slot,scope=0,range(0)
 if slot==13 and re.search('romper|sport|scuba|bodysuit',first):mc=5
 sheer=bool(mats(i)&{'lace','fishnet','crochet','mesh','sheer'}) or any('stockings' in f for f in fs)
 ok=[f for f in use if CL[f]['how']=='id' and CL[f]['score']<0.05 and CL[f]['sex']==' fm'[s]]
 row=dict(s=s,slot=slot,mc=mc,scope=scope,cat=cat,fl=KNOWN,style=style(i),fams=fs[:3])
 if slot in(12,16) and not(s==2):row['fl']|=UNDER
 if slot==10:row['fl']|=JACKET
 if any('_o' in f[-5:] or '_o_' in f for f in fs):row['fl']|=OPEN
 if sheer:row.update(c=np.zeros(NB,bool),fl=row['fl']|SHEER,src='sheer')
 elif ok:
  c=np.ones(NB,bool)
  for f in ok:
   x=np.unpackbits(CL[f]['cov']).astype(bool);c&=np.pad(x,(0,NB-len(x)))
  row.update(c=c,src='measured')
 else:todo.append((i,row));continue
 rows[i]=row
for i,row in todo:
 pool=[x for x in rows.values() if x['src']=='measured' and x['cat']==row['cat'] and x['s']==row['s'] and x['slot']==row['slot']]
 same=[x for x in pool if row['style'] and x['style']==row['style']]
 loose=[x for x in pool if set(row['style'])&set(x['style'])]
 pick,src=(same,'style') if same else (loose,'style~') if loose else (pool,'kind') if len(pool)>=3 else (None,'nothing')
 c=np.logical_and.reduce([x['c'] for x in pick]) if pick else np.zeros(NB,bool)
 row.update(c=c,src=src,fl=row['fl']|PROXY);rows[i]=row
for i,w in rows.items():
 c,s=w['c'],w['s'];b=bits(c,s,w['scope'])
 exp=[int(100*(1-c[R[s,k][2]].mean())) if R[s,k][2].any() else 0 for k in range(11)]
 G[i]=bytearray(struct.pack('<IBBBBHHI11BB',i,s,w['slot'],w['fl'],w['mc'],add(c,s),0,b,*exp,0)+b'\0'*4)
 stat[w['src']]+=1;w['bits']=b
print('added',len(rows),dict(stat),'masks',n,'->',len(masks),'child items',len(child))
use=collections.Counter(i for x in mem.values() for i in {k for k,_,_ in x})
for sl in (12,13,14,15,16,17,18,0,7,10):
 l=[(i,w) for i,w in rows.items() if w['slot']==sl];print(' slot',sl,len(l),{k:(n_,sum(use[i] for i,w in l if w['src']==k)) for k,n_ in collections.Counter(w['src'] for _,w in l).items()})
left=[i for i,s in PART.items() if s>=12 and i not in G and i not in child];print('still missing slot 12+',len(left),'uses',sum(use[i] for i in left),collections.Counter(PART[i] for i in left),['%08x'%i for i in left if use[i]][:12])
# sets: what they show, for those that hold a newly known piece
def cover(i,s):
 w=G[i]
 if w[4]!=s:return None
 q=struct.unpack_from('<H',w,8)[0]
 return None if q==0xffff else np.unpackbits(np.frombuffer(masks[q][4:],np.uint8)).astype(bool)
e=open(B+'/exposure.bin','rb').read();E={struct.unpack_from('<I',e,o)[0]:struct.unpack_from('<I',e,o+4)[0] for o in range(0,len(e),8)}
def half(sl):return set(UP) if sl in(1,2,3,8,10,14) else set(LO) if sl in(4,5,6,9,11,15) else set(ALL) if sl in(7,12,13,16,17) else set()
ch=collections.Counter();changed=[]
for o,x in mem.items():
 ids={i for i,_,_ in x}
 if o not in E:continue
 if ids&child:
  if E[o]:ch['child cleared']+=1;E[o]=0
  continue
 if not ids&rows.keys():continue
 sc=collections.Counter(G[i][4] for i in ids if i in G and G[i][4]);s=sc.most_common(1)[0][0];c=np.zeros(NB,bool);scope=set(ALL) if s==2 else set()
 for i in ids:
  if i in G and (v:=cover(i,s)) is not None:c|=v;scope|=half(G[i][5])
 b=bits(c,s,scope)
 # The intimate seam rule of the game-time check.
 IB=1<<(6 if s==1 else 12)
 if b&IB and not b&((1<<3|1<<5) if s==1 else (1<<10|1<<11)):b&=~IB
 ch['sets']+=1;ch['same' if b==E[o] else 'fewer' if b&~E[o]==0 else 'other']+=1
 if b!=E[o]:changed.append((o,E[o],b));E[o]=b
print('sets',dict(ch))
open(O+'/garments.bin','wb').write(b''.join(bytes(G[k]) for k in sorted(G)))
open(O+'/masks.bin','wb').write(struct.pack('<II',len(masks),stride)+b''.join(masks))
open(O+'/exposure.bin','wb').write(b''.join(struct.pack('<II',k,E[k]) for k in sorted(E)))
open(O+'/child.bin','wb').write(b''.join(struct.pack('<I',i) for i in sorted(child)))
import csv
with open(O+'/suits.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['item','sex','slot','source','bits','flags','style','models'])
 for i,x in sorted(rows.items()):w.writerow(['%08x'%i,'FM'[x['s']-1],x['slot'],x['src'],'%06x'%x['bits'],x['fl'],' '.join(x['style']),' | '.join(x['fams'])])
kid_sets=[o for o,x in mem.items() if {i for i,_,_ in x}&child];print('child sets',len(kid_sets),'without a child-tagged piece',sum(not any(ped(i)<=CHILD and ped(i) for i,_,_ in mem[o]) for o in kid_sets))
for s_,name in ((0x0ca4a8e7,'police flight suit'),(0xc948b95a,'overalls+tee'),(0xabdcf55c,'boilersuit'),(0xb3126b4c,'Jason 1'),(0xf658f1d8,'Jason 2')):
 it=[('%08x'%i,rows[i]['slot'],rows[i]['src'],rows[i]['fams'][:1]) for i,_,_ in mem[s_] if i in rows];print(name,'%06x'%E.get(s_,0),it)
