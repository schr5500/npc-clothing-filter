# Every outfit of the game through the same rule as the mod: who is still judged bare, and is there any clothing the tables miss on them?
import struct,pickle,collections,re,numpy as np,json
S=r"C:\NPC-Work";D=r'C:/NPC-Work/Research175/source/src/'
TAG,mem=pickle.load(open(S+r'\suits\db.pkl','rb'));L=pickle.load(open(S+r'\meshlink\all-items-link.pkl','rb'))
g=open(D+'garments.bin','rb').read();G={struct.unpack_from('<I',g,o)[0]:g[o:o+32] for o in range(0,len(g),32)}
m=open(D+'masks.bin','rb').read();n,st=struct.unpack_from('<II',m,0);NB=(st-4)*8
MK=[np.unpackbits(np.frombuffer(m[8+i*st+4:8+(i+1)*st],np.uint8)).astype(bool) for i in range(n)]
r=open(D+'regions.bin','rb').read();rn,rs=struct.unpack_from('<II',r,0)
R={(s,k):np.unpackbits(np.frombuffer(r[8+((s-1)*rn+k)*rs+4:8+((s-1)*rn+k+1)*rs],np.uint8)).astype(bool) for s in(1,2) for k in range(rn)};T={(s,k):r[8+((s-1)*rn+k)*rs]/100 for s in(1,2) for k in range(rn)}
an=open(D+'anatomy.bin','rb').read();a=[struct.unpack_from('<I',an,i)[0] for i in range(0,len(an),4)];z=a.index(0);W,M=set(a[:z]),set(a[z+1:])
child={x[0] for x in struct.iter_unpack('<I',open(D+'child.bin','rb').read())}
fam=lambda i:re.sub(r'^(player_story000_0\d_|cs_[a-z]+_)','',(L.get(i,(0,['?']))[1] or ['?'])[0]).split('_')[0]
c=collections.Counter();left=collections.Counter();ex={}
for o,x in mem.items():
 ids={i for i,_,_ in x}
 if ids&child:c['child']+=1;continue
 f,q=len(ids&W),len(ids&M)
 if f+q<7 or f==q:c['not a whole body']+=1;continue
 s=1 if f>q else 2;cv=np.zeros(NB,bool)
 for i in ids:
  w=G.get(i)
  if w and w[4]==s and (k:=struct.unpack_from('<H',w,8)[0])!=0xffff:cv|=MK[k]
 sh=[1-cv[R[s,k]].mean()>T[s,k] for k in range(11)]
 bare=sh[8] and (sh[7] or sh[9])
 c[('F' if s==1 else 'M')+(' bare below' if bare else ' covered below')]+=1
 if bare:
  for i in ids:
   if i not in G or G[i][6]&32 or struct.unpack_from('<H',G[i],8)[0]==0xffff:
    k=(fam(i),G[i][5] if i in G else None);left[k]+=1;ex.setdefault(k,'%08x/%08x'%(o,i))
print(dict(c))
body=re.compile(r'^(head|hand|feet|hair|brows|teeth|shoes|boots|piercing|earring|necklace|bracelet|watch|rings|shades|specs|hat|fingernails|toenails|goggles|masks|wrap|bandana|gloves|crm|crb|helmet|anklet|browsflat|sc$|headphones|tagname|bodygenitals)')
for k,v in left.most_common():
 if not body.match(k[0]) and k[0]!='?':print(k,v,ex[k])
u=[(k,v) for k,v in left.items() if k[0]=='?'];print('no model',u)
print('---- clothing categories with a piece the tables miss, on bare outfits')
j=json.load(open('C:/NPC-Work/Research164/tag_names.json'));nm=lambda v:j.get(str(v),'%08x'%v)
CC={0x1d4c528a:'pants',0x917311a8:'shorts',0xa0e3ab7f:'skirts',0xe067789f:'dress',0xac82ad6b:'suit',0x1fa32872:'swimsuit',0x4e347dc1:'base bottoms',0x768bc00a:'briefs',0x93d8d754:'towel',0xb26e035d:'teddy',0xe06d30ce:'coat',0xb82d0dba:'jacket',0x596dbab8:'costume',0x908852af:'bodysuit'}
cc=collections.Counter();slots=collections.Counter();low=[]
for o,x in mem.items():
 ids={i for i,_,_ in x}
 if ids&child:continue
 f,q=len(ids&W),len(ids&M)
 if f+q<7 or f==q:continue
 s=1 if f>q else 2;cv=np.zeros(NB,bool)
 for i in ids:
  w=G.get(i)
  if w and w[4]==s and (k:=struct.unpack_from('<H',w,8)[0])!=0xffff:cv|=MK[k]
 if not((1-cv[R[s,8]].mean()>T[s,8]) and (1-cv[R[s,7]].mean()>T[s,7] or 1-cv[R[s,9]].mean()>T[s,9])):continue
 kinds=tuple(sorted({CC[k]+('' if i in G and G[i][4]==s else '!wrong sex' if i in G else '!missing') for i,_,k in x if k in CC}));slots['FM'[s-1],kinds]+=1
 if any('!' in k for k in kinds):low.append(('%08x'%o,'FM'[s-1],[('%08x'%i,CC[k],fam(i),tuple(G[i][4:7]) if i in G else None,sorted({nm(b) for a_,b in TAG.get(i,()) if nm(a_)=='pedtype'})) for i,_,k in x if k in CC]))
for k,v in slots.most_common(30):print(k,v)
for l in low[:14]:print(l)
