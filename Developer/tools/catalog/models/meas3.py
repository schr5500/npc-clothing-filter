import sys;sys.dont_write_bytecode=True
S_=r"C:\NPC-Work"
sys.path[:0]=[S_+r"\link2",S_+r"\geo",S_+r"\meshlink"]
import pickle,re
from multiprocessing import Pool
import meas2,ident
from meas2 import *
def both(f):
 r=meas2.work((f,None))[1]
 return f,r
if __name__=='__main__':
 M_,need=pickle.load(open(S_+r'\link2\final2.pkl','rb'));out,bad,_=pickle.load(open(S_+r'\link2\meas2.pkl','rb'));X=pickle.load(open(S_+r'\link2\ident.pkl','rb'))
 with Pool(8) as p:
  R=dict(p.map(both,need,chunksize=2));far=[f for f,o in R.items() if o and (o['score']>=.05 or o['how']!='id' and o['score']>.03)]
 with Pool(4) as p:Y={a[0]:o for a,o,s in p.map(ident.one,far) if o}
 A={f:o for f,o in out.items()};A.update({f:o for f,o in R.items() if o});
 for f,o in list(X.items())+list(Y.items()):
  if f in A and (A[f]['score']>=.05 or A[f]['how']!='id' and A[f]['score']>.03):A[f]=o
 print('measured',len(A),'new',len(R),'no mesh',[f for f,o in R.items() if not o],'reoriented',far,collections.Counter(o['how'] for o in A.values()))
 pickle.dump(A,open(S_+r'\link2\all_meas.pkl','wb'))
