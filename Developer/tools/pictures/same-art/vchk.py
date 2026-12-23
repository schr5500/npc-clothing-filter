import pickle,csv,collections
from PIL import Image,ImageDraw
from chk import cap
R,keep,same=pickle.load(open('vid/list.pkl','rb')); 
def spans(p):
    S=collections.defaultdict(list)
    for r in csv.DictReader(open(p)): S[r['id']].append((int(r['first']),int(r['last']),int(r['info'])))
    return S
A,B=spans('../scenes/vtag/spans_v3.csv'),spans('vid/spans_v4.csv')
def at(S,i,f):
    v=0
    for a,z,x in S.get(i,[]):
        if a<=f<=z: v|=x
    return v
L=[(n,*R[k]) for n,k in enumerate(keep)]; L=[(n,i,f,at(B,i,f)) for n,i,f in L if (at(A,i,f)^at(B,i,f))&0xc8c80f]; print(len(L)); W,H,C,N=320,184,6,36
for s in range(0,len(L),N):
    im=Image.new('RGB',(C*W,6*(H+30)),(35,35,35)); d=ImageDraw.Draw(im)
    for j,(n,i,f,v) in enumerate(L[s:s+N]):
        p=Image.open(f'vid/f/{i}_{f}.jpg'); p.thumbnail((W-4,H)); x,y=j%C*W,j//C*(H+30); im.paste(p,(x,y)); d.text((x+2,y+H),f'{n}\n{cap(v)}',fill='yellow',font_size=12)
    im.save(f'chk/v_{s//N:02d}.jpg',quality=88)
print((len(L)+N-1)//N)
