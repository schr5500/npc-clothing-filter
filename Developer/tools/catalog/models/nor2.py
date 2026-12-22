exec(open(r"C:\NPC-Work\link2\base.py").read())
S=OUT+r'..\link2'+'\\';sol,un=pickle.load(open(S+'sol.pkl','rb'));H=pickle.load(open(OUT+r'..\story\hits_packs.pkl','rb'))
own=lambda s:next((q for h,c,t,q in s if q and q[0]),None)
Q=collections.defaultdict(set)
for r in recs.values():
 if r[3] and r[3][0] and r[3][2] in V:Q[r[3][0]]|=V[r[3][2]]
nor={i for i in P if not byi.get(i)};R={}
for o,h in H.items():
 if int(o,16)<0x11cc9c000:continue
 b=None
 for k,off,v in h:
  if k!='item' or v not in nor or v in R:continue
  if b is None:b=fetch(F,int(o,16))
  if off+88>len(b):continue
  w=struct.unpack_from('<22I',b,off)
  if w[1] in byi or w[1] in nor or w[1] in G:R[v]=(w[1],w[6],struct.unpack_from('<Q',b,off+16)[0],w)
print('variants',len(nor),'with a parent record',len(R),'parent in packs',sum(p[0] in byi for p in R.values()))
c=collections.Counter();new={};open_=collections.Counter()
for v,(par,cat,p16,w) in R.items():
 h=par;n=0
 while h not in byi and h in R and n<5:h=R[h][0];n+=1
 if h not in byi:c['parent unknown']+=1;continue
 q=own(chain(byi[h][0],h))
 if not q:c['parent has no model']+=1;continue
 f=V.get(q[2]) or Q.get(q[0])
 if f:c['SOLVED']+=1;new[v]=sorted(f)
 else:c['parent model is one of the unknown %s'%(q[0] in un)]+=1;open_[q[0]]+=1;new[v]=q[0]
print(c,len(open_));print(collections.Counter(p[2]!=0 for p in R.values()))
pickle.dump(new,open(S+'variants.pkl','wb'))
