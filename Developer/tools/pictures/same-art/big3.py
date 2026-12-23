import pickle
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb')); L=pickle.load(open('rev3_list.pkl','rb')); W,H,C,R=370,330,5,4
for s in range(0,len(L),20):
    im=Image.new('RGB',(C*W,R*(H+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for n,h in enumerate(L[s:s+20]):
        p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); f=min((W-6)/p.width,H/p.height,3); p=p.resize((max(1,int(p.width*f)),max(1,int(p.height*f))),Image.LANCZOS); x,y=n%C*W,n//C*(H+16); im.paste(p,(x,y)); d.text((x+2,y+H+1),str(s+n),fill='yellow',font_size=14)
    im.save(f'rev3/s_{s//20:02d}.jpg',quality=88)
open('rev3/paths.txt','w').write('\n'.join(f'{i}\t{T[h][0]}' for i,h in enumerate(L))); print(len(L),(len(L)+19)//20)
