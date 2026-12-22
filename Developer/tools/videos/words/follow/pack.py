"""r_*.json -> vwords.bin (argv[1])"""
import json,glob,csv,struct,sys,collections
def joaat(s):
    h=0
    for b in s.lower().encode(): h=(h+b)&0xffffffff; h=(h+(h<<10))&0xffffffff; h^=h>>6
    h=(h+(h<<3))&0xffffffff; h^=h>>11; return (h+(h<<15))&0xffffffff
name={r['id']:r['name'] for r in csv.DictReader(open('C:/NPC-Work/Tools/stage2/scenes/videos.csv',encoding='utf-8'))}
R={}; most=0
# a caption that changes its size every few frames: one place for all of it, set by eye
HAND={'m122':(160,209,1,.265,.70,.76,.778)}
for p in glob.glob('r_*.json'):
    v=p[2:-5]; r=json.load(open(p)); W,H=r['size']; open_=[]; rows=[]
    if v in HAND:
        a,z,b_,*q_=HAND[v]
        for g in list(r['f']):
            if a-6<=int(g)<=z+3: del r['f'][g]
        for g in range(a,z+1): r['f'][str(g)]=[[b_,q_[0]*W,q_[1]*H,q_[2]*W,q_[3]*H]]
    if v=='s146': r['f'].setdefault('129',[]).append([4,.80*W,.745*H,.90*W,.79*H])      # one frame read aslant
    if v=='m190': r['f'].setdefault('443',[]).append([8,.225*W,.515*H,.30*W,.545*H])
    for g in sorted(map(int,r['f'])):
        B=[]
        for b,x0,y0,x1,y1 in r['f'][str(g)]:
            q=[b,max(0,x0),max(0,y0),min(W,x1),min(H,y1)]
            if q[3]-q[1]>1 and q[4]-q[2]>1: B.append(q)
        B=[q for i,q in enumerate(B) if not any(j!=i and (o[0]&q[0])==q[0] and o[1]<=q[1]+1 and o[2]<=q[2]+1 and o[3]>=q[3]-1 and o[4]>=q[4]-1 and (j<i or not (q[1]<=o[1]+1 and q[2]<=o[2]+1 and q[3]>=o[3]-1 and q[4]>=o[4]-1)) for j,o in enumerate(B))]
        most=max(most,len(B)); used=set(); open_=[o for o in open_ if o[1]==g-1]
        for b,*q in sorted(B):
            best=None
            for i,o in enumerate(open_):
                if i in used or o[2]!=b or g-o[0]>=255: continue
                u=[min(o[3],q[0]),min(o[4],q[1]),max(o[5],q[2]),max(o[6],q[3])]
                if all(abs(a-c)<=1.01 for a,c in zip(u,o[7])) and all(abs(a-c)<=1.01 for a,c in zip(u,q)) or g-o[0]<3 and all(abs(a-c)<=9 for a,c in zip(u,q)) and all(abs(a-c)<=9 for a,c in zip(u,o[7])): best=(i,u); break
            if best: i,u=best; used.add(i); open_[i][1]=g; open_[i][3:7]=u
            else: o=[g,g,b,*q,q]; rows.append(o); open_.append(o); used.add(len(open_)-1)
    u=lambda t,n:min(65535,max(0,round(t/n*65535)))
    R[v]=sorted([o[0],o[1]-o[0]+1,o[2],u(o[3],W),u(o[4],H),u(o[5],W),u(o[6],H)] for o in rows)
K=sorted((joaat(name[v]),v) for v in R if R[v]); assert len({k for k,_ in K})==len(K); m=sum(len(R[v]) for v in R)
with open(sys.argv[1],'wb') as o:
    o.write(b'VWRD'+struct.pack('<3I',1,len(K),m)); at=0
    for k,v in K: o.write(struct.pack('<3I',k,at,len(R[v]))); at+=len(R[v])
    for k,v in K:
        for a,n,b,*q in R[v]: o.write(struct.pack('<IBBH4H',a,n,b,0,*q))
print('videos',len(K),'rows',m,'bytes',16+12*len(K)+16*m,'most in a frame',most); json.dump(R,open('rows.json','w'))
print(sorted(((len(R[v]),v) for v in R),reverse=True)[:8])
