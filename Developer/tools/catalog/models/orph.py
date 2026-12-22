exec(open(r"C:\NPC-Work\link2\base.py").read())
S=OUT+r'..\link2'+'\\';sol,un=pickle.load(open(S+'sol.pkl','rb'))
# base name of a drawable: up to the body part + number + fit words, without lod / cull / alt / material suffixes
def core(n):
 n=re.sub(r'^[A-Z0-9]+(?=[a-z])','',n)
 n=re.sub(r'_(full|high|low|med|medium|vlow)(_.*)?$','',n) if re.search(r'_full',n) else n
 n=re.sub(r'(_(cull|alt)_?\d*|_non|_a\d\d|_b\d\d|_cull)+$','',re.sub(r'_(high|low|med|medium|vlow)$','',n) if n.count('_')>6 else n)
 return n
usedq={r[3][2] for r in recs.values() if r[3] and r[3][2] in V}
lk={core(f) for v in usedq for f in V[v]}
allc=collections.defaultdict(set)
for off,(n,g_,e,t,f) in da.items():allc[core(n)].add(n)
CL=re.compile(r'_[fm][a-z]\d_')
P_=re.compile(r'^(?:player_story000_0\d_|cs_[a-z_]+?_)?(tshirt|shirt|tanktop|hoodie|jacket|pants|shorts|skirt|dress|sweat|undies|bra|swim|sweater|coat|vest|base|bodice|fullbody|boiler|overall|scuba|towel|apron|tights|armor|costume|jersey|legg|stock|lingerie|robe)')
o=sorted(c for c in allc if CL.search(c) and P_.search(c) and c not in lk and not re.match('bracelet',c))
print('unlinked garment models',len(o))
default=0x5d7a3a87cc19967d
de=collections.Counter()
for c in o:
 vs={v for off,(n,g_,e,t,f) in da.items() if core(n)==c for _,_,v in e};de['all default' if vs and vs<={default} else 'none' if not vs else 'own ids']+=1
print(de)
for c in o:print(c,end='  ')
print()
C={int(r['item'],16):r for r in csv.DictReader(open(M+r'\Catalog\catalog-v1.csv',encoding='utf-8'))}
print('missing by sex/kind',collections.Counter((G[l[0]][0],G[l[0]][1],next((C[i]['kind'] for i in l if i in C),'')) for l in un.values()).most_common(60))
pickle.dump(o,open(S+'orph.pkl','wb'))
