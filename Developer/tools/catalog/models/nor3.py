exec(open(r"C:\NPC-Work\link2\base.py").read())
S=OUT+r'..\link2'+'\\';M_,no=pickle.load(open(S+'final.pkl','rb'));H=pickle.load(open(OUT+r'..\story\hits_packs.pkl','rb'));T=pickle.load(open(S+'want.pkl','rb'))
TAG,mem=pickle.load(open(OUT+r'..\suits\db.pkl','rb'));use=collections.Counter(i for x in mem.values() for i in {k for k,_,_ in x})
left=[i for i in P if i not in M_];nr=[i for i in left if not byi.get(i)];b=open(OUT+r'..\suits\out\child.bin','rb').read();child={x[0] for x in struct.iter_unpack('<I',b)}
print('left',len(left),'no record',len(nr),'used in outfits',sum(use[i]>0 for i in left),'child',sum(i in child for i in left),collections.Counter(G[i][:2] for i in nr).most_common(12))
R=collections.defaultdict(list);want=set(nr);c=collections.Counter();buf={}
for o,h in H.items():
 for k,off,v in h:
  if k=='item' and v in want:R[v].append((o,off))
fam=lambda i:M_[i][0] if i in M_ else None
allm=set(byi)|set(G)
sib=collections.defaultdict(set)
for v in nr:
 for o,off in R.get(v,[])[:12]:
  b=buf.get(o) or buf.setdefault(o,fetch(F,int(o,16)))
  if int(o,16)>=0x11cc9c000 and off+88<=len(b):
   w=struct.unpack_from('<22I',b,off);sib[v].add((w[1],w[6]))
 c[len(sib[v])]+=1
par=collections.Counter();
for v in nr:
 for p,cat in sib[v]:
  par['parent itself estimated' if p in P else 'parent known garment' if p in G else 'parent in packs' if p in byi else 'parent unknown item']+=1
print(c,par)
for v in nr[:12]:print('%08x'%v,G[v][:2],[('%08x'%p,'%08x'%c) for p,c in list(sib[v])[:4]],len(R.get(v,())),[o for o,_ in R.get(v,())][:3])
pickle.dump((nr,dict(sib)),open(S+'nor3.pkl','wb'))
