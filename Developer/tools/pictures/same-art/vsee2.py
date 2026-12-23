"""untagged stretches inside tagged shots -> vid/ug_NN.jpg"""
import pickle,collections,os
from multiprocessing import Pool
from PIL import Image,ImageDraw
from vgrab import job
if __name__=='__main__':
    Q=[q for q in pickle.load(open('vid/gaps.pkl','rb')) if q[7]!=[0] and q[8]==[0] and q[2]-q[1]>=2]; J=[]
    for q in Q:
        n=q[2]-q[1]+1; J+=[(q,f) for f in ([(q[1]+q[2])//2] if n<60 else [q[1]+n//5,q[1]+4*n//5])]
    T=collections.defaultdict(list); [T[q[0]].append(f) for q,f in J]
    with Pool(12) as p: print([r for r in p.map(job,sorted(T.items(),key=lambda t:-max(t[1])),1) if not isinstance(r[1],int)])
    pickle.dump(J,open('vid/ug.pkl','wb')); W,H,C,R=384,216,5,6
    for s in range(0,len(J),C*R):
        im=Image.new('RGB',(C*W,R*(H+16)),(30,30,30)); d=ImageDraw.Draw(im)
        for k,(q,f) in enumerate(J[s:s+C*R]):
            x,y=k%C*W,k//C*(H+16); p=f'vid/f2/{q[0]}_{f}.jpg'
            if os.path.exists(p): a=Image.open(p); a.thumbnail((W-4,H)); im.paste(a,(x,y))
            d.text((x+2,y+H),f'{s+k} {q[0]}:{f} n{q[2]-q[1]+1} shot tags {[hex(v) for v in q[7] if v][:2]}',fill='yellow',font_size=12)
        im.save(f'vid/ug_{s//(C*R):02d}.jpg',quality=86)
    print(len(J))
