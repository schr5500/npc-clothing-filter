"""track.py OUT.bin : where each blocked word written in a video is, frame by frame -> vwords.bin
"VWRD", 1, n videos, m rows; n x (u32 key, u32 first row, u32 rows) sorted by key; m x (u32 first frame, u8 frames, u8 bits,
u16 pad, u16 x0, y0, x1, y1 in 1/65535 of the picture), a video's rows sorted by first frame. bits: 1 strong, 2 slur, 4 mild, 8 sexual."""
import glob,re,subprocess,collections,struct,csv,json,sys
F={}
for f in sorted(glob.glob('w*.tsv')):
    for l in open(f,encoding='utf-8-sig'):
        c=l.rstrip('\r\n').split('\t')
        if len(c)<3: continue
        n=re.split(r'[\\/]',c[0])[-1][:-4]; W,H=map(int,c[1].split()); T=[]
        for q in c[2:]:
            if q=='|' or not q: T.append(None if q=='|' else 0); continue
            p=q.rsplit(' ',4)
            if len(p)<5: continue
            T.append((p[0].replace(' ',''),int(p[1])/W,int(p[2])/H,int(p[3])/W,int(p[4])/H))
        F[n[:4],int(n[5:])]=[t for t in T if t]
ids=sorted(F); inp=''.join('%d\t%s\n'%(i,' '.join(t[0] for t in F[k])) for i,k in enumerate(ids)).encode('utf8')
NO=re.compile(r"^\W*(ho'?s?|hoes?|tit(\.t)?|coon.*|dang|christ|ass[.€$]\S+|e//.*|ass-)\W*$",re.I); ONLY={'anal':{'s163','m246'},'culo':{'s150'}}
EX=[(1,re.compile(r'^#\w*(shit|fuck|myass|asswax)|^b[*.]?tch|^tch$|^fuck',re.I)),(8,re.compile(r'\.xxx|sploog|pornog',re.I))]
D=collections.defaultdict(list); seen=collections.Counter()
hit=collections.defaultdict(int)
for b in (1,2,4,8):
    for l in subprocess.run(['../data_work/cens/new.exe',str(b)],input=inp,capture_output=True).stdout.decode('utf8','replace').split('\n'):
        if '\t' not in l: continue
        i,t=l.split('\t',1); i=int(i); a=[x[0] for x in F[ids[i]]]; t=t.split(' ')
        if len(a)!=len(t): seen['length']+=1; continue
        for j,(x,y) in enumerate(zip(a,t)):
            if x!=y: hit[i,j]|=b
for i,k in enumerate(ids):
    for j,t in enumerate(F[k]):
        b=hit.get((i,j),0)
        for eb,r in EX:
            if r.search(t[0]) and not (t[0].lower()=='tch' and k[0]!='m139'): b|=eb
        w=re.sub(r'\W','',t[0].lower())
        if not b or NO.match(t[0]) or (w in ONLY and k[0] not in ONLY[w]): continue
        D[k[0]].append((k[1],b,t)); seen[k[0],w]+=1
R={}
for v,L in D.items():
    fr=collections.defaultdict(list)
    for f,b,t in L: fr[f].append((b,t))
    allf=sorted(k[1] for k in ids if k[0]==v)
    tracks=[]; live=[]
    for f in sorted(fr):
        new=[]
        for b,(s,x,y,w,h) in fr[f]:
            best=None
            for tr in live:
                f0,b0,x0,y0,w0,h0=tr[-1]; dt=f-f0
                if dt==0 or dt>30: continue
                vx=vy=0
                if len(tr)>1: p=tr[max(0,len(tr)-4)]; vx=(x0-p[2])/(f0-p[0]); vy=(y0-p[3])/(f0-p[0])
                e=min(abs(x-x0-vx*dt)+abs(y-y0-vy*dt)*2, (abs(x-x0)+abs(y-y0)*2) if len(tr)==1 else 9)
                lim=.05 if len(tr)==1 else .02+.002*dt
                if e<lim and b&b0 and (best is None or e<best[0]): best=(e,tr)
            if best: best[1].append((f,b|best[1][-1][1],x,y,w,h)); live.remove(best[1]); new.append(best[1])
            else: tr=[(f,b,x,y,w,h)]; tracks.append(tr); new.append(tr)
        live=[t for t in live if f-t[-1][0]<=30]+new
    rows=[]
    def put(a,z,b,x0,y0,x1,y1,h):
        px=h*.25; py=h*.18; x0,y0,x1,y1=max(0,x0-px*.6),max(0,y0-py),min(1,x1+px*.6),min(1,y1+py)
        if x1-x0>.002 and y1-y0>.002 and z>=max(0,a): rows.append([max(0,a),z,b,x0,y0,x1,y1])
    for tr in tracks:
        n=len(tr); f0,fz=tr[0][0],tr[-1][0]
        vx=(tr[-1][2]-tr[0][2])/(fz-f0) if n>1 else 0; vy=(tr[-1][3]-tr[0][3])/(fz-f0) if n>1 else 0
        for p,q in zip(tr,tr[1:]):
            g=q[0]-p[0]
            for s in range(p[0],q[0],3):
                e=min(s+3,q[0]); L2=lambda t,i:p[i]+(q[i]-p[i])*(t-p[0])/g
                xs=[L2(s,2),L2(e,2)]; ys=[L2(s,3),L2(e,3)]; w=max(p[4],q[4]); h=max(p[5],q[5])
                put(s,e-1,p[1]|q[1],min(xs),min(ys),max(xs)+w,max(ys)+h,h)
        # ends: a scrolling word goes on (or comes in) half cut off by the edge of its strip
        for (f,b,x,y,w,h),sg in ((tr[0],-1),(tr[-1],1)):
            mv=abs(vx)>.0008; row=[t for k in range(-36,37,3) for t in F.get((v,f+k),[]) if abs(t[2]-y)<h*.6]
            lo=min([t[1] for t in row]+[x]); hi=max([t[1]+t[3] for t in row]+[x+w]); steps=12 if mv else 1
            for k in range(steps):
                a=f+sg*3*k; z=f+sg*3*(k+1); xx=[x+vx*(a-f),x+vx*(z-f)]; yy=[y+vy*(a-f),y+vy*(z-f)]
                x0,x1=max(lo,min(xx)),min(hi,max(xx)+w)
                if x1-x0<.004: break
                A,Z=(a,z-1) if sg>0 else (z+1,a-1)
                put(A+(1 if sg<0 and 0 else 0),Z if sg<0 else z-1,b,x0,min(yy),x1,max(yy)+h,h)
        put(fz,fz,tr[-1][1],tr[-1][2],tr[-1][3],tr[-1][2]+tr[-1][4],tr[-1][3]+tr[-1][5],tr[-1][5])
    rows.sort(key=lambda r:(r[2],round(r[4],2),r[0])); out=[]; last={}
    for r in sorted(rows):
        for o in reversed(out[-12:]):
            if o[2]==r[2] and o[1]+1>=r[0] and o[1]<=r[1] and max(abs(p-q) for p,q in zip(o[3:],r[3:]))<.006 and r[1]-o[0]<200:
                o[1]=r[1]; o[3]=min(o[3],r[3]); o[4]=min(o[4],r[4]); o[5]=max(o[5],r[5]); o[6]=max(o[6],r[6]); break
        else: out.append(r)
    R[v]=sorted(out)
json.dump(R,open('rows.json','w')); sys.path.insert(0,'.')
def joaat(s):
    h=0
    for b in s.lower().encode(): h=(h+b)&0xffffffff; h=(h+(h<<10))&0xffffffff; h^=h>>6
    h=(h+(h<<3))&0xffffffff; h^=h>>11; return (h+(h<<15))&0xffffffff
name={r['id']:r['name'] for r in csv.DictReader(open('C:/NPC-Work/Tools/stage2/scenes/videos.csv',encoding='utf-8'))}
K=sorted((joaat(name[v]),v) for v in R); assert len({k for k,_ in K})==len(K)
m=sum(len(R[v]) for v in R); u=lambda t:min(65535,max(0,round(t*65535)))
with open(sys.argv[1],'wb') as o:
    o.write(b'VWRD'+struct.pack('<3I',1,len(K),m)); at=0
    for k,v in K: o.write(struct.pack('<3I',k,at,len(R[v]))); at+=len(R[v])
    for k,v in K:
        for a,z,b,x0,y0,x1,y1 in R[v]: assert z-a<255; o.write(struct.pack('<IBBH4H',a,z-a+1,b,0,u(x0),u(y0),u(x1),u(y1)))
print('videos',len(K),'rows',m,'bytes',16+12*len(K)+16*m,seen['length']); print(sorted(((k,n) for k,n in seen.items() if k!='length'),key=lambda x:x[0]))
