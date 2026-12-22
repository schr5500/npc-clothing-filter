import sys;sys.dont_write_bytecode=True;sys.path.insert(0,r"C:\NPC-Work\meshlink")
from common import *
import pickle,glob
recs=pickle.load(open(OUT+'models.pkl','rb'))
fam=lambda n:re.sub(r'_(full|cull_\d\d|alt_\d\d|high|low|med|medium|vlow)$','',re.sub(r'^[A-Z]+','',n))
good=lambda v:(v>>32)>0xffff and (v&0xffffffff)>0xffff
V=collections.defaultdict(set)
srcs={'packs':OUT+'drall.pkl'}
for f in glob.glob(OUT+'dr_*.pkl'):srcs[f.split('dr_')[1][:-4]]=f
dmap={x['addr']:x['name'] for x in rows('Research170/drawables')}
for src,f in srcs.items():
 for off,(n,g,e,t,fi) in pickle.load(open(f,'rb')).items():
  if src=='packs':n=dmap.get(off,n)
  for o,k,v in e:
   if good(v):V[v].add(fam(n))
p=open(M+r'\source\src\parts.bin','rb').read()
SLOT={struct.unpack('<I',p[o:o+4])[0]:p[o+8] for o in range(0,len(p),9)}
def resolve(p_,it):
 h=it;seen=set();cat=0;v=None
 while h and (p_,h) in recs and h not in seen:
  seen.add(h);par,c,typ,q=recs[p_,h];cat=cat or c
  if v is None and q and q[2] in V:v=q[2]
  h=par
 return v,cat
F_=collections.defaultdict(collections.Counter);C=collections.defaultdict(collections.Counter)
for (p_,it) in recs:
 v,cat=resolve(p_,it);C[it][cat]+=1
 if v:
  for f in V[v]:F_[it][f]+=1
out={it:(C[it].most_common(1)[0][0],[f for f,_ in F_[it].most_common()]) for it in C}
pickle.dump(out,open(OUT+'all-items-link.pkl','wb'))
con=sqlite3.connect('file:'+M.replace('\\','/')+'/Research164/garments.sqlite?mode=ro',uri=True)
use=dict(con.execute('select category,count(distinct outfit) from member group by 1'))
g=open(M+r'\source\src\garments.bin','rb').read();G={struct.unpack('<I',g[o:o+4])[0] for o in range(0,len(g),32)}
by=collections.defaultdict(list)
for it,(cat,fs) in out.items():by[cat].append((it,fs))
for cat,l in sorted(by.items(),key=lambda x:-use.get(x[0],0)):
 first=collections.Counter(re.sub(r'^(player_story000_0\d_|cs_[a-z]+_|[a-z]_[a-z]_[a-z]_\w+?_)','',f).split('_')[0] for it,fs in l for f in fs[:1])
 print('%08x items %5d uses %6d inG %5d linked %5d slots %s'%(cat,len(l),use.get(cat,0),sum(i in G for i,_ in l),sum(bool(f) for _,f in l),dict(collections.Counter(SLOT.get(i,0) for i,_ in l))),first.most_common(7))
