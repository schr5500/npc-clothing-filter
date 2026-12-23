"""pictures whose words were never read by a reader, though they share art with one that has a tagged word: rev4 sheets"""
import pickle,os
from PIL import Image,ImageDraw
from final import read
T=pickle.load(open('tags.pkl','rb')); G=pickle.load(open('keys.pkl','rb')); Q=pickle.load(open('wp.pkl','rb')); have,best,_=pickle.load(open('have.pkl','rb')); rev3=set(pickle.load(open('rev3_list.pkl','rb')))
ok={h for h,v in have.items() if v[3] is not None}|rev3; ok|={h for h,(d,s) in best.items() if d<=12 and s in ok}
B=sorted({q[0] for q in Q if q[0] not in ok}); K={k:h for h,ks in G.items() for k in ks}; rep={}
for l in open('../../../Research175/source/fixtures/same_art.txt'):
    g=[K[int(k,16)] for k in l.split() if int(k,16) in K]; b=max(g,key=lambda h:Image.open(T[h][0]).size[0]); rep|={h:b for h in g}
r1=[h for h,v in have.items() if v[3] is None]
A=sorted(set(rep.get(h,h) for h in set(B)|set(r1))); print('share a word picture, never read',len(B),'first review',len(r1),'looks',len(A)); 
big=[h for h in A if max(Image.open(T[h][0]).size)>=128]; print(len(big)); pickle.dump(big,open('rev4_list.pkl','wb')); os.makedirs('rev4',exist_ok=True)
W,H,C,N=480,360,4,16
for s in range(0,len(big),N):
    im=Image.new('RGB',(C*W,4*(H+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for j,h in enumerate(big[s:s+N]):
        p=Image.open(T[h][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); f=min((W-4)/p.width,H/p.height,3); p=p.resize((max(1,int(p.width*f)),max(1,int(p.height*f))),Image.LANCZOS); im.paste(p,(j%C*W,j//C*(H+16))); d.text((j%C*W+2,j//C*(H+16)+H),str(s+j),fill='yellow',font_size=13)
    im.save(f'rev4/s_{s//N:03d}.jpg',quality=88)
open('rev4/paths.txt','w').write('\n'.join(f'{i}\t{T[h][0]}' for i,h in enumerate(big))); print('sheets',(len(big)+N-1)//N)
