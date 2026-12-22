import sys; sys.path.insert(0,'.'); from reel import *; from PIL import Image,ImageDraw
out=sys.argv[1]; L=[]
for a in sys.argv[2:]:
    v,fs=a.split(':'); fs=[int(x) for x in fs.split(',')]
    for i,p in decode(v,max(fs),True):
        if i in fs:
            m=rgb(p); d=ImageDraw.Draw(m); W,H=m.size
            for k in range(1,10): d.line([(W*k//10,0),(W*k//10,H)],fill=(255,0,0)); d.line([(0,H*k//10),(W,H*k//10)],fill=(255,0,0))
            d.text((5,5),'%s %d'%(v,i),fill=(255,255,0),font_size=W//12); L.append(m.resize((360,360*H//W)))
c=min(5,len(L)); h=max(m.height for m in L); o=Image.new('RGB',(360*c,h*((len(L)+c-1)//c)))
for i,m in enumerate(L): o.paste(m,(360*(i%c),h*(i//c)))
o.save(out,quality=88)
