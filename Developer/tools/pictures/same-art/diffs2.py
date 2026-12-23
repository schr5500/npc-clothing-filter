"""copies, and art inside bigger sheets, whose tags still differ -> chk/df_N.jpg, df.pkl"""
import pickle,glob,collections
from PIL import Image,ImageDraw
F=pickle.load(open('final7.pkl','rb')); T=pickle.load(open('tags.pkl','rb')); P=set(); Q={}
for a,b,*_ in pickle.load(open('whole.pkl','rb')): P.add(tuple(sorted((a,b))))
for f in ['areas.pkl',*glob.glob('b_*.pkl')]:
    for o in pickle.load(open(f,'rb')):
        if o[0]==o[1]: continue
        k=tuple(sorted(o[:2]))
        if min(o[3][0],o[4][0])>.8: P.add(k)
        for a,b,sa,sb in((o[0],o[1],o[3],o[4]),(o[1],o[0],o[4],o[3])):
            if sa[0]>.7 and F[a]&~F[b]&0xc8c8ff: Q[k]='inside'
M=0xc8c8ff
for k in P:
    if (F[k[0]]^F[k[1]])&M: Q[k]='copy'
SEEN={tuple(sorted(q[:2])) for q in pickle.load(open('chk/df_first.pkl','rb'))}; print('all',len(Q)); Q=sorted((k[0],k[1],v) for k,v in Q.items() if k not in SEEN); print(len(Q),collections.Counter(q[2] for q in Q)); pickle.dump(Q,open('dg.pkl','wb'))
W,N=320,18
def lab(v): g=lambda x:''.join(str(i) for i in range(8) if x>>i&1); return f"w{g(v>>8&255)} m{g(v>>16&255)} {'+'.join(n for i,n in enumerate(('hug','kiss','sex','hint')) if v>>i&1)}|{'+'.join(n for i,n in enumerate(('strong','slur','mild','stalk')) if v>>4+i&1)}"
for s in range(0,len(Q),N):
    im=Image.new('RGB',(6*W,6*(W+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for j,(a,b,k) in enumerate(Q[s:s+N]):
        for z,h in enumerate((a,b)):
            p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); f=min((W-4)/p.width,W/p.height,3); p=p.resize((max(1,int(p.width*f)),max(1,int(p.height*f))),Image.LANCZOS); X,Y=(j%3*2+z)*W,j//3*(W+16); im.paste(p,(X,Y)); d.text((X+2,Y+W),f'{s+j}{"ab"[z]} {lab(F[h])}',fill='yellow',font_size=12)
    im.save(f'chk/dg_{s//N}.jpg',quality=88)
