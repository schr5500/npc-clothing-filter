"""review sheets for pictures sharing art with a tagged one: the picture (large) and the one it shares art with (small). rev2/"""
import pickle,os,collections
from multiprocessing import Pool
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb')); O=pickle.load(open('areas.pkl','rb')); V=lambda h:T[h][1]; best=pickle.load(open('best.pkl','rb'))
read={h for g in pickle.load(open('rev/list.pkl','rb')) for h in g}
# whole copies: one look
par={}
def f(x):
    while par.setdefault(x,x)!=x: x=par[x]
    return x
import numpy as np
W=[w for w in pickle.load(open('whole.pkl','rb')) if w[2]>.985 and w[3]<6]
for o in O:
    if min(o[3][0],o[4][0])>.93: par[f(o[0])]=f(o[1])
for w in W: par[f(str(w[0]))]=f(str(w[1]))
size=lambda h:Image.open(T[h][0]).size
need={h:b[4] for h,b in best.items() if b[0]>=.05}
for o in O:
    if V(o[0]) and V(o[1]) and V(o[0])!=V(o[1]) and max(o[3][0],o[4][0])>.08:
        for a,b in((o[0],o[1]),(o[1],o[0])):
            if a not in read: need.setdefault(a,b)
G=collections.defaultdict(list)
for h in need: G[f(h)].append(h)
Gall=collections.defaultdict(list)
for h in list(par): Gall[f(h)].append(h)
L=[]; copies={}
for r,v in G.items():
    allm=Gall.get(r,v) or v; big=[h for h in allm if h in read or V(h)]
    # a copy of a picture that is read or tagged takes its tags; no look needed when that one is read
    rd=[h for h in big if h in read]
    if rd:
        for h in v: copies[h]=rd[0]
        continue
    v=sorted(set(v)|set(big),key=lambda h:-size(h)[0]*size(h)[1]); L.append(v); 
    for h in v[1:]: copies[h]=v[0]
L.sort(key=lambda v:T[v[0]][0].split('/')[-1]); print('need',len(need),'looks',len(L),'copies',len(copies))
Wd,H,S,C,R=350,300,165,3,5; N=C*R
def sheet(s):
    im=Image.new('RGB',(C*(Wd+S+8),R*(H+18)),(35,35,35)); d=ImageDraw.Draw(im)
    for n,v in enumerate(L[s*N:s*N+N]):
        x,y=n%C*(Wd+S+8),n//C*(H+18)
        for h,w,hh,xx in((v[0],Wd,H,x),(need.get(v[0]) or need.get(v[-1]),S,H,x+Wd+2)):
            if not h: continue
            p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); k=min(w/p.width,hh/p.height,3); p=p.resize((max(1,int(p.width*k)),max(1,int(p.height*k))),Image.LANCZOS); im.paste(p,(xx,y))
        d.text((x+2,y+H+1),str(s*N+n),fill='yellow',font_size=15)
    im.save(f'rev2/s_{s:03d}.jpg',quality=88)
if __name__=='__main__':
    os.makedirs('rev2',exist_ok=True); pickle.dump((L,copies,need),open('rev2/list.pkl','wb')); open('rev2/paths.txt','w').write('\n'.join(f'{i}\t{T[v[0]][0]}' for i,v in enumerate(L))); n=(len(L)+N-1)//N
    with Pool(12) as p: p.map(sheet,range(n))
    print('sheets',n)
