import pickle,sys,glob
from PIL import Image,ImageDraw
from multiprocessing import Pool
import full,tab
tag,out,*K=sys.argv[1:]; U=pickle.load(open(f'ns_{tag}.pkl','rb')); path={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}
B={}
for f in ['done_1.csv']+glob.glob('ns0_*.csv')+glob.glob('ns1_*.csv'):
    for l in open(f):
        q=l.strip().split(',')
        if len(q)==23: B[q[0]]=q[1:5]
def job(k):
    h=U[k][0]; r,q=max(((r,q.split(':')) for r,q in enumerate(B[h]) if q),key=lambda t:float(t[1][0])); im,_,_=full.full(path[h]); im=im.convert('RGB').rotate(90*r,expand=True); im.thumbnail((346,334),Image.LANCZOS); return k,im
if __name__=='__main__':
    K=[int(k) for k in K]
    with Pool(12) as p: R=p.map(job,K)
    for s in range(0,len(R),28):
        o=Image.new('RGB',(2450,1400)); d=ImageDraw.Draw(o)
        for i,(k,im) in enumerate(R[s:s+28]):
            x,y=i%7*350,i//7*350; o.paste(im,(x,y+14)); v=[a for a in tab.info(path[U[k][0]]) if a]; d.text((x+2,y+1),f'{k} {path[U[k][0]].split(chr(92))[-2][:22]} {hex(v[0]) if v else "-"}',fill=(255,255,0))
        o.save(f'{out}{s//28}.jpg',quality=85)
