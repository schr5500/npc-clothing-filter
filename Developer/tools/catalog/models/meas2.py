"""Measures a garment on the body it was made for (regular, big, heavy) and carries the result over to the
regular body's sample points, so every garment is described on the same points."""
import sys;sys.dont_write_bytecode=True
S_=r"C:\NPC-Work"
sys.path[:0]=[S_+r"\geo",S_+r"\meshlink"]
import re,pickle,time,collections
from multiprocessing import Pool
import orient,vis
from vis import get,D,np,cKDTree
from classify import assess
CTX={};BASE={}
def use(code):
 s=code[0]
 if code not in CTX:
  P=np.concatenate([get('hand_%s_000_nude_cull'%code),get('feet_%s_000_nude_cull'%code)]);orient.BODY[s]=(P,cKDTree(P));vis.SAMPLES.pop(s,None)
  CTX[code]=(orient.BODY[s],vis.bodysamples(s))
 orient.BODY[s],vis.SAMPLES[s]=CTX[code]
def files(f):
 """the file for a family name: full, else the closest version of the same garment"""
 g=f
 for _ in range(4):
  c=[x for x in (g+'_full',g+'_high',g) if x in D] or sorted(x for x in D if re.fullmatch(re.escape(g)+r'_(full|high|cull(_\d\d)?|med|medium|alt(_\d\d)?|non_full|a\d\d(_full)?)',x))
  if c:return c[0]
  h=re.sub(r'(_a\d\d|_cull|_alt|_non)$','',g)
  if h==g:h=re.sub(r'^[^_]*?(?=(?:tshirt|shirt|shorts|skirt|bodice|pants|tanktop|dress|towel|jacket|basetops)[a-z]*_[fm][a-z]1_)','',g)
  if h==g:h=g+'_cull' if False else g
  if h==g:return None
  g=h
def work(a):
 f,code=a
 m=re.search(r'_([fm])([a-z])1_',f);code=code or m[1]+m[2]+'1';sex=code[0];n=files(f)
 if not n:return a,None,'nomesh'
 try:
  use(code);P=get(n)
  if P is None:return a,None,'undecodable'
  M,t,score,how=vis.orientation(P,sex);P=P@M.T+t;frac,rad=vis.hidden(P,sex)
  if code[1]!='r':
   S=vis.SAMPLES[sex][0];use(sex+'r1');R=vis.SAMPLES[sex][0]
   d,i=cKDTree(S).query(R,5);w=1/(d+.004);frac=(frac[i]*w).sum(1)/w.sum(1)
  use(sex+'r1');exp,zones,flags,unsure,cov=assess(frac,sex)
 except Exception as e:return a,None,'err:%r'%e
 return a,dict(sex=sex,how=how,score=float(score),n=len(P),mesh=n,exp=exp,zones=zones,cov=np.packbits(cov),unsure=unsure,body=code),'ok'
if __name__=='__main__':
 M_,no=pickle.load(open(S_+r'\link2\final.pkl','rb'));t=time.time()
 nm=sorted({re.sub('_(full|high)$','',x) for x in D})
 # twins: the same garment name on a big body and on the regular body, to see how well the carry-over works
 key=lambda n:re.sub(r'_([fm])[a-z]1_(\d+)_',r'_\1_\2_',n)
 reg={key(n):n for n in nm if re.search('_[fm]r1_',n)};tw=[(n,reg[key(n)]) for n in nm if re.search('_[fm][bo]1_',n) and key(n) in reg and re.match('tshirt|shirt|tank|pants|shorts|skirt|dress|undies|bra|jacket|hoodie|swimsuit|base',n)]
 jobs=[(f,None) for f in no if not re.search('_[fm][kic]1_',f)]+[(x,None) for p in tw for x in p]
 jobs=list(dict.fromkeys(jobs))
 with Pool(8) as p:R=p.map(work,jobs,chunksize=3)
 out={a[0]:o for a,o,s in R if o};bad={a[0]:s for a,o,s in R if not o}
 pickle.dump((out,bad,tw),open(S_+r'\link2\meas2.pkl','wb'))
 print('%.0fs'%(time.time()-t),len(jobs),'measured',len(out),'failed',bad)
 print(collections.Counter((re.search(r'_([fm][a-z]\d)_',f)[1],o['how'],'ok' if o['score']<.05 else 'far') for f,o in out.items()))
 K=['nipples','elbow','shoulders','chest_line','breasts','stomach','back','buttocks','intimate','thighs','knees'];T=dict(zip(K,(.3,.5,.3,.3,.15,.2,.25,.25,.15,.12,.85)))
 c=collections.Counter();dif=[]
 for a,b in tw:
  if a in out and b in out:
   for k in K:
    x,y=out[a]['exp'].get(k),out[b]['exp'].get(k)
    if x is None or y is None:continue
    c['same level' if (x>T[k])==(y>T[k]) else 'differs']+=1
    if (x>T[k])!=(y>T[k]):dif.append((a,k,round(x,2),round(y,2)))
 print('twins',len(tw),dict(c));[print('  ',*d) for d in dif[:30]]
