"""the middle frame of each stretch the shot rule changed -> vid/sp_NN.jpg with old>new tags"""
import pickle,collections,os
from multiprocessing import Pool
from PIL import Image,ImageDraw
from vgrab import job
Q=[q for q in pickle.load(open('vid/spread.pkl','rb'))]
def nm(v):
    L=['short','slvless','CROP','BRA','knee','above','UNDER','NUDE']; c=[n for b,n in((1,'hug'),(2,'kiss'),(4,'SEX'),(8,'hint')) if v&b]
    return '+'.join(c+['w.'+L[k] for k in range(8) if v>>8+k&1]+['m.'+L[k] for k in range(8) if v>>16+k&1]) or '-'
if __name__=='__main__':
    # one picture per shot-sized group: stretches of a video closer than 25 frames with the same added and removed tags
    G=[]
    for q in Q:
        k=(q[4]&~q[3],q[3]&~q[4])
        if G and G[-1][0]==q[0] and G[-1][5]==k and q[1]-G[-1][2]<25: G[-1][2]=q[2]; G[-1][4]+=q[2]-q[1]+1; G[-1][3]=max(G[-1][3],q,key=lambda t:t[2]-t[1])
        else: G.append([q[0],q[1],q[2],q,q[2]-q[1]+1,k])
    G=[g for g in G if g[4]>=4]; T=collections.defaultdict(list)
    for g in G: T[g[0]].append((g[3][1]+g[3][2])//2)
    with Pool(12) as p: print([r for r in p.map(job,sorted(T.items(),key=lambda t:-max(t[1])),1) if not isinstance(r[1],int)])
    pickle.dump(G,open('vid/sp_groups.pkl','wb')); W,H,C,R=384,216,5,6
    for s in range(0,len(G),C*R):
        im=Image.new('RGB',(C*W,R*(H+30)),(30,30,30)); d=ImageDraw.Draw(im)
        for k,g in enumerate(G[s:s+C*R]):
            f=(g[3][1]+g[3][2])//2; x,y=k%C*W,k//C*(H+30); p=f'vid/f2/{g[0]}_{f}.jpg'
            if os.path.exists(p): a=Image.open(p); a.thumbnail((W-4,H)); im.paste(a,(x,y))
            d.text((x+2,y+H),f'{s+k} {g[0]}:{f} n{g[4]}',fill='white',font_size=12); d.text((x+2,y+H+14),'+'+nm(g[5][0])+'  -'+nm(g[5][1]),fill='yellow',font_size=12)
        im.save(f'vid/sp_{s//(C*R):02d}.jpg',quality=86)
    print('groups',len(G),'sheets',(len(G)+C*R-1)//(C*R),'no longer than 3 frames left out')
