import sys;sys.dont_write_bytecode=True
S_=r"C:\NPC-Work"
sys.path[:0]=[S_+r"\link2",S_+r"\geo",S_+r"\meshlink"]
import pickle,re,time
from multiprocessing import Pool
import meas2
from meas2 import *
def one(f):
 vis.orientation=lambda P,sex:(np.eye(3),np.zeros(3),0.0,'body frame');return meas2.work((f,None))
if __name__=='__main__':
 out,bad,tw=pickle.load(open(S_+r'\link2\meas2.pkl','rb'));C1=pickle.load(open(S_+r'\geo\classified.pkl','rb'))
 need=[f for f,o in out.items() if o['score']>=.05 or (o['how']!='id' and o['score']>.03)]
 # older measurements that took a rotated fit far from the body: same mistake?
 M_,no=pickle.load(open(S_+r'\link2\final.pkl','rb'));old=[f for f,o in C1.items() if o['how']!='id' and o['score']>.03]
 zu=[f for f,o in C1.items() if o['how']=='zup' and o['score']<=.03]
 import random;random.seed(1);idc=random.sample([f for f,o in C1.items() if o['how']=='id' and re.match('jacket|dress|pants|shirt',f)],24)
 with Pool(8) as p:R=p.map(one,need+old+idc,chunksize=2)
 K=['nipples','elbow','shoulders','chest_line','breasts','stomach','back','buttocks','intimate','thighs','knees'];X={}
 for (f,_),o,s in R:
  if not o:print(f,s);continue
  X[f]=o
  if f not in idc:print('%-46s %s '%(f[:46],'NEW' if f in need else 'OLD')+' '.join('%s%3d'%(k[:3],100*o['exp'].get(k,-.01)) for k in K))
 T=dict(zip(K,(.3,.5,.3,.3,.15,.2,.25,.25,.15,.12,.85)))
 print('check: body frame against the fitted result, levels that differ',sum((X[f]['exp'][k]>T[k])!=(C1[f]['exp'][k]>T[k]) for f in idc if f in X for k in K if k in X[f]['exp'] and k in C1[f]['exp']),'of',len(idc)*11,'| old rotated within limit',len(zu),zu[:3])
 pickle.dump(X,open(S_+r'\link2\ident.pkl','wb'))
