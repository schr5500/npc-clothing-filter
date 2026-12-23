"""whole-picture likeness: 24x24 thumbnail in grey + colour -> th.npz"""
import pickle,numpy as np,time
from multiprocessing import Pool
from PIL import Image
T=pickle.load(open('tags.pkl','rb')); L=sorted(T)
def one(h):
    im=Image.open(T[h][0]); a=None
    if im.mode in('RGBA','LA','P'): im=im.convert('RGBA'); bg=Image.new('RGBA',im.size,(128,128,128,255)); im=Image.alpha_composite(bg,im)
    w=im.size; return np.asarray(im.convert('RGB').resize((24,24),Image.BOX)),w
if __name__=='__main__':
    t=time.time()
    with Pool(10) as p: R=p.map(one,L,64)
    np.savez('th.npz',h=np.array(L),t=np.stack([r[0] for r in R]),w=np.array([r[1] for r in R])); print(len(L),'%.0fs'%(time.time()-t))
