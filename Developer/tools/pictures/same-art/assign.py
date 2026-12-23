"""who has a reading of its own, who is a true copy of a read picture (pixels, caption included), who still needs a look -> have.pkl, need3.pkl"""
import pickle,csv,numpy as np,collections
from multiprocessing import Pool
from PIL import Image
from merge1 import load,lv,cs,T
L1=pickle.load(open('rev/list.pkl','rb')); L,copies,need=pickle.load(open('rev2/list.pkl','rb')); O=dict(pickle.load(open('rev2/cells.pkl','rb')))
def pic(h,wh):
    p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB').resize(wh,Image.BOX); return np.asarray(p,'f4')
def same(ab):
    a,b=ab
    if a==b: return 0.
    A,B=Image.open(T[a][0]).size,Image.open(T[b][0]).size
    if abs(np.log((A[0]/A[1])/(B[0]/B[1])))>.03: return 99.
    wh=min(A,B); k=min(1,256/max(wh)); wh=(max(8,round(wh[0]*k)),max(8,round(wh[1]*k))); d=abs(pic(a,wh)-pic(b,wh)).mean(2); d=d-min(np.median(d),12); s=max(4,max(wh)//24); h,w=d.shape; d=d[:h//s*s,:w//s*s].reshape(h//s,s,w//s,s).mean((1,3)); return float(d.max())
if __name__=='__main__':
    F=load(); ov={int(r['n']):r for r in csv.DictReader(open('over.csv'))}; have={}
    for n,g in enumerate(L1):
        t=F[n][0] if n not in ov else (lv(ov[n]['w']),lv(ov[n]['m']),cs(ov[n]['cats'])); have[g[0]]=(*t,None,'1' if len(F[n])<3 else F[n][2],F[n][1],'r1')
    R=[]
    for k in range(9): R+=[dict(r,k=k) for r in csv.DictReader(open(f'rev2/tags_{k}.csv',encoding='utf8'))]
    amb=0
    for r in R:
        n=int(r['n']); 
        if r['k']==7: h=L[n][0]
        else:
            c=O[n]; h=c[0][2]
        if h in have: continue
        have[h]=(lv(r['w']),lv(r['m']),cs(r['cats']),r['words'] or '',r['sure'],r['note'],'r2')
    todo=set(need)|{h for g in L1 for h in g}|{h for v in L for h in v}; todo-=set(have); C=[]
    src={}
    for g in L1:
        for h in g[1:]: src.setdefault(h,[]).append(g[0])
    for v in L:
        for h in v: src.setdefault(h,[]).extend([x for x in v if x in have])
    for h,c in copies.items(): src.setdefault(h,[]).append(c)
    pairs=[(h,s) for h in todo for s in dict.fromkeys(src.get(h,[])) if s in have]
    with Pool(12) as p: D=p.map(same,pairs,16)
    best={}
    for (h,s),d in zip(pairs,D):
        if h not in best or d<best[h][0]: best[h]=(d,s)
    d=np.array([b[0] for b in best.values()]); print('read',len(have),'left',len(todo),'with a source',len(best),np.round(np.percentile(d,[10,25,50,75,90]),1)); print(np.histogram(d,[0,4,8,12,16,20,25,30,40,60,100,256]))
    pickle.dump((have,best,todo),open('have.pkl','wb'))
