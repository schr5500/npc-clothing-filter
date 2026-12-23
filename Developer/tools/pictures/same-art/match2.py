"""match.py [test] : pictures that share art with a tagged picture. pairs.pkl [(a,b,inliers,box in a,box in b,scale,turn)] boxes as parts of the picture"""
import sys,glob,pickle,numpy as np,torch,time,collections
from PIL import Image
torch.set_num_threads(14); T=pickle.load(open('tags_q.pkl','rb')); t0=time.time()
fs=['f_test.npz'] if 'test' in sys.argv else sorted(glob.glob('f_[0-9].npz')); H=[];N=[];P=[];D=[]
for f in fs: z=np.load(f); H.append(z['h']);N.append(z['n']);P.append(z['p']);D.append(z['d'])
H=np.concatenate(H);N=np.concatenate(N);P=np.concatenate(P);D=np.concatenate(D); own=np.repeat(np.arange(len(H)),N); st=np.r_[0,N.cumsum()]
print('pictures',len(H),'features',len(D),'%.0fs'%(time.time()-t0),flush=True)
F=lambda x: torch.nn.functional.normalize(torch.from_numpy(x.astype('f4')),dim=1)
g=torch.Generator().manual_seed(1); K=min(4096,len(D)//40); s=torch.randperm(len(D),generator=g)[:K*120].numpy(); X=F(D[np.sort(s)]); C=X[torch.randperm(len(X),generator=g)[:K]].clone()
for _ in range(6):
    a=torch.cat([(x@C.T).argmax(1) for x in X.split(20000)]); S=torch.zeros_like(C).index_add_(0,a,X); C=torch.nn.functional.normalize(S+1e-6*C,dim=1)
A=torch.cat([(F(D[i:i+20000])@C.T).argmax(1) for i in range(0,len(D),20000)]).numpy(); o=np.argsort(A,kind='stable'); L=np.r_[0,np.bincount(A,minlength=K).cumsum()]
print('lists',K,'%.0fs'%(time.time()-t0),flush=True)
tag=np.array([T[h][1]!=0 for h in H]); q=np.nonzero(tag[own])[0]; print('tagged',tag.sum(),'queries',len(q),flush=True)
near=torch.cat([(F(D[q[i:i+20000]])@C.T).topk(8,1).indices for i in range(0,len(q),20000)]).numpy()
TOP=60; bs=np.full((len(q),TOP),.92,'f4'); bi=np.full((len(q),TOP),-1,'i4')
for c in range(K):
    r=np.nonzero((near==c).any(1))[0]; m=o[L[c]:L[c+1]]
    if not len(r) or not len(m): continue
    B=F(D[m]).T
    for k in range(0,len(r),4000):
        rk=r[k:k+4000]; z=F(D[q[rk]])@B; v,j=z.topk(min(TOP,len(m)),1); v=v.numpy(); j=m[j.numpy()].astype('i4'); j[v<=.92]=-1
        if (j<0).all(): continue
        w=(j>=0).any(1); rk=rk[w]; V=np.c_[bs[rk],v[w]]; J=np.c_[bi[rk],j[w]]; V[J<0]=.92; x=np.argpartition(-V,TOP,1)[:,:TOP] if V.shape[1]>TOP else np.arange(V.shape[1])[None].repeat(len(V),0)
        bs[rk]=np.take_along_axis(V,x,1); bi[rk]=np.take_along_axis(J,x,1)
i,j=np.nonzero(bi>=0); M=[np.c_[q[i],bi[i,j]]]
M=np.concatenate(M); M=M[own[M[:,0]]!=own[M[:,1]]]; print('raw matches',len(M),'%.0fs'%(time.time()-t0),flush=True)
key=own[M[:,0]].astype('i8')*len(H)+own[M[:,1]]; u,ix,n=np.unique(key,return_inverse=True,return_counts=True); M=M[n[ix]>=5]; key=key[n[ix]>=5]; od=np.argsort(key,kind='stable'); M=M[od]; key=key[od]; cut=np.r_[0,np.nonzero(np.diff(key))[0]+1,len(key)]; print('pairs to check',len(cut)-1,flush=True)
size={}
def wh(i):
    if i not in size: size[i]=Image.open(T[H[i]][0]).size
    return size[i]
if __name__=='__main__':
    from multiprocessing.pool import ThreadPool
    import multiprocessing as mp
    np.save('cut2.npy',cut); np.savez('m_tmp2.npz',M=M.astype('i4'),P=P,own=own.astype('i4'),H=H); 
    import subprocess,os
    n=14; ps=[subprocess.Popen([sys.executable,'verify2.py',str(k),str(n)]) for k in range(n)]; 0
    [p.wait() for p in ps]; out=[]
    for k in range(n): out+=pickle.load(open(f'u_{k}.pkl','rb')); os.remove(f'u_{k}.pkl')
    print('same art',len(out),'%.0fs'%(time.time()-t0)); pickle.dump(out,open('pairs_test.pkl' if 'test' in sys.argv else 'pairs2.pkl','wb')); print(collections.Counter(min(x[2]//5*5,60) for x in out))
