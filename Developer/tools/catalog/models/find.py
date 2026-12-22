# Where in packs.rpf do the field0 values occur outside the item model records? (read only)
import sys,os
exec(open(r"C:\NPC-Work\meshlink\common.py").read())
import pickle,numpy as np
from multiprocessing import Pool
S=OUT+r'..\link2'+'\\'
def job(k):
 T=pickle.load(open(S+'want.pkl','rb'));lo=np.zeros(1<<24,bool)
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
 sol,un=pickle.load(open(S+'sol.pkl','rb'));recs=pickle.load(open(OUT+'models.pkl','rb'))
 T={}
 for r in recs.values():
  if r[3] and r[3][0]:T.setdefault(r[3][0],'known')
 for q in un:T[q]='UNKNOWN'
 pickle.dump(T,open(S+'want.pkl','wb'));import time;t=time.time()
 with Pool(12) as p:R=p.map(job,range(12))
 H=[h for n,o in R for h in o];pickle.dump(H,open(S+'found.pkl','wb'))
 print(sum(n for n,_ in R),'resources',len(H),'hits %.0fs'%(time.time()-t))
 ctx=collections.Counter((h[1],h[4][16+8:16+16].hex() if h[4][24:32].hex() in('9d9f88237296672e',) else '-',T[h[3]]) for h in H);print(ctx.most_common(12))
 rt=collections.Counter()
 for h in H:rt[h[1],h[4][:16][-16:-12].hex() ,h[4][4:16].hex()[-16:]]+=1
 print(rt.most_common(15))
