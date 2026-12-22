from base import *; from PIL import Image; from multiprocessing import Pool; import pickle
def f(p):
    try:
        a=Image.open(p); w,h=a.size; c=0; s=0
        if a.mode=='RGBA':
            g=a.getchannel('A').histogram(); c=sum(g[:16])/sum(g)
        return p,a.mode,w,h,c
    except Exception as e: return p,'ERR',0,0,0
if __name__=='__main__':
    TXT,H,T=load(); P=sorted(TXT)
    with Pool(4) as pool: R=pool.map(f,P,chunksize=300)
    pickle.dump(R,open('prof.pkl','wb'))
    import collections
    print(collections.Counter(r[1] for r in R)); 
    for lo in (0,64,128,256,512,1024,2048): print('max>=',lo,sum(max(r[2],r[3])>=lo for r in R),'empty',sum(max(r[2],r[3])>=lo and not TXT[r[0]] for r in R),'clear>=.05',sum(max(r[2],r[3])>=lo and r[4]>=.05 for r in R))
    import collections; print(collections.Counter(max(r[2],r[3]) for r in R).most_common(12))
