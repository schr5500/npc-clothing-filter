"""feats.py part parts procs : local features (scale- and turn-proof, SIFT-like) of every exported picture -> f_<part>.npz"""
import sys,pickle,numpy as np,time
from multiprocessing import Pool
from PIL import Image
from scipy.ndimage import gaussian_filter,maximum_filter,minimum_filter
T=pickle.load(open('tags.pkl','rb')); L=sorted(T); PER=14
def feat(h):
    try:
        im=Image.open(T[h][0])
        if im.mode in('RGBA','LA','P'):
            im=im.convert('RGBA'); a=np.asarray(im.getchannel('A'),float)/255
            g=np.asarray(im.convert('RGB').convert('L'),float)
            if a.min()<.9 and a.mean()>.02: g=g*a+128*(1-a)
        else: g=np.asarray(im.convert('L'),float)
    except Exception: return h,None
    if min(g.shape)<24 or g.std()<4: return h,None
    k0=1.
    if max(g.shape)<=256: g=np.asarray(Image.fromarray(g.astype('f4')).resize((g.shape[1]*2,g.shape[0]*2),Image.BILINEAR),float); k0=2.
    if max(g.shape)>384: q_=384/max(g.shape); k0*=q_; g=np.asarray(Image.fromarray(g.astype('f4')).resize((round(g.shape[1]*q_),round(g.shape[0]*q_)),Image.BOX))
    g=(g/255).astype('f4'); H0,W0=g.shape; KP=[]; oct=0; base=gaussian_filter(g,1.2)
    lev={}
    while min(base.shape)>=24 and oct<5:
        S=[base]; s0=1.6
        for i in range(1,5): S.append(gaussian_filter(base,s0*np.sqrt(2**(2*i/3)-1)))
        D=np.stack([S[i+1]-S[i] for i in range(4)]); mx=maximum_filter(D,3); mn=minimum_filter(D,3)
        for i in (1,2):
            m=((D[i]==mx[i])&(D[i]>.012))|((D[i]==mn[i])&(D[i]<-.012)); m[:6]=m[-6:]=0; m[:,:6]=m[:,-6:]=0
            y,x=np.nonzero(m)
            if len(y):
                d=D[i]; xx=d[y,x+1]+d[y,x-1]-2*d[y,x]; yy=d[y+1,x]+d[y-1,x]-2*d[y,x]; xy=(d[y+1,x+1]+d[y-1,x-1]-d[y+1,x-1]-d[y-1,x+1])/4
                det=xx*yy-xy*xy; ok=(det>0)&((xx+yy)**2<12*det); y,x=y[ok],x[ok]
                KP+= [(abs(d[b,a]),oct,i,a,b) for a,b in zip(x,y)]
            gy,gx=np.gradient(S[i]); lev[oct,i]=(np.hypot(gx,gy),np.arctan2(gy,gx))
        base=S[3][::2,::2]; oct+=1
    if len(KP)<6: return h,None
    KP.sort(reverse=True); cell={}; keep=[]
    for q in KP:
        f=2**q[1]; c=(int(q[3]*f*4/W0),int(q[4]*f*4/H0)); n=cell.get(c,0)
        if n<PER*(1 if len(KP)>400 else 2): cell[c]=n+1; keep.append(q)
        if len(keep)>=240: break
    P=[];D_=[]
    for key in {(q[1],q[2]) for q in keep}:
        Q=np.array([(q[3],q[4]) for q in keep if (q[1],q[2])==key],float); M,A=lev[key]; s=1.6*2**(key[1]/3); H,W=M.shape
        r=np.arange(-8,9)*s*.55; v,u=np.meshgrid(r,r,indexing='ij'); yi=np.clip(np.rint(Q[:,1,None,None]+v),0,H-1).astype(int); xi=np.clip(np.rint(Q[:,0,None,None]+u),0,W-1).astype(int)
        w=M[yi,xi]*np.exp(-(u*u+v*v)/(2*(2.4*s)**2)); b=np.floor((A[yi,xi]+np.pi)/(2*np.pi)*36).astype(int)%36
        hst=np.zeros((len(Q),36)); np.add.at(hst,(np.arange(len(Q))[:,None,None].repeat(17,1).repeat(17,2),b),w); hs=hst.copy()
        for _ in range(3): hs=(hs+np.roll(hs,1,1)+np.roll(hs,-1,1))/3
        j=hs.argmax(1); l=hs[np.arange(len(Q)),(j-1)%36]; c=hs[np.arange(len(Q)),j]; rr=hs[np.arange(len(Q)),(j+1)%36]; off=.5*(l-rr)/np.minimum(l-2*c+rr,-1e-12)
        th=(j+.5+off)/36*2*np.pi-np.pi
        r=(np.arange(16)-7.5)*s*.75; v,u=np.meshgrid(r,r,indexing='ij'); ct,st=np.cos(th)[:,None,None],np.sin(th)[:,None,None]
        X=Q[:,0,None,None]+u*ct-v*st; Y=Q[:,1,None,None]+u*st+v*ct; yi=np.rint(Y).astype(int); xi=np.rint(X).astype(int); inn=(yi>=0)&(yi<H)&(xi>=0)&(xi<W); yi=yi.clip(0,H-1); xi=xi.clip(0,W-1)
        m=M[yi,xi]*inn*np.exp(-(u*u+v*v)/(2*(6*s)**2)); a=((A[yi,xi]-th[:,None,None])/(2*np.pi)*8)%8
        d=np.zeros((len(Q),4,4,8)); gy=(np.arange(16)-1.5)/4; I=np.arange(len(Q))[:,None,None].repeat(16,1).repeat(16,2)
        for dy in(0,1):
            by=np.floor(gy).astype(int)+dy; wy=1-abs(gy-by)
            for dx in(0,1):
                bx=np.floor(gy).astype(int)+dx; wx=1-abs(gy-bx)
                for da in(0,1):
                    ba=np.floor(a).astype(int)+da; wa=1-abs(a-ba); W_=m*wy[None,:,None]*wx[None,None,:]*wa; ok=(by>=0)&(by<4); ox=(bx>=0)&(bx<4)
                    W_=W_*ok[None,:,None]*ox[None,None,:]
                    np.add.at(d,(I,by.clip(0,3)[None,:,None].repeat(len(Q),0).repeat(16,2),bx.clip(0,3)[None,None,:].repeat(len(Q),0).repeat(16,1),ba%8),W_)
        d=d.reshape(len(Q),128); d/=np.linalg.norm(d,axis=1,keepdims=True)+1e-9; d=np.minimum(d,.2); d/=np.linalg.norm(d,axis=1,keepdims=True)+1e-9; d=np.sqrt(d)
        f=2.**key[0]/k0; P.append(np.c_[Q*f,np.full(len(Q),s*f),th]); D_.append((d*255).round().astype('u1'))
    return h,np.concatenate(P).astype('f4'),np.concatenate(D_)
if __name__=='__main__':
    a,b,n=map(int,sys.argv[1:4]); lim=int(sys.argv[4]) if len(sys.argv)>4 else None; Z=L[a::b][:lim]; t=time.time()
    with Pool(n) as p: R=[r for r in p.imap_unordered(feat,Z,32)]
    G=[r for r in R if r[1] is not None]; print(len(Z),len(G),'feats',sum(len(r[1]) for r in G),'%.0fs'%(time.time()-t))
    np.savez(f'f_{a}.npz' if lim is None else 'f_test.npz',h=np.array([r[0] for r in G]),n=np.array([len(r[1]) for r in G]),p=np.concatenate([r[1] for r in G]),d=np.concatenate([r[2] for r in G]))
