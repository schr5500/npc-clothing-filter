"""run.py list.pkl out.tsv rots : full-size export + ocr in batches, 4 processes"""
import full,sys,os,pickle,subprocess,time,shutil
from multiprocessing import Pool
def batch(a):
    k,L,rots=a; d=os.path.abspath('tmp_%s_%d'%(os.path.basename(sys.argv[2]),k)); out=os.path.abspath('part_%s_%d.tsv'%(os.path.basename(sys.argv[2]),k))
    if os.path.exists(out+'.ok'): return k
    os.makedirs(d,exist_ok=True); err=[]; rows=[]
    for j,p in enumerate(L):
        o=d+'\\%d.jpg'%j; e=full.job((p,o))
        if e: err.append(e)
        else: rows.append(o.replace('/','\\')+'\t'+p[-20:-4])
    open(d+'.lst','w').write('\n'.join(rows))
    subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File','rocr.ps1','-List',d+'.lst','-Out',out,'-Rot',rots],capture_output=True)
    shutil.rmtree(d,ignore_errors=True); os.remove(d+'.lst'); open(out+'.ok','w').write(repr(err)); return k
if __name__=='__main__':
    L=pickle.load(open(sys.argv[1],'rb')); N=int(sys.argv[4]) if len(sys.argv)>4 else 200; t=time.time()
    B=[(k,L[s:s+N],sys.argv[3]) for k,s in enumerate(range(0,len(L),N))]
    with Pool(12) as p:
        for i,k in enumerate(p.imap_unordered(batch,B)): print(i+1,'/',len(B),int(time.time()-t),flush=True)
