import sys;sys.dont_write_bytecode=True
S_="C:/NPC-Work/work"
sys.path[:0]=[S_+"/link2",S_+"/geo",S_+"/meshlink","C:/NPC-Work/dress"]
import pickle
from multiprocessing import Pool
import meas2
if __name__=='__main__':
    import fam
    SC=fam.SC; J=set()
    for (a,b,x) in fam.pr:
        for k in(a,b): J|=set(fam.name(k)[0][:1])
    J|={'hoodiepullover_mr1_009_slim_c_hd_short'}
    todo=sorted(f for f in J if f not in fam.C); again=sorted(f for f in J if f in fam.C)[::9]
    with Pool(6) as p: R=p.map(meas2.work,[(f,None) for f in todo+again],chunksize=1)
    out={a[0]:o for a,o,s in R if o}; print('files',len(J),'to measure',len(todo),'measured',len(out),'failed',[(a[0],s) for a,o,s in R if not o])
    import numpy as np
    for f in again:
        if f in out: print('check',f[-40:],'same points %.3f'%(np.unpackbits(out[f]['cov'])==np.unpackbits(np.asarray(fam.C[f]['cov']))[:len(np.unpackbits(out[f]['cov']))]).mean())
    for f in todo:
        if f in out: print(f[-48:],out[f]['how'],round(out[f]['score'],3))
    pickle.dump(out,open(SC+'measw.pkl','wb'))
