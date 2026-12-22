import glob,pickle,sys
import numpy as np
from PIL import Image,ImageDraw
from multiprocessing import Pool
import full
lo,hi=float(sys.argv[1]),float(sys.argv[2]); tag=sys.argv[3]; I=(0,2,3,4,5,6,11,13,14,16,17)
path={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}
def job(a):
    h,b=a; r,q=max(((r,q.split(':')) for r,q in enumerate(b) if q),key=lambda t:float(t[1][0]))
    try:
        im,_,_=full.full(path[h]); im=im.convert('RGB')
        if max(im.size)>1024: im.thumbnail((1024,1024),Image.BOX)
        x,y,t=map(int,q[1:]); im=im.crop((x,y,min(im.width,x+t),min(im.height,y+t))).rotate(90*r,expand=True); im.thumbnail((186,166),Image.BOX)
        g=np.asarray(im.convert('L').resize((9,8)),int); return h,float(q[0]),im,(g[:,1:]>g[:,:-1]).tobytes()
    except Exception: return None
if __name__=='__main__':
    B={}
    for f in ['done_1.csv']+glob.glob('ns0_*.csv')+glob.glob('ns1_*.csv'):
        for l in open(f):
            q=l.strip().split(',')
            if len(q)==23: B[q[0]]=(q[1:5],[float(x) for x in q[5:]])
    L=[(h,v[0]) for h,v in B.items() if lo<=max(v[1][i] for i in I)<hi]; L.sort(key=lambda a:path[a[0]])
    with Pool(12) as p: R=[r for r in p.map(job,L,chunksize=8) if r]
    seen={}; U=[]
    for r in R:
        if r[3] in seen: seen[r[3]].append(r[0])
        else: seen[r[3]]=[r[0]]; U.append(r)
    pickle.dump([(u[0],u[1],seen[u[3]]) for u in U],open(f'ns_{tag}.pkl','wb')); C,K=13,8
    for s in range(0,len(U),C*K):
        o=Image.new('RGB',(C*190,K*180)); d=ImageDraw.Draw(o)
        for i,u in enumerate(U[s:s+C*K]): x,y=i%C*190,i//C*180; o.paste(u[2],(x,y+12)); d.text((x+2,y),str(s+i),fill=(255,255,0))
        o.save(f'ns_{tag}_{s//(C*K)}.jpg',quality=82)
    print(len(L),len(U),'sheets',-(-len(U)//(C*K)))
