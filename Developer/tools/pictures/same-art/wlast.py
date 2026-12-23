"""tagged pictures whose word tags come only from the automatic reading and were never checked by a reader -> chk/wl_NN.jpg, wl.pkl"""
import pickle,collections
from PIL import Image,ImageDraw
T=pickle.load(open('tags.pkl','rb')); F=pickle.load(open('final5.pkl','rb')); G=pickle.load(open('keys.pkl','rb')); L=pickle.load(open('rev4_list.pkl','rb')); have,best,_=pickle.load(open('have.pkl','rb')); rev3=set(pickle.load(open('rev3_list.pkl','rb')))
ok={h for h,v in have.items() if v[3] is not None}|rev3|set(L); K={k:h for h,ks in G.items() for k in ks}
for l in open('../../../Research175/source/fixtures/same_art.txt'):
    g=[K[int(k,16)] for k in l.split()]
    if any(h in ok for h in g): ok|=set(g)
ok|={h for h,(d,s) in best.items() if d<=12 and s in ok}
A=sorted(h for h in F if F[h] and h not in ok); w=[h for h in A if F[h]&0xf0]; print('tagged never read',len(A),'with words',len(w),collections.Counter(F[h]>>4&15 for h in w)); print(collections.Counter(T[h][0].split('/')[-2] for h in A).most_common(8)); s=[Image.open(T[h][0]).size for h in A]; print('small',sum(max(x)<128 for x in s))
pickle.dump(A,open('wl.pkl','wb')); S,N=400,20
for q in range(0,len(A),N):
    im=Image.new('RGB',(5*S,4*(S+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for j,h in enumerate(A[q:q+N]):
        p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); f=min((S-4)/p.width,S/p.height,3); p=p.resize((max(1,int(p.width*f)),max(1,int(p.height*f))),Image.LANCZOS); im.paste(p,(j%5*S,j//5*(S+16))); v=F[h]; b=lambda x:''.join(str(i) for i in range(8) if x>>i&1)
        d.text((j%5*S+2,j//5*(S+16)+S),f"{q+j}  w{b(v>>8&255)} m{b(v>>16&255)} {'+'.join(n for i,n in enumerate(('hug','kiss','sexual','hint')) if v>>i&1)} | {'+'.join(n for i,n in enumerate(('strong','slur','mild','sextalk')) if v>>4+i&1)}",fill='yellow',font_size=13)
    im.save(f'chk/wl_{q//N:02d}.jpg',quality=88)
open('wl_paths.txt','w').write('\n'.join(f'{i}\t{T[h][0]}' for i,h in enumerate(A))); print('sheets',(len(A)+N-1)//N)
