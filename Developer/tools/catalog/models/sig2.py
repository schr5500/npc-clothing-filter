src=open(r"C:\NPC-Work\link2\sig.py").read().split("# known pairs:")[0];exec(src)
CATW=dict(pants=['pants','basebottoms'],shorts=['shorts'],skirts=['skirt'],undies=['undies'],bras=['bra'],shirts=['shirt'],tshirts=['tshirt'],tanktops=['tanktop'],jackets=['jacket'],hoodies=['hoodie'],dress=['dress'],swimsuit=['swimsuit'],vests=['vest'],coats=['coat'],sweatshirts=['sweatshirt'],sweaters=['sweater'],fullbody=['fullbody'],aprons=['apron'],costumes=['costume'],towels=['towel'],basetops=['basetops'],basebottoms=['basebottoms'])
H_=lambda q:set(FP[q].get(0xe3da9c8b,()))
kp=[(q,next(x for x in sorted(f) if x in fams)) for q,f in Q.items() if q in FP and any(x in fams for x in f)]
# which category word goes with which file type, and which hashes go with the body build
cw=collections.defaultdict(collections.Counter)
for q,f in kp:
 for h in H_(q):cw[h][sg(f)[0]]+=1
tot=collections.Counter(sg(f)[0] for _,f in kp)
CAT={h:{t for t,n in c.items() if n>=3} for h,c in cw.items() if N.get(h) and sum(c.values())>=8 and max(c.values())/sum(c.values())>.9 and max(n/tot[t] for t,n in c.items())>.9}
print('category words',{N[h]:t for h,t in CAT.items()})
bd=collections.defaultdict(collections.Counter);bt=collections.Counter(sg(f)[2] for _,f in kp)
for q,f in kp:
 for h in H_(q):bd[h][sg(f)[2]]+=1
print('bodies',bt)
for h,c in sorted(bd.items(),key=lambda x:-sum(x[1].values()))[:26]:print('%08x'%h,N.get(h),{b:round(n/bt[b],2) for b,n in c.items() if bt[b]>4})
def cand(q,sex=None):
 h=H_(q)&nameword;r=[]
 cats=[CAT[x] for x in H_(q) if x in CAT]
 for hh in {frozenset(h),frozenset(h-{joaat('dress')})}:r+=by.get(hh,[])
 r=[f for f in r if (sex is None or sg(f)[2][0]==sex)]
 if cats:
  z=[f for f in r if any(sg(f)[0] in c for c in cats)];r=z or r
 return sorted(set(r))
ok=0;sz=collections.Counter()
for q,f in kp:
 c=cand(q,sg(f)[2][0]);ok+=bool(set(c)&Q[q]);sz[min(len(c),6)]+=1
print('true among candidates',ok,'of',len(kp),sorted(sz.items()))
bad=[(f,[N.get(x) for x in H_(q)&nameword]) for q,f in kp if not set(cand(q,sg(f)[2][0]))&Q[q]];print(len(bad));[print('  ',*x) for x in bad[::max(1,len(bad)//14)]]
out={}
for q in un:
 if Q.get(q) or q not in FP:continue
 sex='m' if collections.Counter(G[i][0] for i in un[q]).most_common(1)[0][0]==2 else 'f'
 c=cand(q,sex);out[q]=(sex,c,[x for x in c if x not in linked])
print(collections.Counter((min(len(c),5),min(len(u),5)) for _,c,u in out.values()))
for q,(s,c,u) in out.items():
 if not u:print('%016x'%q,len(un[q]),s,G[un[q][0]][1],[N.get(h) for h in FP[q].get(0xe3da9c8b,()) if h in N],c[:4])
pickle.dump((out,dict(Q),fams),open(S+'cand.pkl','wb'))
print('---- relaxed')
for q,(s,c,u) in out.items():
 if not c:
  h={N[x] for x in H_(q) if x in N};cats=set().union(*[CAT[x] for x in H_(q) if x in CAT]) if any(x in CAT for x in H_(q)) else None
  r=[f for f in fams if sg(f)[2][0]==s and sg(f)[4]<=h and len(sg(f)[4])>=len({w for w in h if any(w in sg(z)[4] for z in fams)}) and (cats is None or sg(f)[0] in cats or sg(f)[0] in('vest','coat'))]
  print('%016x'%q,len(un[q]),s,G[un[q][0]][1],sorted(h),'free',[f for f in r if f not in linked][:9],'all',len(r))
