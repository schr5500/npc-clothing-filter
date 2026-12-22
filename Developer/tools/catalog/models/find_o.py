# Where in packs.rpf do the field0 values occur outside the item model records? (read only)
import sys,os
exec(open(r"C:\NPC-Work\meshlink\common.py").read())
import pickle,numpy as np
from multiprocessing import Pool
S=OUT+r'..\link2'+'\\'
def job(k):
 T=pickle.load(open(S+'w123o.pkl','rb'));lo=np.zeros(1<<24,bool)
 for v in T:lo[v&0xffffff]=True
 f=open('../game/packs.rpf','rb');out=[];n=0
 for at in range(k,len(IDX),12):
  x=IDX[at]
  if x['first']=='42400000':continue
  try:b=fetch(f,int(x['offset'],16))
  except Exception:continue
  n+=1
  for sh in(0,4):
   a=np.frombuffer(b,'<u8',(len(b)-sh)//8,sh)
   for i in np.nonzero(lo[a&0xffffff])[0]:
    v=int(a[i])
    if v in T:out.append((x['offset'],x['type'],int(i)*8+sh,v,b[max(0,int(i)*8+sh-16):int(i)*8+sh+24]))
 return n,out
if __name__=='__main__':
 T=pickle.load(open(S+'w123o.pkl','rb'));import time;t=time.time()
 with Pool(12) as p:R=p.map(job,range(12))
 H=[h for n,o in R for h in o];pickle.dump(H,open(S+'found_o.pkl','wb'))
 print(sum(n for n,_ in R),'resources',len(H),'hits %.0fs'%(time.time()-t))
 da=pickle.load(open(OUT+'drall.pkl','rb'));c=collections.Counter();ds=collections.defaultdict(set)
 for o,ty,off,v,ct in H:
  k=(T[v][0],T[v][1]);w='drawable' if o in da else 'itempack/PRD0' if ty=='30445250' else 'other '+(o if int(o,16)>=0x11cc9c000 else ty+' '+o);c[k,w]+=1;ds[k,w].add(v)
 for k,n in c.most_common(45):print(k,n,'distinct',len(ds[k]))
