import sys; from base import *; from PIL import Image,ImageDraw,ImageFont
TXT,H,T=load(); F=ImageFont.truetype('arial.ttf',18)
def sheet(items,out,C=5,Rw=3,W=400,Ht=400):
    I=Image.new('RGB',(C*W,Rw*Ht),(60,0,80)); d=ImageDraw.Draw(I)
    for j,(p,l) in enumerate(items):
        a=Image.open(p); 
        if a.mode=='RGBA':
            b=Image.new('RGB',a.size,(120,120,160)); al=a.getchannel('A'); b.paste(a.convert('RGB'),(0,0),al); 
            a=b if al.getextrema()[1]>30 else a.convert('RGB')
        a=a.convert('RGB'); s=min((W-6)/a.width,(Ht-26)/a.height); a=a.resize((max(1,int(a.width*s)),max(1,int(a.height*s))),Image.LANCZOS)
        X,Y=j%C*W,j//C*Ht; I.paste(a,(X,Y+22)); d.text((X+2,Y),l,fill=(255,255,0),font=F)
    I.save(out,quality=88)
if __name__=='__main__':
    L=[(H[r['hash']][0],'%d w%s h%s c%.2f'%(i,r['words'],r['hint'],float(r['clear']))) for i,r in enumerate(T) if r['hash'] in H]
    print(len(L))
    for s in range(0,len(L),15): sheet(L[s:s+15],'t%02d.jpg'%(s//15))
