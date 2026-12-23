"""area.py k n : for every matched pair, how much of each picture is truly the same art (pixels compared after laying one over the other)"""
import sys,pickle,glob,numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter,map_coordinates,zoom
k,n=map(int,sys.argv[1:]); T=pickle.load(open('tags.pkl','rb')); R=pickle.load(open('fits2.pkl','rb'))[k::n]; C={}
def load(h):
    if h not in C:
        if len(C)>400: C.clear()
        im=Image.open(T[h][0]).convert('RGBA'); a=np.asarray(im.getchannel('A'),'f4')/255; g=np.asarray(im.convert('RGB').convert('L'),'f4')
        # an alpha that is not a cut-out (opaque look) is ignored by features only when mean is tiny
        if a.min()<.9 and a.mean()>.02: g=g*a+128*(1-a)
        C[h]=g
    return C[h]
def share(ga,gb,fit,S=160):
    """share of picture a that also shows in b; fit maps a's points to b's"""
    H,W=ga.shape; f=min(1.,S/max(H,W)); h,w=max(8,round(H*f)),max(8,round(W*f)); y,x=np.mgrid[0:h,0:w]; X=(x+.5)/w*W-.5; Y=(y+.5)/h*H-.5
    A,B,tx,ty=fit; s=np.hypot(A,B); u=A*X-B*Y+tx; v=B*X+A*Y+ty
    sa=max(1.,1/f,1/max(s,1e-3)); sb=max(1.,s/f,s) # blur both to the same detail
    a=map_coordinates(uniform_filter(ga,max(1,round(sa))),[Y,X],order=1,mode='nearest'); b=map_coordinates(uniform_filter(gb,max(1,round(sb))),[v,u],order=1,mode='nearest')
    inn=((u>=-1)&(u<=gb.shape[1])&(v>=-1)&(v<=gb.shape[0])).astype('f4'); z=9; U=lambda q:uniform_filter(q,z)
    ma,mb=U(a),U(b); va,vb=U(a*a)-ma**2,U(b*b)-mb**2; c=(U(a*b)-ma*mb)/np.sqrt(np.maximum(va*vb,1e-3)); tex=va>16
    ok=(c>.6)&(inn>.5)&tex; return float(ok.sum()/max(1,tex.sum())),float(ok.sum()/ok.size),float(tex.mean())
out=[]
for r in R:
    a,b,num=r[0],r[1],r[2]; A,B,tx,ty=r[7]; ga,gb=load(a),load(b)
    # points of pictures of 193 to 256 pixels were stored at twice their place
    if 192<max(ga.shape)<=256: A,B=2*A,2*B
    if 192<max(gb.shape)<=256: A,B,tx,ty=A/2,B/2,tx/2,ty/2
    d=A*A+B*B
    if d<1e-4: continue
    inv=(A/d,-B/d,-(A*tx+B*ty)/d,(B*tx-A*ty)/d)
    out.append((a,b,num,share(ga,gb,(A,B,tx,ty)),share(gb,ga,inv),float(np.sqrt(d)),r[6],(A,B,tx,ty)))
pickle.dump(out,open(f'b_{k}.pkl','wb'))
