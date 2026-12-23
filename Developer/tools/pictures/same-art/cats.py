"""sheets of every picture tagged sexual or hint (and women 6/7 without either), numbered: c_<kind>_<k>.jpg, cats.pkl"""
import pickle,sys
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb')); S='C:/NPC-Work/work/pw/'
K={'sex':[h for h in sorted(T) if T[h][1]&4],'hint':[h for h in sorted(T) if T[h][1]&12==8]}
K['bare']=[h for h in sorted(T) if T[h][1]>>8&0xc0 and not T[h][1]&12]
print({k:len(v) for k,v in K.items()}); 
# near copies side by side: order by a tiny grey picture's leading bits
import numpy as np
def sig(h):
    a=np.asarray(Image.open(T[h][0]).convert('RGB').convert('L').resize((8,8),Image.BOX),float).ravel(); a-=a.mean(); return a/(np.linalg.norm(a)+1e-6)
G={}
for k,v in K.items():
    A=np.stack([sig(h) for h in v]); left=set(range(len(v))); g=[]
    while left:
        i=min(left); m=[j for j in left if A[i]@A[j]>.985]; g.append([v[j] for j in sorted(m)] or [v[i]]); left-=set(m)|{i}
    G[k]=g; print(k,len(v),'looks',len(g))
pickle.dump(G,open('cats.pkl','wb'))
W,H,C,R=190,190,10,7
for k,g in G.items():
    for s in range(0,len(g),C*R):
        im=Image.new('RGB',(C*W,R*(H+13)),(35,35,35)); d=ImageDraw.Draw(im)
        for n,q in enumerate(g[s:s+C*R]):
            p=Image.open(T[q[0]][0]); p=p.convert('RGBA'); bg=Image.new('RGBA',p.size,(90,90,90,255)); p=Image.alpha_composite(bg,p).convert('RGB'); p.thumbnail((W-4,H)); x,y=n%C*W,n//C*(H+13); im.paste(p,(x,y)); d.text((x,y+H),f'{s+n} {T[q[0]][1]:06x} x{len(q)}',fill='yellow')
        im.save(S+f'c_{k}_{s//(C*R)}.jpg',quality=85)
