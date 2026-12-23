"""sheets of the unseen shots with today's tags (spans_v4) -> vid/r_NN.jpg, vid/r.pkl [(id,frame,first,last,info)]"""
import pickle,csv,os,collections
from PIL import Image,ImageDraw
S=collections.defaultdict(list); [S[r['id']].append((int(r['first']),int(r['last']),int(r['info']))) for r in csv.DictReader(open('vid/spans_v4.csv',encoding='utf8'))]
L=[]
for i,m,x,y in pickle.load(open('vid/shots2.pkl','rb')):
    fs=[m] if y-x<45 else [x+(y-x)//4,x+3*(y-x)//4]
    for q,f in enumerate(fs):
        if os.path.exists(f'vid/f2/{i}_{f}.jpg'):
            a,b=(x,y) if len(fs)==1 else ((x,(x+y)//2) if q==0 else ((x+y)//2+1,y)); v=0
            for c,d,t in S[i]:
                if c<=f<=d: v|=t
            L.append((i,f,a,b,v))
pickle.dump(L,open('vid/r.pkl','wb')); W,H,N=480,270,20
g=lambda x:''.join(str(i) for i in range(8) if x>>i&1)
for s in range(0,len(L),N):
    im=Image.new('RGB',(4*W,5*(H+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for j,(i,f,a,b,v) in enumerate(L[s:s+N]):
        p=Image.open(f'vid/f2/{i}_{f}.jpg'); p.thumbnail((W-4,H)); X,Y=j%4*W,j//4*(H+16); im.paste(p,(X,Y)); d.text((X+2,Y+H),f"{s+j} [{i}] w{g(v>>8&255)} m{g(v>>16&255)} {'+'.join(n for k,n in enumerate(('hug','kiss','sexual','hint')) if v>>k&1)}",fill='yellow',font_size=13)
    im.save(f'vid/r_{s//N:02d}.jpg',quality=88)
open('vid/r_paths.txt','w').write('\n'.join(f'{n}\t{i}\t{f}\tvid/f2/{i}_{f}.jpg' for n,(i,f,*_) in enumerate(L))); print('looks',len(L),'sheets',(len(L)+N-1)//N,'with tags',sum(1 for l in L if l[4]))
