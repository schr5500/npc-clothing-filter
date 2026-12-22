import sys,json; sys.path.insert(0,'.'); from reel import *; from PIL import Image,ImageDraw
out,vs,n=sys.argv[1],sys.argv[2].split(','),int(sys.argv[3]); L=[]
for v in vs:
    r=json.load(open('r_%s.json'%v)); W,H=r['size']; F=sorted(map(int,r['f'])); pick=sorted({F[int((i+.5)*len(F)/n)] for i in range(n)})
    for i,p in decode(v,max(pick),True):
        if i in pick:
            m=rgb(p); d=ImageDraw.Draw(m); q=m.width/W
            for b,x0,y0,x1,y1 in r['f'][str(i)]: d.rectangle([x0*q,y0*q,x1*q,y1*q],outline=(255,0,0),width=max(2,m.width//250))
            d.text((5,5),'%s %d'%(v,i),fill=(255,255,0),font_size=m.width//14); w=250 if m.height>m.width else 440; L.append(m.resize((w,w*m.height//m.width)))
x=y=h=0; pos=[]
for m in L:
    if x+m.width>1760: x=0; y+=h; h=0
    pos.append((x,y)); x+=m.width; h=max(h,m.height)
o=Image.new('RGB',(1760,y+h)); [o.paste(m,p) for m,p in zip(L,pos)]; o.save(out,quality=85)
