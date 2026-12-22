# Which tokens do a garment's item records share with its model file? Learn it on known pairs.
exec(open(r"C:\NPC-Work\meshlink\common.py").read())
import pickle,numpy as np,time
from multiprocessing import Pool
S=OUT+r'..\link2'+'\\'
PAT=re.compile(r'_[fm][a-z]\d_')
def toks(b):
 a=np.unique(np.concatenate([np.frombuffer(b,'<u4',len(b)//4)]));return a[(a>0xffff)&(a<0xffff0000)&((a>>24)!=0x50)&((a>>24)!=0x60)&((a>>24)!=0x3f)&((a>>24)!=0xbf)&((a>>24)!=0x3e)&((a>>24)!=0xbe)]
def dj(j):
 f=open('../game/packs.rpf','rb');out=[]
 for off,n in j:
  try:out.append((n,off,set(toks(fetch(f,int(off,16))).tolist())))
  except Exception:pass
 return out
POSX={int(x['offset'],16):i for i,x in enumerate(IDX)}
def packs(k):
 """per item record: every token of the 184-byte model record and of the lists it points to"""
 out={};f=open('../game/packs.rpf','rb')
 mine=pickle.load(open(S+'packlist.pkl','rb'))[k::12]
 for p in mine:
  at=POSX[p];b=fetch(f,p);end=u(b,56)-0x50000000+16*(u(b,76)&65535);end=max([end]+[i+n for _,i,n in blocks(b)])
  for q in IDX[at+1:at+9]:
   if end<=len(b) or q['type']=='30445250':break
   b+=fetch(f,int(q['offset'],16));end=max([end]+[i+n for _,i,n in blocks(b)])
  B=blocks(b)
  for key,s,n in B:
   if key!=0xf795e8ba:continue
   for j in range(s,s+n,88):
    t=ptr(b,B,j+16)
    if not t or t[0]!=0x37e52277:continue
    o=t[1];q0=struct.unpack_from('<Q',b,o+8)[0]
    if not q0 or q0 in out and len(out[q0])>4000:continue
    T=out.setdefault(q0,set());T.update(toks(b[o+40:o+184]).tolist())
    for z in range(40,184,8):
     try:r=ptr(b,B,o+z);c=u(b,o+z+8)&0xffff
     except struct.error:continue
     if r and 0<c<200 and struct.unpack_from('<Q',b,o+z)[0]>0xffff:T.update(toks(b[r[1]:r[1]+16*c]).tolist())
 return out
if __name__=='__main__':
 t=time.time();da=pickle.load(open(OUT+'drall.pkl','rb'));recs=pickle.load(open(OUT+'models.pkl','rb'))
 pickle.dump(sorted({p for p,_ in recs}),open(S+'packlist.pkl','wb'))
 L=[(off,v[0]) for off,v in da.items() if v[0].endswith('_full') and PAT.search(v[0]) and not re.match('head|hair|beard|hc_',v[0])]
 print('model files',len(L),flush=True)
 with Pool(12) as p:
  D_=p.map_async(dj,[L[k::36] for k in range(36)]);I_=p.map_async(packs,range(12))
  D_=[x for r in D_.get() for x in r];I=collections.defaultdict(set)
  for r in I_.get():
   for k,v in r.items():I[k]|=v
 print('%.0fs'%(time.time()-t),len(D_),len(I));pickle.dump((D_,dict(I)),open(S+'tok.pkl','wb'))
