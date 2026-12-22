import pickle,glob,re,collections,csv,numpy as np
from multiprocessing import Pool
import tab,gsel
from PIL import Image
P=gsel.path
def feat(t):
    a=np.asarray(t.resize((128,112)),np.float32); g=a.mean(2); gx=np.abs(np.diff(g,axis=1))[:-1]; gy=np.abs(np.diff(g,axis=0))[:,:-1]; m=np.maximum(gx,gy)
    h=np.histogram(m,[0,2,4,8,16,32,64,300])[0]/m.size; b=g.reshape(14,8,16,8).mean((1,3)); bc=a.reshape(14,8,16,8,3).mean((1,3)); c=a.max(2)-a.min(2)
    q=(a//32).astype(int); k=np.unique(q[...,0]*64+q[...,1]*8+q[...,2],return_counts=True)[1]; k=np.sort(k)[::-1]/k.sum()
    s=m.reshape(-1)[:0]; e=(m>24).astype(np.float32)[:104,:120].reshape(13,8,15,8).mean((1,3))
    return np.r_[h,b.std()/64,bc.std((0,1))/64,c.mean()/64,c.std()/64,(c>90).mean(),np.r_[k,0,0][:3],np.log(len(k)),g.mean()/128,g.std()/64,(g>225).mean(),(g<30).mean(),e.std(),e.mean(),np.abs(np.diff(b,axis=0)).mean()/64,np.abs(np.diff(b,axis=1)).mean()/64]
if __name__=='__main__':
    R=pickle.load(open('gl.pkl','rb')); TP=Pool(16); X=np.array(TP.map(feat,[r[6] for r in R],chunksize=100)); print('X',flush=True)
    pos=set()
    for l in csv.DictReader(open('../pics5/rows6.csv')): pos.add(l['hash'])
    big=[h for h,p in P.items() if any(tab.info(p))]
    with Pool(16) as p: Q=[r for r in p.imap_unordered(gsel.job,big,chunksize=16) if r]
    Q=[r for r in Q if max(r[1])>512 and min(r[1])>=128 and 'ui_ttdb' not in P[r[0]]]
    Y=np.array(TP.map(feat,[r[6] for r in Q],chunksize=50)); print('tagged',len(Y),'untagged',len(X))
    hp=np.array([r[0] in pos for r in Q])
    A=np.r_[X,Y]; mu,sd=A.mean(0),A.std(0)+1e-6
    def ex(Z): Z=(Z-mu)/sd; Z=np.clip(Z,-4,4); i,j=np.triu_indices(Z.shape[1]); return np.c_[np.ones(len(Z)),Z,Z[:,i]*Z[:,j]]
    EX,EY=ex(X),ex(Y); idx=np.random.RandomState(0).permutation(len(Y)); tr=idx[:len(Y)*3//4]; te=idx[len(Y)*3//4:]
    from scipy.optimize import minimize
    D=np.r_[EX,EY[tr]]; y=np.r_[np.zeros(len(EX)),np.ones(len(tr))]; w=np.r_[np.full(len(EX),1/len(EX)),np.full(len(tr),1/len(tr))]
    def f(v): z=D@v; p=1/(1+np.exp(-z)); return (w*(np.logaddexp(0,z)-y*z)).sum()+1e-3*(v[1:]@v[1:]),D.T@(w*(p-y))+2e-3*np.r_[0,v[1:]]
    v=minimize(f,np.zeros(D.shape[1]),jac=True,method='L-BFGS-B',options=dict(maxiter=150)).x
    s=EX@v; t=EY[te]@v
    for r in (.99,.97,.95,.9,.85): q=np.quantile(t,1-r); print('recall',r,'chosen',int((s>=q).sum()),'new ones',float(((EY[hp]@v)>=q).mean()))
    pickle.dump({R[i][0]:float(s[i]) for i in range(len(R))},open('gs.pkl','wb'))
