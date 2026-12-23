"""groups of 'the same art' whose members are not the same picture (another caption, card or name) -> var.pkl, chk/va_N.jpg"""
import pickle,collections,numpy as np
from multiprocessing import Pool
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb'))
def load(h):
    p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('L'); return p
def diff(q):
    a,b=load(q[0]),load(q[1]); s=min(a.width,b.width,256); r=max(8,int(s*a.height/a.width)); f=abs(a.width/a.height-b.width/b.height)/(a.width/a.height)
    if f>.03: return q,99.
    x,y=(np.asarray(p.resize((s,r),Image.BOX),'f4') for p in(a,b)); y=(y-y.mean())/(y.std()+1)*(x.std()+1)+x.mean(); d=abs(x-y); k=max(4,s//24); d=d[:d.shape[0]//k*k,:d.shape[1]//k*k].reshape(d.shape[0]//k,k,d.shape[1]//k,k).mean((1,3))
    return q,float(np.sort(d.ravel())[-6:].mean())
if __name__=='__main__':
    G=pickle.load(open('keys.pkl','rb')); K={k:h for h,ks in G.items() for k in ks}; Q=[]
    for l in open('chk/same_art_before.txt'):
        g=[K[int(k,16)] for k in l.split() if int(k,16) in K]
        if len(g)>1: b=max(g,key=lambda h:Image.open(T[h][0]).size[0]); Q+=[(b,h) for h in g if h!=b]
    with Pool(12) as p: R=p.map(diff,Q,8)
    v=np.array([d for _,d in R]); print(len(R),np.percentile(v,[5,25,50,75,90,95]),{t:int((v>t).sum()) for t in(15,20,25,30,40,60)}); pickle.dump(sorted(R,key=lambda r:r[1]),open('var.pkl','wb'))
