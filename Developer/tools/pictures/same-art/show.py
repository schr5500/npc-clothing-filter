"""show.py out.jpg pairs.pkl from n : pairs side by side, with the shared part framed"""
import sys,pickle
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb'))
def draw(R,o,S=300,cols=3):
    im=Image.new('RGB',(cols*(2*S+14),((len(R)-1)//cols+1)*(S+22)),(40,40,40)); dr=ImageDraw.Draw(im)
    for k,(a,b,n,ba,bb,s,t) in enumerate(R):
        x0,y0=k%cols*(2*S+14),k//cols*(S+22)
        for h,bx,x in((a,ba,x0),(b,bb,x0+S+4)):
            q=Image.open(T[h][0]).convert('RGB'); w=q.size; q.thumbnail((S,S)); f=q.width/w[0]; im.paste(q,(x,y0)); dr.rectangle([x+bx[0]*f,y0+bx[1]*f,x+bx[2]*f,y0+bx[3]*f],outline='lime',width=2)
        dr.text((x0,y0+S+4),f'{k} {a[:8]} {T[a][1]:06x} | {b[:8]} {T[b][1]:06x} n={n} x{s:.2f} {t*57:.0f}',fill='white')
    im.save(o,quality=88)
if __name__=='__main__':
    R=pickle.load(open(sys.argv[2],'rb')); draw(sorted(R,key=lambda r:r[2])[int(sys.argv[3]):][:int(sys.argv[4])],sys.argv[1])
