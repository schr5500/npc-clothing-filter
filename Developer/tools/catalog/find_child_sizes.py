import pickle,collections,re,json,struct,time;t=time.time()
A=r'C:/NPC-Work';S=r"C:\NPC-Work"
TAG,mem=pickle.load(open(S+r'\suits\db.pkl','rb'));L=pickle.load(open(S+r'\meshlink\all-items-link.pkl','rb'))
j=json.load(open(A+'/Research164/tag_names.json'));nm=lambda v:j.get(str(v),'%08x'%v)
PT=next(int(k) for k,v in j.items() if v=='pedtype')
K=re.compile(r'_[fm][ik]\d_');AD=re.compile(r'_[fm][robca]\d_')
kid=set()
for it,(c,fs) in L.items():
 if 0<len(fs)<60 and any(K.search(f) for f in fs) and not any(AD.search(f) for f in fs):kid.add(it)
ped={i:frozenset(b for a,b in x if a==PT) for i,x in TAG.items()}
print('strict kid items',len(kid),collections.Counter('%08x'%L[i][0] for i in kid).most_common(25))
print('their pedtypes',collections.Counter(tuple(sorted(map(nm,ped.get(i,())))) for i in kid).most_common(8))
print('pedtypes overall',collections.Counter(nm(b) for s in ped.values() for b in s).most_common(20))
its={o:{i for i,_,_ in m} for o,m in mem.items()}
sets={o for o,m in its.items() if m&kid}
g=open(A+'/Research175/source/src/garments.bin','rb').read();G={struct.unpack('<I',g[o:o+4])[0]:(g[o+4],g[o+5],g[o+6]) for o in range(0,len(g),32)}
print('sets',len(sets),'kid in garments',collections.Counter(G[i] for i in kid if i in G))
for name in ('63c8ca33','df3d37b1','581034ce','ec8426cf'):
 only={i for i,s in ped.items() if s=={int(name,16)}}
 print(name,'exclusive',len(only),'overlap kid',len(only&kid),'sets',sum(bool(m&only) for m in its.values()),collections.Counter((lambda f:f.split('_')[0]+'_'+(re.search(r'_([fm][a-z]\d)_',f) or [0,'-'])[1])(L[i][1][0]) for i in only if L.get(i,(0,[]))[1]).most_common(10))
n=collections.Counter()
for f in ('LarpMoreBetter-0.7.0-hotfix2','Vodka'):
 for l in open(r'C:\NPC-Work\%s\mods\clothing-events.log'%f,encoding='utf8',errors='replace'):
  m=re.search(r'\b([FM]) set=(\w+)',l)
  if m and int(m[2],16) in sets:n[f]+=1;print('LOG',l[:200].rstrip())
print(n,'%.1fs'%(time.time()-t));pickle.dump((kid,sets),open(S+r'\suits\kids.pkl','wb'))
