"""gbig.py OUT.jpg IDX[:ROT] ... : up to 6 pictures of ns_g enlarged on one sheet; ROT = quarter turns anticlockwise"""
import pickle,sys
from PIL import Image,ImageDraw
import full,tab
out,*K=sys.argv[1:]; U=pickle.load(open('ns_g.pkl','rb')); path={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}
o=Image.new('RGB',(2100,1430)); d=ImageDraw.Draw(o)
for i,k in enumerate(K[:6]):
    k,r=(k.split(':')+['0'])[:2]; im,_,_=full.full(path[U[int(k)][0]]); im=im.convert('RGB').rotate(90*int(r),expand=True); im.thumbnail((696,698),Image.LANCZOS)
    x,y=i%3*700,i//3*715; o.paste(im,(x,y+14)); d.text((x+2,y+1),k,fill=(255,255,0))
o.save(out,quality=88)
