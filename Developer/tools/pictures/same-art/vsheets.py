import csv,os,pickle
from multiprocessing import Pool
from PIL import Image,ImageDraw
import numpy as np
R=[(i,int(f)) for i,f in csv.reader(open('vid/shots.csv')) if os.path.exists(f'vid/f/{i}_{f}.jpg')]
W,H,C,Rw=320,184,5,6; N=C*Rw
def sm(r): a=np.asarray(Image.open(f'vid/f/{r[0]}_{r[1]}.jpg').resize((32,18),Image.BOX),'f4'); return a
def sheet(a):
    s,L=a; im=Image.new('RGB',(C*W,Rw*(H+15)),(35,35,35)); d=ImageDraw.Draw(im)
    for k,(n,r) in enumerate(L):
        p=Image.open(f'vid/f/{r[0]}_{r[1]}.jpg'); p.thumbnail((W-4,H)); x,y=k%C*W,k//C*(H+15); im.paste(p,(x,y)); d.text((x+2,y+H),str(n),fill='yellow',font_size=13)
    im.save(f'vid/s_{s:03d}.jpg',quality=86)
if __name__=='__main__':
    with Pool(12) as p: A=np.stack(p.map(sm,R,64)).reshape(len(R),-1)
    # the same picture in several videos (intros, logos, repeated ads): one look
    keep=[]; same={}; std=A.std(1); B=np.zeros((len(R),A.shape[1]//4),'f4'); Q=A.reshape(len(R),18,32,3).reshape(len(R),9,2,16,2,3).mean((2,4)).reshape(len(R),-1)
    for i in range(len(R)):
        if std[i]<6: same[i]=None; continue
        if keep:
            m=len(keep); c=np.nonzero(abs(B[:m,::12]-Q[i,::12]).mean(1)<9)[0]; d=abs(A[np.array(keep)[c]]-A[i]).mean(1) if len(c) else np.array([99.]); j=int(d.argmin())
            if d[j]<3.5: same[i]=keep[c[j]]; continue
        B[len(keep)]=Q[i]; keep.append(i)
    L=[(n,R[i]) for n,i in enumerate(keep)]; pickle.dump((R,keep,same),open('vid/list.pkl','wb')); S=[(s//N,L[s:s+N]) for s in range(0,len(L),N)]
    open('vid/paths.txt','w').write('\n'.join(f'{n}\t{i}\t{f}\tvid/f/{i}_{f}.jpg' for n,(i,f) in L))
    with Pool(12) as p: p.map(sheet,S)
    print('frames',len(R),'looks',len(keep),'sheets',len(S))
