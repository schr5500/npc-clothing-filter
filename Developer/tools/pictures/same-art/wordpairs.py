"""pictures that share a piece of art, but only one has the word written on it tagged: wp_N.jpg"""
import pickle,glob
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb')); F=pickle.load(open('final7.pkl','rb')); G=pickle.load(open('keys.pkl','rb')); O=[]
for f in ['areas.pkl',*glob.glob('b_*.pkl')]: O+=pickle.load(open(f,'rb'))
B={}
for o in O:
    for a,b,sa,sb in((o[0],o[1],o[3],o[4]),(o[1],o[0],o[4],o[3])):
        m=F[a]>>4&15&~(F[b]>>4&15)
        if m and max(sa[0],sb[0])>.12 and o[2]>=8:
            k=(b,m)
            if k not in B or B[k][1]<sa[0]: B[k]=(a,sa[0],sb[0])
Q=sorted(((b,m,*v) for (b,m),v in B.items()),key=lambda q:(q[2],q[0])); print(len(Q),len({q[0] for q in Q})); pickle.dump(Q,open('wp.pkl','wb'))
W,H,C=320,240,6
for s in range(0,len(Q),15):
    im=Image.new('RGB',(C*W,5*(H+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for j,(b,m,a,x,y) in enumerate(Q[s:s+15]):
        for z,h in enumerate((a,b)):
            p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); f=min((W-4)/p.width,H/p.height,3); p=p.resize((max(1,int(p.width*f)),max(1,int(p.height*f))),Image.LANCZOS); X,Y=(j%3*2+z)*W,j//3*(H+16); im.paste(p,(X,Y)); d.text((X,Y+H),f"{s+j} {'has' if not z else 'lacks'} word {m:x}  {x if not z else y:.2f}",fill='yellow',font_size=12)
    im.save(f'chk/wp_{s//15:02d}.jpg',quality=88)
