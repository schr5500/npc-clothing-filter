# Model records inside the PSIN container: does an unknown field0 stand next to a real mesh id there?
exec(open(r"C:\NPC-Work\link2\base.py").read())
S=OUT+r'..\link2'+'\\';T=pickle.load(open(S+'want.pkl','rb'));H=pickle.load(open(S+'found.pkl','rb'));sol,un=pickle.load(open(S+'sol.pkl','rb'))
Q=collections.defaultdict(set)
for r in recs.values():
 if r[3] and r[3][0] and r[3][2] in V:Q[r[3][0]]|=V[r[3][2]]
pos=collections.defaultdict(collections.Counter);U=collections.defaultdict(set);cache={}
ctx=collections.Counter()
for o,t,off,v,c in H:
 if t=='30445250' or o=='0x113b56010':continue
 if o not in cache:cache[o]=fetch(F,int(o,16))
 b=cache[o]
 for d in range(-8,9):
  p=off+8*d
  if d and 0<=p<=len(b)-8:
   w=struct.unpack_from('<Q',b,p)[0]
   if w in V:pos[T[v]][d]+=1;U[v,d]|=V[w]
print({k:sorted(c.items()) for k,c in pos.items()})
good=tot=0;res={}
for (v,d),f in U.items():
 if d==2:
  if v in Q:tot+=1;good+=bool(f&Q[v])
  elif v in un:res[v]=sorted(f)
print('check on known',good,tot,'unknown solved',len(res),'items',sum(len(un[v]) for v in res))
for v,f in list(res.items())[:15]:print('%016x'%v,G[un[v][0]][:2],f[:2])
pickle.dump(res,open(S+'psrec.pkl','wb'))
