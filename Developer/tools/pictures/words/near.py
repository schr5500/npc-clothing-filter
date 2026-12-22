import pickle,csv,json,numpy as np
from PIL import Image,ImageDraw
R=pickle.load(open('dh.pkl','rb')); O=json.load(open('hits3.json',encoding='utf8'))
T=list(csv.DictReader(open('tags.csv',encoding='utf8'))); th={r['hash'] for r in T}
A=np.frombuffer(b''.join(r[1] for r in R),np.uint8).reshape(len(R),64); pc=np.unpackbits(np.arange(256,dtype=np.uint8)[:,None],axis=1).sum(1)
at={r[0][-20:-4]:i for i,r in enumerate(R)}; out={}
for t in T:
    i=at[t['hash']]
    if R[i][2]<8: continue
    d=pc[A^A[i]].sum(1)
    for j in np.nonzero(d<=48)[0]:
        h=R[j][0][-20:-4]
        if h not in th and R[j][2]>8 and (h not in out or out[h][1]>d[j]): out[h]=(R[j][0],int(d[j]),t['hash'])
L=sorted(out.items(),key=lambda x:x[1][1]); print(len(L)); json.dump(L,open('near.json','w'))
W=150;C=12;src={r['hash']:R[at[r['hash']]][0] for r in T}
for s in range(0,min(len(L),192),48):
    I=Image.new('RGB',(C*W,8*W),(40,0,60)); d=ImageDraw.Draw(I)
    for j,(h,(p,x,t)) in enumerate(L[s:s+48]):
        for q,(pp,l) in enumerate(((src[t],'tagged'),(p,'%d d%d'%(s+j,x)))):
            a=Image.open(pp).convert('RGB'); a.thumbnail((W-2,W-2)); X,Y=j%C*W,(j//C*2+q)*W; I.paste(a,(X,Y)); d.rectangle((X,Y,X+50,Y+11),fill=(0,0,0)); d.text((X+1,Y),l,fill=(255,255,0))
    I.save('near%d.jpg'%(s//48),quality=85)
