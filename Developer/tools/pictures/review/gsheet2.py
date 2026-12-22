import pickle,numpy as np
from PIL import Image,ImageDraw
R=pickle.load(open('gl.pkl','rb')); S=pickle.load(open('gs.pkl','rb')); P={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}
thr=np.sort([S[r[0]] for r in R])[::-1][8616]
g={}; U=[]
for r in sorted(R,key=lambda r:P[r[0]]):
    if S[r[0]]<thr: continue
    if r[7] in g: g[r[7]].append(r[0]); continue
    g[r[7]]=[r[0]]; U.append(r)
pickle.dump([(r[0],S[r[0]],g[r[7]]) for r in U],open('ns_g.pkl','wb')); C,K=12,8; w,h=154,144
for s in range(0,len(U),C*K):
    o=Image.new('RGB',(C*w,K*h)); d=ImageDraw.Draw(o)
    for i,r in enumerate(U[s:s+C*K]): x,y=i%C*w,i//C*h; o.paste(r[6],(x,y+12)); d.text((x+1,y),str(s+i),fill=(255,255,0))
    o.save(f'ns_g_{s//(C*K):02d}.jpg',quality=88)
print(len(U),'sheets',-(-len(U)//(C*K)),o.size)
