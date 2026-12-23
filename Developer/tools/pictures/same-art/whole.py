"""tagged picture x every picture: whole-picture copies by thumbnail -> whole.pkl [(a,b,corr,diff)]"""
import numpy as np,pickle,collections,torch
torch.set_num_threads(8); T=pickle.load(open('tags.pkl','rb')); z=np.load('th.npz'); h=z['h']; t=z['t'].astype('f4').reshape(len(h),-1); w=z['w']
s=t.std(1); X=torch.from_numpy(t-t.mean(1,keepdims=True)); X=X/X.norm(dim=1,keepdim=True).clamp_min(1e-3); tag=np.array([T[x][1]!=0 for x in h])&(s>6); q=np.nonzero(tag)[0]; out=[]
for i in range(0,len(q),500):
    c=(X[q[i:i+500]]@X.T).numpy(); a,b=np.nonzero(c>.95)
    for x,y in zip(a,b):
        j=q[i+x]
        if j==y or (tag[y] and y<j): continue
        ra,rb=w[j][0]/w[j][1],w[y][0]/w[y][1]
        out.append((h[j],h[y],float(c[x,y]),float(abs(t[j]-t[y]).mean()),float(ra/rb)))
print('tagged',len(q),'pairs',len(out)); pickle.dump(out,open('whole.pkl','wb'))
for lo in(.95,.97,.98,.99,.995): 
    P=[p for p in out if p[2]>=lo]; print(lo,len(P),'other untagged',sum(T[p[1]][1]==0 for p in P),'different',sum(T[p[0]][1]!=T[p[1]][1] and T[p[1]][1]!=0 for p in P))
