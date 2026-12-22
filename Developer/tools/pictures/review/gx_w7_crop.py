import pickle,full,sys
from PIL import Image
U=pickle.load(open('ns_g.pkl','rb')); path={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}
out=sys.argv[1]; o=Image.new('RGB',(2100,1400))
for i,a in enumerate(sys.argv[2:8]):
    k,b,r=(a.split(':')+['0'])[:3]; x0,y0,x1,y1=[float(v) for v in b.split(',')]
    im=full.full(path[U[int(k)][0]])[0].convert('RGB'); W,H=im.size
    c=im.crop((int(x0*W),int(y0*H),int(x1*W),int(y1*H))).rotate(90*int(r),expand=True); s=min(696/c.width,696/c.height)
    o.paste(c.resize((int(c.width*s),int(c.height*s)),Image.LANCZOS),(i%3*700,i//3*700))
o.save(out,quality=88)
