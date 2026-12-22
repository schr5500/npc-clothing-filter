import sys;sys.dont_write_bytecode=True
S_=r"C:\NPC-Work"
sys.path[:0]=[S_+r"\geo",S_+r"\meshlink"]
import re,pickle,time,collections
from multiprocessing import Pool
OUTF=S_+r'\suits\classified_suits.pkl'
CATS={0xac82ad6b,0x1fa32872,0x34596ce1,0x4e347dc1,0xb26e035d,0x93d8d754,0xac641c9a,0xf8bb65be,0x76f0e272,0x485ee834,0xe06d30ce,0x96b79275,0x908852af,0x596dbab8,0xcb9390d3}
ANIMAL=('crm','crb','crf','crr','cra','crc','cri')
def work(f):
 from vis import measure,D,np
 from classify import assess
 sex='m' if re.search(r'_m[a-z]\d_',f) else 'f'
 n=f+'_full'
 if n not in D:
  c=[x for x in D if x.startswith(f+'_')]
  c=[x for x in c if re.fullmatch(re.escape(f)+r'_(high|cull_\d\d|med|medium|alt_\d\d)',x)]
  if not c:return f,None,'nomesh'
  n=sorted(c,key=lambda x:(not x.endswith('high'),x))[0]
 try:r=measure(n,sex)
 except Exception as e:return f,None,'err:%s'%e
 if r is None:return f,None,'undecodable'
 P,frac,score,how,rad=r
 exp,zones,flags,unsure,cov=assess(frac,sex)
 return f,dict(sex=sex,how=how,score=float(score),n=len(P),mesh=n,exp=exp,zones=zones,cov=np.packbits(cov),unsure=unsure),'ok'
if __name__=='__main__':
 L=pickle.load(open(S_+r'\meshlink\all-items-link.pkl','rb'))
 fams=sorted({f for it,(c,fs) in L.items() if c in CATS for f in fs if not f.startswith(ANIMAL) and 'beltattachment' not in f})
 print('families',len(fams),flush=True);t=time.time();out={};bad={}
 with Pool(6) as p:
  for f,o,s in p.imap_unordered(work,fams):
   if o:out[f]=o
   else:bad[f]=s
 pickle.dump(out,open(OUTF,'wb'));print('%.0fs'%(time.time()-t),len(out),'bad',bad)
 K=['nipples','elbow','shoulders','chest_line','breasts','stomach','back','buttocks','intimate','thighs','knees']
 for f in sorted(out):
  o=out[f];print('%-58s %s %s %.3f '%(f[:58],o['sex'],o['how'],o['score'])+' '.join('%s%3d'%(k[:3],100*o['exp'].get(k,-.01)) for k in K))
