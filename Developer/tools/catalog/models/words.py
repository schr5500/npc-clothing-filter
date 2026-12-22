exec(open(r"C:\NPC-Work\link2\base.py").read())
import json
S=OUT+r'..\link2'+'\\';FP,IDS=pickle.load(open(S+'fp.pkl','rb'));sol,un=pickle.load(open(S+'sol.pkl','rb'))
def joaat(s,h=0):
 for c in s.encode():h=(h+c)&0xffffffff;h=(h+(h<<10))&0xffffffff;h^=h>>6
 h=(h+(h<<3))&0xffffffff;h^=h>>11;return (h+(h<<15))&0xffffffff
N={joaat(v):v for v in json.load(open(M+r'\Research164\tag_names.json')).values()}
for v in da.values():
 for w in v[0].split('_'):
  N[joaat(w)]=w;m=re.match(r'(tshirt|shirt|tanktop|sweatshirt|sweater|hoodie|jacket|pants|shorts|skirt|dress|undies|bra|swimsuit|coat|vest|basebottoms|basetops|fullbody|armor|apron|costume|tights|hair|beard|hat|shades|shoes)(.+)',w)
  if m:
   for x in (m[1],m[2],m[1]+'s',m[2]+'s'):N.setdefault(joaat(x),x)
pickle.dump(N,open(S+'names.pkl','wb'))
hc=collections.Counter(h for l in FP.values() for v in l.values() for h in set(v))
print('named',sum(h in N for h in hc),'of',len(hc),'weighted %.2f'%(sum(n for h,n in hc.items() if h in N)/sum(hc.values())));print('top unnamed',['%08x:%d'%(h,n) for h,n in hc.most_common(60) if h not in N])
Q=collections.defaultdict(set)
for r in recs.values():
 if r[3] and r[3][0] and r[3][2] in V:Q[r[3][0]]|=V[r[3][2]]
C={int(r['item'],16):r for r in csv.DictReader(open(M+r'\Catalog\catalog-v1.csv',encoding='utf-8'))}
s=lambda q:{'%08x'%k:[N.get(x,'%08x'%x) for x in v] for k,v in FP[q].items()}
one=[(next(iter(f)),q) for q,f in Q.items() if len(f)==1 and q in FP and re.match('tshirt|pants|skirt|dress|jacket|shorts|swim',next(iter(f)))]
for f,q in one[::len(one)//7][:7]:print('KNOWN',f,s(q))
for q in list(un)[:8]:
 i=un[q][0]
 if q in FP:print('UNKNOWN',G[i][:2],C[i]['kind'] if i in C else '',s(q))
