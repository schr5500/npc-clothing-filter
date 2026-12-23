"""which picture is really in each cell of rev2's sheets (found from the pixels) -> rev2/cells.pkl {n:(hash,diff,second)}"""
import pickle,numpy as np,collections
from multiprocessing import Pool
from PIL import Image
T=pickle.load(open('tags.pkl','rb')); L,copies,need=pickle.load(open('rev2/list.pkl','rb')); z=np.load('th.npz'); pos={h:i for i,h in enumerate(z['h'])}
cand=sorted({h for v in L for h in v}|set(need)); main={h:i for i,v in enumerate(L) for h in v}
Wd,H,S,C,R=350,300,165,3,5; N=15; by=collections.defaultdict(list)
for h in cand:
    im=z['w'][pos[h]]; k=min(Wd/im[0],H/im[1],3); by[max(1,int(im[0]*k)),max(1,int(im[1]*k))].append(h)
# thumbnails on the sheet's own grey
def th(h):
    p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); return np.asarray(p.resize((24,24),Image.BOX),'f4').ravel()
def sheet(a):
    s,TH=a; im=Image.open(f'rev2/s_{s:03d}.jpg'); out=[]
    for n in range(N):
        i=s*N+n
        if i>=len(L): break
        x,y=n%C*(Wd+S+8),n//C*(H+18); r=[]
        for (w,h),(hs,M) in TH.items():
            q=np.asarray(im.crop((x,y,x+w,y+h)).resize((24,24),Image.BOX),'f4').ravel(); d=abs(M-q).mean(1)
            bg=np.asarray(im.crop((x,y,x+Wd,y+H)),'f4').copy(); bg[:h,:w]=35; pen=float((abs(bg-35).mean(2)>12).mean())*60 # picture parts outside this size
            r+=[(float(e)+pen,abs(main.get(g,9999)-i)>12,g) for e,g in zip(d,hs) if e<25]
        r.sort(); out.append((i,r[:4]))
    return out
if __name__=='__main__':
    with Pool(14) as p:
        A=dict(zip(cand,p.map(th,cand,32))); TH={k:(v,np.stack([A[h] for h in v])) for k,v in by.items()}; O=[x for o in p.imap(sheet,[(s,TH) for s in range((len(L)+14)//15)],4) for x in o]
    pickle.dump(O,open('rev2/cells.pkl','wb')); d=[r[0][0] if r else 99 for i,r in O]; print(len(O),'sizes',len(by),np.round(np.percentile(d,[50,90,99,99.9,100]),2))
    print('worst',[(i,[(round(a,1),g[:6],main.get(g)) for a,_,g in r[:3]]) for i,r in O if not r or r[0][0]>4][:10])
    seen={r[0][2] for i,r in O if r}; sh=collections.Counter(main[r[0][2]]-i for i,r in O if r and r[0][2] in main); print('shift',sh.most_common(12)); print('distinct shown',len(seen))
