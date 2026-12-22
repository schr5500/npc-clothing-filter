exec(open(r"C:\NPC-Work\link2\base.py").read())
S=OUT+r'..\link2'+'\\';N=pickle.load(open(S+'names.pkl','rb'));sol,un=pickle.load(open(S+'sol.pkl','rb'));FP,_=pickle.load(open(S+'fpz.pkl','rb'))
def joaat(s,h=0):
 for c in s.encode():h=(h+c)&0xffffffff;h=(h+(h<<10))&0xffffffff;h^=h>>6
 h=(h+(h<<3))&0xffffffff;h^=h>>11;return (h+(h<<15))&0xffffffff
RX=re.compile(r'(?:player_story000_0\d_|cs_[a-z_]+?_(?=[a-z]+_[fm][a-z]\d))?([a-z]+)_([fm][a-z]\d)_(\d+)_(.*)')
TY=['tshirt','shirt','tanktop','sweatshirt','sweater','hoodie','jacket','pants','shorts','skirt','dress','undies','bra','swimsuit','coat','vest','basebottoms','basetops','fullbody','armor','apron','costume','tights','towel']
def sg(n):
 m=RX.match(n)
 if not m:return None
 w=[x for x in m[4].split('_') if x not in('cull','non','full','high' if False else '') and not re.match(r'(a|b)\d\d$|alt|\d+$',x)]
 b=next((t for t in sorted(TY,key=len,reverse=True) if m[1].startswith(t)),m[1]);return b,m[1][len(b):],m[2],m[3],frozenset(w)
def match(q,n):
 """the words of a file name against the word list of a model"""
 s=sg(n);h=set(FP[q].get(0xe3da9c8b,()))
 if not s:return None
 return (joaat(s[1]) in h or not s[1]) and all(joaat(x) in h for x in s[4])
Q=collections.defaultdict(set)
for r in recs.values():
 if r[3] and r[3][0] and r[3][2] in V:Q[r[3][0]]|=V[r[3][2]]
W=pickle.load(open(S+'w123o.pkl','rb'))
for o,t,off,v,c in pickle.load(open(S+'found_o.pkl','rb')):
 q0,q1=struct.unpack_from('<QQ',c,0)
 if q0>>40 and q1>>40 and q0 in FP:Q[q0]|=V[v]
fams=sorted({re.sub(r'(_(full|high|low|med|medium|vlow))$','',v[0]) for v in da.values() if v[0].endswith('_full')})
fams=[f for f in fams if sg(f) and any(sg(f)[0]==t for t in TY)];print('garment families',len(fams))
nameword={joaat(w) for f in fams for w in list(sg(f)[4])+[sg(f)[1]] if w}
SG=lambda f:frozenset(joaat(w) for w in list(sg(f)[4])+[sg(f)[1]] if w)
by=collections.defaultdict(list)
for f in fams:by[SG(f)].append(f)
def cand(q,sex=None):
 h=set(FP[q].get(0xe3da9c8b,()))&nameword;return [f for f in by.get(frozenset(h),()) if sex is None or sg(f)[2][0]==sex]
linked={f for q,f_ in Q.items() for f in f_}
# known pairs: is the true family always inside the candidate list, and how large is the list?
ok=tot=0;sz=collections.Counter();free=collections.Counter()
for q,f in Q.items():
 t=[x for x in f if x in fams]
 if q in FP and t:
  c=cand(q,sg(t[0])[2][0]);tot+=1;ok+=bool(set(t)&set(c));sz[min(len(c),6)]+=1
print('true family among candidates',ok,'of',tot,'sizes',sorted(sz.items()))
out={}
for q in un:
 if Q.get(q) or q not in FP:print('skip','%016x'%q,sorted(Q.get(q,()))[:2],len(un[q]));continue
 sex='m' if collections.Counter(G[i][0] for i in un[q]).most_common(1)[0][0]==2 else 'f'
 c=cand(q,sex);u=[x for x in c if x not in linked];out[q]=(sex,c,u)
print(len(out),'candidates/unlinked',collections.Counter((min(len(c),5),min(len(u),5)) for _,c,u in out.values()))
for q,(s,c,u) in list(out.items()):
 if len(u)!=1:print('%016x'%q,len(un[q]),s,[N.get(h,'%08x'%h) for h in FP[q].get(0xe3da9c8b,()) if h in nameword],'ALL',len(c),c[:3],'FREE',u[:6])
pickle.dump((out,dict(Q),fams),open(S+'cand.pkl','wb'))
