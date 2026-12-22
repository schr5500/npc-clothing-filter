exec(open(r"C:\NPC-Work\link2\base.py").read())
# field0 -> families, over every record of the game that is linked by its own mesh id
Q=collections.defaultdict(collections.Counter)
for (p,i),r in recs.items():
 q=r[3]
 if q and q[2] in V and q[0]:
  Q[q[0]][tuple(sorted(V[q[2]]))]+=1
def flat(c):
 s=set.intersection(*map(set,c)) if c else set()
 return s
multi={k:c for k,c in Q.items() if not flat(c)}
print('field0 values',len(Q),'without one common family',len(multi));
for k,c in list(multi.items())[:6]:print('%016x'%k,sum(c.values()),[x[:2] for x,_ in c.most_common(4)])
res=collections.Counter();left=collections.Counter();un=collections.defaultdict(list);sol={}
for i in P:
 ps=byi.get(i,[])
 if not ps:res['no record']+=1;continue
 s=chain(ps[0],i);qs=[q for h,c,t,q in s if q and q[0]]
 if not qs:res['no field0']+=1;continue
 if any(q[2] in V for q in qs):res['already linked']+=1;continue
 z=next((q[0] for q in qs if q[0] in Q),None)
 if z:res['SOLVED by field0']+=1;sol[i]=(z,sorted(flat(Q[z]))[:3])
 else:res['field0 unknown']+=1;left[qs[0][0]]+=1;un[qs[0][0]].append(i)
print(res);print('unknown field0 values',len(left),left.most_common(8))
for i,(z,f) in list(sol.items())[:12]:print('%08x'%i,G[i][:4],f)
pickle.dump((dict(sol),dict(un),{k:sorted(flat(c)) for k,c in Q.items()}),open(OUT+r'..\link2\sol.pkl','wb'))
pcs={int(x['item'],16):x for x in rows('pieces')}
for z,l in list(sorted(un.items(),key=lambda x:-len(x[1])))[:14]:print('%016x'%z,len(l),[(pcs[i]['name'],pcs[i]['slot']) if i in pcs else '%08x'%i for i in l[:3]],G[l[0]][:4])
