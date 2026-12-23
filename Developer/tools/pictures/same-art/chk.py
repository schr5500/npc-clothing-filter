"""sheets of every look whose tags are new or changed, with the new tags under it: chk/s_NN.jpg, chk/paths.txt"""
import pickle
from multiprocessing import Pool
from PIL import Image,ImageDraw
from collections import defaultdict
T=pickle.load(open('tags.pkl','rb')); F=pickle.load(open('final3.pkl','rb')); G=pickle.load(open('keys.pkl','rb')); lv=lambda x:' '.join(str(i) for i in range(8) if x>>i&1)
def cap(v): return f"w {lv(v>>8&255)} | m {lv(v>>16&255)} | "+' '.join(n for i,n in enumerate(['hug','kiss','sexual','hint']) if v>>i&1)
W,H,C,N=330,250,6,30
def sheet(a):
    s,L=a; im=Image.new('RGB',(C*W,5*(H+30)),(35,35,35)); d=ImageDraw.Draw(im)
    for j,(n,h) in enumerate(L):
        p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); f=min((W-6)/p.width,H/p.height,3); p=p.resize((max(1,int(p.width*f)),max(1,int(p.height*f))),Image.LANCZOS); x,y=j%C*W,j//C*(H+30); im.paste(p,(x,y)); d.text((x+2,y+H),f'{n}\n{cap(F[h])}',fill='yellow',font_size=12)
    im.save(f'chk/s_{s:02d}.jpg',quality=88)
if __name__=='__main__':
    K={k:h for h,ks in G.items() for k in ks}; rep={}
    for l in open('../../../Research175/source/fixtures/same_art.txt'):
        g=[K[int(k,16)] for k in l.split()]; b=max(g,key=lambda h:Image.open(T[h][0]).size[0])
        for h in g: rep[h]=b
    ch=[h for h in F if (F[h]^T[h][1])&0xc8c80f]          # what the filters mostly turn on: acts, hints, bra, underwear, nudity
    L=sorted({rep.get(h,h) for h in ch if h in G or F[h]==0},key=lambda h:T[h][0].split('/')[-1]); pickle.dump(L,open('chk/list.pkl','wb'))
    open('chk/paths.txt','w').write('\n'.join(f'{n}\t{T[h][0]}' for n,h in enumerate(L))); E=list(enumerate(L))
    with Pool(12) as p: p.map(sheet,[(i//N,E[i:i+N]) for i in range(0,len(E),N)])
    print('changed',len(ch),'looks',len(L),'sheets',(len(L)+N-1)//N)
