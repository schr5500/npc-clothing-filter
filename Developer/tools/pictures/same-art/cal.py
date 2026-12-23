import numpy as np,random,pickle
from feats import feat,L
K='bdc60c14feef7808 c4527caaccde6f26 b417492aff689e6e 145b4743112fe2e3 35033519fa27d12d'.split()
R={h:feat(h) for h in K}; random.seed(3); O=[feat(h) for h in random.sample(L,60)]; O=[o for o in O if o[1] is not None]
f=lambda d:(lambda x:x/np.linalg.norm(x,axis=1,keepdims=True))(d.astype('f4'))
od=np.concatenate([f(o[2]) for o in O]); 
for a in K:
    for b in K:
        if a<b:
            z=f(R[a][2])@f(R[b][2]).T; i=z.argmax(1); v=np.sort(z.max(1))[::-1]
            # geometric truth: consistent scale+turn
            p,r=R[a][1],R[b][1][i]; s=np.log(r[:,2]/p[:,2]); t=(r[:,3]-p[:,3]+np.pi)%(2*np.pi)-np.pi
            best=max(range(len(p)),key=lambda k:((abs(s-s[k])<.2)&(abs(t-t[k])<.15)&(z.max(1)>.9)).sum()); I=(abs(s-s[best])<.2)&(abs(t-t[best])<.15)
            print(a[:6],b[:6],len(p),len(R[b][1]),'consistent',I.sum(),'sims',np.round(np.percentile(z.max(1)[I],[10,30,50,70,90]),3))
z=f(R[K[2]][2])@od.T; print('random best-of-%d'%len(od),np.round(np.percentile(z.max(1),[10,50,90,99]),3)); 
for th in(.9,.92,.93,.94,.95): print(th,(z>th).mean())
