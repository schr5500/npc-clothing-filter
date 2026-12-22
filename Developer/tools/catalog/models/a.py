import sys;sys.dont_write_bytecode=True;sys.path.insert(0,r"C:\NPC-Work\meshlink")
from common import *
import pickle,glob
recs=pickle.load(open(OUT+'models.pkl','rb'));da=pickle.load(open(OUT+'drall.pkl','rb'))
good=lambda v:(v>>32)>0xffff and (v&0xffffffff)>0xffff
fam=lambda n:re.sub(r'_(full|cull_\d\d|alt_\d\d|high|low|med|medium|vlow)$','',n)
V=collections.defaultdict(set);K=collections.Counter()
for off,(n,g,e,t,f) in da.items():
 for o,k,v in e:
  K['%08x'%k]+=1
  if good(v):V[v].add(fam(n))
used=collections.Counter()
for r in recs.values():
 if r[3]:used[r[3][2]]+=1
fams={fam(v[0]) for v in da.values()};linked={f for v in used if v in V for f in V[v]}
CL=re.compile(r'_(f|m)[a-z]\d_')
orph=[f for f in fams-linked if CL.search(f)]
print('drawable families',len(fams),'linked',len(linked),'orphans on a body',len(orph))
print(collections.Counter(re.sub(r'^(player_story000_0\d_|cs_[a-z]+_)','',f).split('_')[0] for f in orph).most_common(60))
print('entry keys',K.most_common(12));print('families with no entries',len({fam(v[0]) for v in da.values() if not v[2]}))
un=collections.Counter()
for (p,i),r in recs.items():
 if r[3] and good(r[3][2]) and r[3][2] not in V:un[r[3][2]]+=1
print('unmatched ids',len(un),'typ',collections.Counter(r[2] for r in recs.values() if r[3] and r[3][2] in un).most_common(5),'matched typ',collections.Counter(r[2] for r in recs.values() if r[3] and r[3][2] in V).most_common(5))
print(['%016x x%d'%(k,v) for k,v in un.most_common(12)])
j=0
for (p,i),r in recs.items():
 if r[3] and r[3][2] in un and j<6:print('un ','%08x'%i,'%08x'%r[1],r[2] and hex(r[2]),['%016x'%q for q in r[3]]);j+=1
j=0
for (p,i),r in recs.items():
 if r[3] and r[3][2] in V and j<6:print('ok ','%08x'%i,'%08x'%r[1],r[2] and hex(r[2]),['%016x'%q for q in r[3]],list(V[r[3][2]])[:2]);j+=1
H=pickle.load(open(OUT+r'..\story\brute_packs.pkl','rb'));print(len(H),H[:3],collections.Counter((h[3][:14],h[4][:16]) for h in H).most_common(6))
