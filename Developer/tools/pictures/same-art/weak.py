import pickle
from merge1 import load,T,L
from PIL import Image,ImageDraw
F=load(); Q=[]
for n,g in enumerate(L):
    w,m,k=F[n][0]; v=T[g[0]][1]; W=v>>8&255; M=v>>16&255
    if (W&0xc0 and not w&0xc0) or (W&0x80 and not w&0x80) or (W&8 and not w&0xc8) or (M&0xc8 and not m&0xc8): Q.append((n,W,w,M,m,F[n][1]))
print(len(Q)); s=300; C=6
lv=lambda x:''.join(str(i) for i in range(8) if x>>i&1)
for p in range(0,len(Q),30):
    q=Q[p:p+30]; im=Image.new('RGB',(C*s,((len(q)-1)//C+1)*(s+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for i,(n,W,w,M,m,note) in enumerate(q):
        a=Image.open(T[L[n][0]][0]).convert('RGBA'); a=Image.alpha_composite(Image.new('RGBA',a.size,(100,100,100,255)),a).convert('RGB'); f=min((s-4)/a.width,s/a.height); a=a.resize((int(a.width*f),int(a.height*f))); x,y=i%C*s,i//C*(s+16); im.paste(a,(x,y)); d.text((x,y+s+1),f'{n} w{lv(W)}>{lv(w)} m{lv(M)}>{lv(m)}',fill='yellow',font_size=13)
    im.save(f'rev/weak{p//30}.jpg',quality=86)
for q in Q: print(q[0],lv(q[1])+'>'+lv(q[2]),lv(q[3])+'>'+lv(q[4]),q[5][:60])
