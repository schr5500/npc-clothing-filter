"""gsel.py : print-like pictures (posters, signs, covers) not tagged and not yet looked at -> gl.pkl"""
import glob,pickle,re,collections,numpy as np; import full,tab
from PIL import Image
from multiprocessing import Pool
path={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}; prof={x[0][-20:-4]:x for x in pickle.load(open('prof.pkl','rb'))}
def job(h):
    try:
        im,_,_=full.full(path[h]); im=im.convert('RGB'); s=im.size; im.thumbnail((512,512),Image.BOX); a=np.asarray(im,np.int16); g=a.mean(2)
        gx=np.abs(np.diff(g,axis=1)); gy=np.abs(np.diff(g,axis=0)); flat=((gx[:-1]<3)&(gy[:,:-1]<3)).mean(); hard=((gx[:-1]>40)|(gy[:,:-1]>40)).mean()
        c=a.max(2)-a.min(2); t=im.copy(); t.thumbnail((150,130),Image.LANCZOS); q=np.asarray(t.convert('L').resize((9,8)),int)
        return h,s,float(flat),float(hard),float(c.mean()),float(g.std()),t,(q[:,1:]>q[:,:-1]).tobytes()
    except Exception: return None
if __name__=='__main__':
    seen=set()
    for t in 'ab':
        for u in pickle.load(open(f'ns_{t}.pkl','rb')): seen|=set(u[2])
    scanned=set()
    for f in ['done_1.csv']+glob.glob('ns0_*.csv')+glob.glob('ns1_*.csv'):
        for l in open(f): scanned.add(l.split(',')[0])
    L=[h for h in scanned if h in path and h not in seen and not any(tab.info(path[h]))]; print(len(scanned),len(L),flush=True)
    with Pool(16) as p: R=[r for r in p.imap_unordered(job,L,chunksize=32) if r]
    pickle.dump(R,open('gl.pkl','wb')); print(len(R))
