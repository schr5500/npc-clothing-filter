"""trim.py : for every garment model, the stomach points above its upper edge or below its lower edge, by the model's own vertices in the same column of the body.
hidden() draws every vertex as a disc of up to 4.5 cm, so it closes the gap between a short top and the trousers. trim.pkl: model -> stomach points it does not reach."""
import sys;sys.dont_write_bytecode=True
S_="C:/NPC-Work/work"
sys.path[:0]=[S_+"/link2",S_+"/geo",S_+"/meshlink","C:/NPC-Work/dress"]
import re,pickle,time,collections
from multiprocessing import Pool
import meas2,vis,numpy as np
from vis import get,cKDTree
from regions import regions,armparam,L
def work(f):
    m=re.search(r'_([fm])([a-z])1_',f)
    if not m: return f,None,'noname'
    code=m[1]+m[2]+'1'; sex=m[1]; n=meas2.files(f)
    if not n: return f,None,'nomesh'
    try:
        meas2.use(code); P=get(n)
        if P is None: return f,None,'undecodable'
        M,t,score,how=vis.orientation(P,sex); P=P@M.T+t; S=vis.SAMPLES[sex][0]
        ta,da=armparam(P,sex); arm=(ta>.08)&(da<.12)&(np.abs(P[:,1])>.17)&(P[:,0]>-.1)
        F=P[~arm&(P[:,2]<.02)&(np.abs(P[:,1])<.2)]
        def reach(S):
            lo=np.full(len(S),9.);hi=np.full(len(S),-9.)
            for k in np.flatnonzero((S[:,2]<.02)&(np.abs(S[:,1])<.2)&(S[:,0]>-.1)&(S[:,0]<.3)):
                c=F[np.abs(F[:,1]-S[k,1])<.022,0]
                if len(c)>2: lo[k]=c.min();hi[k]=c.max()
            return (S[:,0]>=lo-.004)&(S[:,0]<=hi+.004),lo,hi
        ok,lo,hi=reach(S)
        if code[1]!='r':
            meas2.use(sex+'r1');Rr=vis.SAMPLES[sex][0];_,i=cKDTree(S).query(Rr);ok,lo,hi=ok[i],lo[i],hi[i]
        meas2.use(sex+'r1');Rr=vis.SAMPLES[sex][0];st=regions(Rr,sex)['stomach']
        mid=st&(np.abs(Rr[:,1])<.05)
        return f,dict(sex=sex,off=np.packbits(st&~ok),n=int((st&~ok).sum()),lo=float(np.median(lo[mid])),hi=float(np.median(hi[mid])),score=float(score)),'ok'
    except Exception as e: return f,None,'err:%r'%e
if __name__=='__main__':
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        from more import geo,GR
        import fam
    names=set(); it={}
    W=set()
    for fn in('ways.bin','worn.bin'):
        x=open('C:/NPC-Work/source/src/'+fn,'rb').read()
        import struct
        for k in range(4,len(x),28): W.add(struct.unpack_from('<II',x,k))
    for i,w in [(i,0x44e21c90) for i in GR]+sorted(W):
        nm,how=fam.name(geo(i,w))
        if nm: it[i,w]=(nm[0],how); names.add(nm[0])
    names=sorted(n for n in names if not re.search('_[fm][kic]1_',n)); print('garment ways',len(it),'models',len(names),collections.Counter(h.split()[0] for _,h in it.values()),flush=True); t=time.time()
    with Pool(10) as p: R=p.map(work,names,chunksize=4)
    print('%.0fs'%(time.time()-t),collections.Counter(s.split(':')[0] for _,_,s in R)); pickle.dump(({f:o for f,o,s in R if o},it),open('C:/NPC-Work/dress/trim.pkl','wb'))
