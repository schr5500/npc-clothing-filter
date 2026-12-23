import pickle,sys
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb')); W=pickle.load(open('whole.pkl','rb')); S='C:/NPC-Work/work/pw/'
def sheet(P,o,s=118,cols=8):
    im=Image.new('RGB',(cols*(2*s+8),((len(P)-1)//cols+1)*(s+14)),(35,35,35)); d=ImageDraw.Draw(im)
    for k,(a,b,c,df,ar) in enumerate(P):
        x,y=k%cols*(2*s+8),k//cols*(s+14)
        for h,xx in((a,x),(b,x+s+1)):
            p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); p.thumbnail((s,s)); im.paste(p,(xx,y))
        d.text((x,y+s),f'{k} {T[a][1]:06x}>{T[b][1]:06x} {c:.3f} {df:.0f}',fill='yellow')
    im.save(S+o,quality=85)
U=sorted((p for p in W if T[p[1]][1]==0),key=lambda p:-p[2]); print(len(U)); [sheet(U[i:i+104],f'wu{i//104}.jpg') for i in range(0,len(U),104)]
sheet(sorted((p for p in W if T[p[1]][1] and T[p[1]][1]!=T[p[0]][1]),key=lambda p:-p[2]),'wd.jpg')
