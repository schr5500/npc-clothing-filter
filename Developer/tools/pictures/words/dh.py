import sys,glob,os,numpy as np
from PIL import Image
from multiprocessing import Pool
def f(p):
    try:
        a=Image.open(p); w,h=a.size
        g=np.asarray(a.convert('RGB').convert('L').resize((33,16),Image.BOX if min(w,h)>33 else Image.BILINEAR),dtype=np.int16)
        return p,np.packbits(g[:,1:]>g[:,:-1]+1).tobytes(),float(g.std())
    except Exception as e: return p,b'',0.
if __name__=='__main__':
    P=[l.split('\t')[0].strip() for q in sorted(glob.glob('*.lst')) for l in open(q,encoding='utf-8-sig') if l.strip()]
    with Pool(12) as pool: R=pool.map(f,P,chunksize=200)
    import pickle; pickle.dump(R,open('dh.pkl','wb')); print(len(R),sum(1 for r in R if not r[1]))
