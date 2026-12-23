"""big review sheets (20 a sheet, no current tags shown): rev/s_<k>.jpg, rev/list.pkl [hashes of a look]"""
import pickle
from multiprocessing import Pool
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb')); G=pickle.load(open('cats.pkl','rb')); L=sorted((g for v in G.values() for g in v),key=lambda g:T[g[0]][0].split('/')[-1])
W,H,C,R=370,330,5,4
def sheet(s):
    im=Image.new('RGB',(C*W,R*(H+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for n,q in enumerate(L[s*20:s*20+20]):
        p=Image.open(T[q[0]][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); f=min((W-6)/p.width,H/p.height,2); p=p.resize((int(p.width*f),int(p.height*f)),Image.LANCZOS)
        x,y=n%C*W,n//C*(H+16); im.paste(p,(x,y)); d.text((x+2,y+H+1),str(s*20+n),fill='yellow',font_size=14)
    im.save(f'rev/s_{s:02d}.jpg',quality=88)
if __name__=='__main__':
    pickle.dump(L,open('rev/list.pkl','wb')); open('rev/paths.txt','w').write('\n'.join(f'{i}\t{T[g[0]][0]}' for i,g in enumerate(L))); n=(len(L)+19)//20
    with Pool(8) as p: p.map(sheet,range(n))
    print(len(L),n)
