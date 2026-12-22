import sys,pickle
from PIL import Image,ImageDraw
import full
U=pickle.load(open('ns_g.pkl','rb')); path={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}
o=Image.new('RGB',(2100,1430)); d=ImageDraw.Draw(o)
for i,a in enumerate(sys.argv[2:8]):
    k,x0,y0,x1,y1,r=a.split(':'); im,_,_=full.full(path[U[int(k)][0]]); im=im.convert('RGB'); W,H=im.size
    im=im.crop((int(float(x0)*W),int(float(y0)*H),int(float(x1)*W),int(float(y1)*H))).rotate(90*int(r),expand=True)
    s=min(696/im.width,698/im.height); im=im.resize((int(im.width*s),int(im.height*s)),Image.LANCZOS)
    o.paste(im,(i%3*700,i//3*715+14)); d.text((i%3*700+2,i//3*715+1),a,fill=(255,255,0))
o.save(sys.argv[1],quality=88)
