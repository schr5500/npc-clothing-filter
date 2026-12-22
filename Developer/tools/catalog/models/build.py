"""Replaces the estimates in garments.bin with measurements of the garments' own models (link: final2.pkl, measurements: all_meas.pkl)."""
import pickle,struct,re,collections,numpy as np,sys,csv
S=r"C:\NPC-Work";B=S+r'\link2\before';O=S+r'\link2\out'
M_,_=pickle.load(open(S+r'\link2\final2.pkl','rb'));A=pickle.load(open(S+r'\link2\all_meas.pkl','rb'));C1=pickle.load(open(S+r'\geo\classified.pkl','rb'))
TAG,mem=pickle.load(open(S+r'\suits\db.pkl','rb'));use=collections.Counter(i for x in mem.values() for i in {k for k,_,_ in x})
child={x[0] for x in struct.iter_unpack('<I',open(O+r'\child.bin','rb').read())}
SHEER,OPEN,PROXY=2,4,32
g=open(B+r'\garments.bin','rb').read();G={struct.unpack_from('<I',g,o)[0]:bytearray(g[o:o+32]) for o in range(0,len(g),32)}
m=open(B+r'\masks.bin','rb').read();n,st=struct.unpack_from('<II',m,0);masks=[m[8+i*st:8+(i+1)*st] for i in range(n)];MI={x:i for i,x in enumerate(masks)};NB=(st-4)*8
r=open(r'C:/NPC-Work/source/src/regions.bin','rb').read();rn,rs=struct.unpack_from('<II',r,0)
R={(s,k):(r[8+((s-1)*rn+k)*rs]/100,r[9+((s-1)*rn+k)*rs],np.unpackbits(np.frombuffer(r[12+((s-1)*rn+k)*rs:8+((s-1)*rn+k+1)*rs],np.uint8)).astype(bool)) for s in(1,2) for k in range(rn)}
UP,LO,ALL,NO=range(0,7),range(7,11),range(11),range(0)
def scope(sl,f):
 if sl==0:return NO if 'towelneck' in f or 'tail' in f else LO if re.search('armorleg|apronwaist',f) else ALL if 'apron' in f else UP
 return UP if sl in(1,2,3,8,10,14,18) else LO if sl in(4,5,6,9,11,15,17) else ALL
def bits(c,s,sc):
 b=0
 for k in sc:
  t,bit,p=R[s,k]
  if bit<32 and p.any() and 1-c[p].mean()>t:b|=1<<bit
 return b
def add(c,s):
 x=bytes([s,0,0,0])+np.packbits(c).tobytes()
 if x not in MI:MI[x]=len(masks);masks.append(x)
 return MI[x]
def cov(f,s):
 o=A.get(f) or C1.get(f)
 if not o or o['sex']!=' fm'[s]:return None
 x=np.unpackbits(o['cov']).astype(bool)[:NB];return np.pad(x,(0,NB-len(x)))
G0={i:bytes(w) for i,w in G.items()}
TYPE=[('swimsuit',12,1,8),('basetops',14,5,0),('basebottoms',15,5,0),('fullbody(romper|bodysuit|scuba)',13,5,0),('fullbody(boiler|over)',13,9,0),('lingeriebodysuit',16,3,8),('towelshower',17,4,0)]
MORE=[('undies',(4,5),9,2,8),('shirtcasual',(8,),1,6,0),('dresshospital',(1,),7,6,0)]
word_=lambda f:re.sub(r'^(player_story000_0\d_|cs_[a-z_]+?_(?=[a-z]+_[fm][a-z]\d))','',f).split('_')[0]
AL=pickle.load(open(S+r'\meshlink\all-items-link.pkl','rb'));NEAR=collections.defaultdict(collections.Counter)
for i,w in G.items():
 if not w[6]&PROXY and i in AL and AL[i][1]:NEAR[w[4],w[5],word_(AL[i][1][0])][w[7],w[27]]+=1
bad=[];st_=collections.Counter();ch=[];log=[]
for i,(fs,how) in M_.items():
 w=G[i];s,sl,fl=w[4],w[5],w[6]
 if i in child:st_['child']+=1;continue
 if fl&SHEER:st_['sheer, unchanged']+=1;continue
 fs=[f for f in fs if not re.search('_[fm][kic]1_',f)];cs=[(f,cov(f,s)) for f in fs];cs=[(f,c) for f,c in cs if c is not None]
 if not cs or len(cs)<len(fs) and how=='same name':st_['file not measurable']+=1;bad.append((i,s,sl,fl,M_[i],use[i]));continue
 # The model says what the piece is; the old slot came from a label.
 for rx,n_,mc,u in TYPE:
  if how=='exact' and re.search(r'(^|_|[A-Z])'+rx,cs[0][0]) and sl!=n_ and sl:st_['slot %d->%d'%(sl,n_)]+=1;w[5]=sl=n_;w[7]=mc;w[6]=w[6]&~8|u
 for rx,frm,n_,mc,u in MORE:
  if how=='exact' and re.search(r'(^|_)'+rx,cs[0][0]) and sl in frm:st_['slot %d->%d'%(sl,n_)]+=1;w[5]=sl=n_;w[7]=mc;w[6]=w[6]&~8|u
 if 'towelneck' in cs[0][0]:w[5]=sl=0   # hangs on the shoulders, it dresses nothing
 if sl!=G0[i][5]:   # category and kind as its measured neighbours of the same file type have
  k=NEAR.get((s,sl,word_(cs[0][0])))
  if k:w[7],w[27]=k.most_common(1)[0][0]
  else:w[27]=0
 sc=NO if sl==0 else scope(sl,cs[0][0]);each={bits(c,s,sc) for _,c in cs};c=np.logical_and.reduce([c for _,c in cs]);b=bits(c,s,sc)
 old=struct.unpack_from('<I',w,12)[0];oq=struct.unpack_from('<H',w,8)[0]
 if how=='same name' and len(each)>1 and len(cs)>4:st_['too many candidates, estimate kept']+=1;continue
 sure=how=='exact' or each=={b}
 st_['measured' if sure else 'narrowed estimate']+=1
 if sure:w[6]&=~PROXY
 opn=[bool(re.search(r'_o(_|$)',f)) for f,_ in cs]
 if sl in(1,10,18) and how=='exact':w[6]=w[6]&~OPEN|(OPEN if any(opn) else 0)
 if sl==0:b=0
 exp=[int(100*(1-c[R[s,k][2]].mean())) if R[s,k][2].any() else 0 for k in range(11)]
 struct.pack_into('<HHI11B',w,8,add(c,s),0,b,*exp)
 log.append((i,s,sl,old,b,how,[f for f,_ in cs]))
pickle.dump(log,open(S+r'\link2\log.pkl','wb'))
d=collections.Counter('same' if o==b else 'was too lenient' if o&~b==0 else 'was too strict' if b&~o==0 else 'both' for _,_,_,o,b,_,_ in log);print(dict(st_));[print('   %08x'%x[0],*x[1:]) for x in bad];print('against the old estimate',dict(d),'| in outfits',collections.Counter('same' if o==b else 'changed' for i,_,_,o,b,_,_ in log if use[i]))
px=[i for i,w in G.items() if w[6]&PROXY];print('estimates left',len(px),'used in outfits',sum(use[i]>0 for i in px),'sheer',sum(bool(G[i][6]&SHEER) for i in px),'by slot',collections.Counter(G[i][5] for i in px if use[i]))
# outfits
e=open(B+r'\exposure.bin','rb').read();E={a:b for a,b in struct.iter_unpack('<II',e)}
TB=G
def cover(i,s):
 w=TB[i]
 if w[4]!=s:return None
 q=struct.unpack_from('<H',w,8)[0];return None if q==0xffff else np.unpackbits(np.frombuffer(masks[q][4:],np.uint8)).astype(bool)[:NB]
half=lambda sl:set(UP) if sl in(1,2,3,8,10,14) else set(LO) if sl in(4,5,6,9,11,15) else set(ALL) if sl in(7,12,13,16,17) else set()
done={x[0] for x in log};sc_=collections.Counter()
def evalset(x):
 ids={i for i,_,_ in x};q=collections.Counter(G[i][4] for i in ids if i in G and G[i][4])
 if not q:return None
 s=q.most_common(1)[0][0];c=np.zeros(NB,bool);sc=set(ALL) if s==2 else set()
 for i in ids:
  if i in G and (v:=cover(i,s)) is not None:c|=v;sc|=half(G[i][5])
 b=bits(c,s,sc);IB=1<<(6 if s==1 else 12)
 if b&IB and not b&((1<<3|1<<5) if s==1 else (1<<10|1<<11)):b&=~IB
 return b
# The stored outfit bits come from an older, stricter rule. Only what the new measurements change is applied to them.
for o,x in mem.items():
 ids={i for i,_,_ in x}
 if o not in E or ids&child or not ids&done:continue
 TB=G0;p=evalset(x);TB=G;b=evalset(x)
 if p is None or b is None:continue
 e2=(E[o]|b&~p)&~(p&~b);sc_['outfits']+=1;sc_['same' if e2==E[o] else 'shows less' if e2&~E[o]==0 else 'shows more' if E[o]&~e2==0 else 'both']+=1;E[o]=e2
print('outfits with a newly measured piece',dict(sc_),'masks',n,'->',len(masks))
open(O+r'\garments.bin','wb').write(b''.join(bytes(G[k]) for k in sorted(G)))
open(O+r'\masks.bin','wb').write(struct.pack('<II',len(masks),st)+b''.join(masks))
open(O+r'\exposure.bin','wb').write(b''.join(struct.pack('<II',k,E[k]) for k in sorted(E)))
