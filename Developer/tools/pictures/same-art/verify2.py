"""the same turn, size and place for the matched points of a pair (part k of n)"""
import sys,pickle,numpy as np
k_,n_=map(int,sys.argv[1:]); z=np.load('m_tmp2.npz'); M,P,own,H=z['M'],z['P'],z['own'],z['H']; cut=np.load('cut2.npy')
def one(ab):
    a,b=ab; m=M[a:b][:1500]; p,r=P[m[:,0]],P[m[:,1]]; s=r[:,2]/p[:,2]; th=r[:,3]-p[:,3]; best=None
    for k in np.linspace(0,len(m)-1,min(len(m),40)).astype(int):
        c,q_=np.cos(th[k])*s[k],np.sin(th[k])*s[k]; d=p[:,:2]-p[k,:2]; e=np.c_[d[:,0]*c-d[:,1]*q_,d[:,0]*q_+d[:,1]*c]+r[k,:2]-r[:,:2]
        I=(np.hypot(*e.T)<3+4*r[:,2]+.03*np.hypot(*d.T)*s[k])&(abs(np.log(s/s[k]))<.35)&(abs((th-th[k]+np.pi)%(2*np.pi)-np.pi)<.35)
        n=int(I.sum())
        if best is None or n>best[0]: best=(n,I,s[k],th[k])
    n,I,sc,tu=best
    if n<5: return None
    n=min(len(set(map(tuple,np.rint(p[I,:2]/3).astype(int)))),len(set(map(tuple,np.rint(r[I,:2]/3).astype(int)))))
    if n<5: return None
    x=np.r_[np.c_[p[I,0],-p[I,1],np.ones(I.sum()),np.zeros(I.sum())],np.c_[p[I,1],p[I,0],np.zeros(I.sum()),np.ones(I.sum())]]; fit=np.linalg.lstsq(x,np.r_[r[I,0],r[I,1]],rcond=None)[0]
    i,j=own[m[0,0]],own[m[0,1]]; bx=lambda p:tuple(map(float,(p[:,0].min(),p[:,1].min(),p[:,0].max(),p[:,1].max())))
    return str(H[i]),str(H[j]),n,bx(p[I]),bx(r[I]),float(sc),float((tu+np.pi)%(2*np.pi)-np.pi),tuple(map(float,fit))

J=list(zip(cut[:-1],cut[1:]))[k_::n_]; pickle.dump([r for r in map(one,J) if r],open(f'u_{k_}.pkl','wb'))

