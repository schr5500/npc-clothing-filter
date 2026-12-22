import sys,json; sys.path.insert(0,'.'); from reel import *; from PIL import Image,ImageDraw
out=sys.argv[1]; L=[]
for a in sys.argv[2:]:
    v,fs=a.split(':'); fs=[int(x) for x in fs.split(',')]; r=json.load(open('r_%s.json'%v)); W,H=r['size']
    for i,p in decode(v,max(fs),True):
        if i in fs:
            m=rgb(p); d=ImageDraw.Draw(m); q=m.width/W; B=r['f'].get(str(i),[]); print(v,i,B)
            for b,x0,y0,x1,y1 in B: d.rectangle([x0*q,y0*q,x1*q,y1*q],outline=(255,0,0),width=2)
            if B: y0=max(0,int(min(b[2] for b in B)*q-60)); x0=max(0,int(min(b[1] for b in B)*q-80)); m=m.crop((x0,y0,min(m.width,int(max(b[3] for b in B)*q+80)),min(m.height,int(max(b[4] for b in B)*q+60))))
            c=Image.new('RGB',(560,300)); m.thumbnail((560,280)); c.paste(m,(0,20)); ImageDraw.Draw(c).text((2,2),'%s %d'%(v,i),fill=(255,255,0),font_size=16); L.append(c)
o=Image.new('RGB',(1680,300*((len(L)+2)//3)))
for i,m in enumerate(L): o.paste(m,(560*(i%3),300*(i//3)))
o.save(out,quality=88)
