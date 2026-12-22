exec(open(r"C:\NPC-Work\link2\base.py").read())
ZERO=0
def own(s):
 """The item's own model record: the nearest one up the chain that is filled in."""
 return next((q for h,c,t,q in s if q and q[0]),None)
Q=collections.defaultdict(lambda:collections.defaultdict(set))   # field0 -> mesh id -> families
for (p,i),r in recs.items():
 q=r[3]
 if q and q[0] and q[2] in V:Q[q[0]][q[2]]|=V[q[2]]
base=lambda f:re.sub(r'_[a-z]{2}\d_','_XX_',re.sub(r'^(?:[A-Z0-9]+(?=[a-z]))','',f))
# leave-one-mesh-out check on garments whose model is known
chk=collections.Counter();bad=[]
for i in G:
 if G[i][2]&32 or not byi.get(i):continue
 q=own(chain(byi[i][0],i))
 if not q or q[2] not in V:continue
 oth=[f for m,f in Q[q[0]].items() if m!=q[2]]
 if not oth:chk['only this mesh id uses it']+=1;continue
 al=set().union(*oth);chk['same family' if al&V[q[2]] else 'different family']+=1
 if not al&V[q[2]]:bad.append((sorted(V[q[2]])[:1],sorted(al)[:2]))
print(chk,bad[:5])
res=collections.Counter();sol={};un=collections.defaultdict(list)
for i in P:
 if not byi.get(i):res['no record']+=1;continue
 q=own(chain(byi[i][0],i))
 if not q:res['empty']+=1;continue
 if q[2] in V:res['own mesh']+=1;sol[i]=sorted(V[q[2]]);continue
 if q[0] in Q:res['SOLVED by field0']+=1;sol[i]=sorted(set().union(*Q[q[0]].values()));continue
 res['unknown field0']+=1;un[q[0]].append(i)
print(res,'unknown values',len(un));pickle.dump((sol,dict(un)),open(OUT+r'..\link2\sol.pkl','wb'))
print(collections.Counter(re.search(r'_([a-z]{2}\d)_',f[0])[1] if re.search(r'_([a-z]{2}\d)_',f[0]) else '?' for f in sol.values()))
con=sqlite3.connect('file:'+M.replace('\\','/')+'/Research164/garments.sqlite?mode=ro',uri=True)
C={int(r['item'],16):r for r in csv.DictReader(open(M+r'\Catalog\catalog-v1.csv',encoding='utf-8'))}
ok=collections.Counter();mm=[]
for i,f in sol.items():
 if i in C:
  k=C[i]['kind'];n=base(f[0]);ok[k in n or n.split('_')[0][:4] in k or k[:4] in n]+=1
  if not(k in n or n.split('_')[0][:4] in k or k[:4] in n):mm.append((k,C[i]['label'],f[0]))
print('kind agrees',ok,collections.Counter((a,re.sub(r'^(player_story000_0\d_|cs_[a-z_]+?_)','',c).split('_')[0]) for a,b,c in mm).most_common(14))
for z,l in sorted(un.items(),key=lambda x:-len(x[1]))[:40]:
 q=own(chain(byi[l[0]][0],l[0]));print('%016x'%z,len(l),'%016x'%q[1],'%016x'%q[2],{(C[i]['kind'],C[i]['label'][:24]) for i in l if i in C} and list({(C[i]['kind'],C[i]['label'][:24]) for i in l if i in C})[:2],G[l[0]][:4])
