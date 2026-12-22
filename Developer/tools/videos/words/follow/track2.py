"""follows every blocked word through the picture itself, frame by frame, from each reading of it -> r_<video>.json {frame:[[bits,x0,y0,x1,y1]]}"""
import sys,json,re,os,numpy as np; sys.path.insert(0,'.'); from reel import *
from numpy.lib.stride_tricks import sliding_window_view as SW
D=json.load(open('det.json'))
SEED={'m139':[(132,1,'B*TCH',.4458,.7527,.2007,.0405)],'m170':[(420,1,'SHIT',.46,.80,.24,.08)],'s211':[(300,1,'SHITTY',.345,.125,.315,.075)],'m138':[(210,8,'Cum',.06,.045,.225,.08)],'m143':[(126,1,'SSHHIIIT',.365,.705,.27,.065),(240,8,'SEXY',.505,.705,.15,.065)],
 'm113':[(230,1,'SH*T!',.415,.825,.17,.055)],'s216':[(250,1,'F(finger)CK',.205,.60,.15,.08)],'m122':[(186,1,'FUCK',.365,.70,.275,.08)],'m127':[(612,8,'SEX',.77,.797,.135,.056)]}
for v,l in SEED.items(): D.setdefault(v,[]).extend([*x,0] for x in l)
BADW=re.compile(r'tit[ilt\u00fc\u00e5\u00f6u1l0-9]*|^asss|^hol$|^.?i.?ho$|hitch|^cock\u20ac|^butt\.\.|ire-ass|^spic$',re.I); BADV={'s224','m230','s230','s167','m210'}
TICK={'m241','s150','s154','s156','s158','s161','s162','s163','s164','s165'}
def ncc(img,T,x0,x1,y0,y1):
    """best place of template T with its corner in x0..x1, y0..y1 -> score,x,y"""
    h,w=T.shape; H,W=img.shape; x0=max(0,x0); y0=max(0,y0); x1=min(W-w,x1); y1=min(H-h,y1)
    if x1<x0 or y1<y0: return -1,0,0
    s=SW(img[y0:y1+h,x0:x1+w],(h,w)).astype(np.float32); m=s.mean((2,3),keepdims=True); s=s-m; t=T-T.mean(); n=np.sqrt((s*s).sum((2,3)))*np.sqrt((t*t).sum())+1e-3
    c=(s*t).sum((2,3))/n; k=np.unravel_index(c.argmax(),c.shape); return float(c[k]),x0+int(k[1]),y0+int(k[0])
def run(v):
    L=sorted([d for d in D[v] if not BADW.search(d[2]) and not (v=='s164' and re.sub(r'\W','',d[2].lower())=='ass')],key=lambda d:(d[7],d[0])); 
    if not L or v in BADV: return
    q=2; frames=[p[::q,::q].copy() for _,p in decode(v)]; N=len(frames); H,W=frames[0].shape; out=[[] for _ in range(N)]; info=[]; TR=[]
    def covered(f,b,x,y,w,h):
        for r in out[f]:
            ox=min(x+w,r[3])-max(x,r[1]); oy=min(y+h,r[4])-max(y,r[2])
            if ox>.93*w and oy>.88*h and r[0]&b: return True
        return False
    for f,b,word,x,y,w,h,glue in L:
        if f>=N: continue
        X,Y,w2,h2=x*W,y*H,w*W,h*H
        if glue and any(r[0]&b and min(X+w2,r[3])-max(X,r[1])>.5*min(w2,r[3]-r[1]) and min(Y+h2,r[4])-max(Y,r[2])>.5*h2 for r in out[f]): continue
        if covered(f,b,X,Y,w2,h2) or w2<3 or h2<3: continue
        px=h2*.16; py=h2*.14; ix,iy=int(max(0,X-px)),int(max(0,Y-py)); iw,ih=int(min(W-ix,w2+2*px+1)),int(min(H-iy,h2+2*py+1))
        T=frames[f][iy:iy+ih,ix:ix+iw].astype(np.float32); run_={f:(ix,iy)}; n0=len(info); ends=[]
        for sg in (1,-1):
            cx,cy=float(ix),float(iy); hist=[(f,cx,cy)]; miss=0; g=f+sg; steady=False
            while 0<=g<N:
                vx=vy=0.
                if len(hist)>1:
                    a=hist[max(0,len(hist)-9)]; e=hist[-1]; vx=(e[1]-a[1])/(e[0]-a[0]); vy=(e[2]-a[2])/(e[0]-a[0])
                steady=len(hist)>=6 and abs(vx)>.35 and abs(vy)<.15
                p=(hist[-1][1]+vx*(g-hist[-1][0]),hist[-1][2]+vy*(g-hist[-1][0])); rx,ry=(9,7) if len(hist)<3 else (4,3)
                s,nx,ny=ncc(frames[g],T,int(round(p[0]))-rx,int(round(p[0]))+rx,int(round(p[1]))-ry,int(round(p[1]))+ry)
                ok=s>(.6 if steady else .82)
                if not ok and steady: # half off the strip: is one of its quarters there?
                    for z in range(4):
                        a=iw*z//4; Q=T[:,a:iw*(z+1)//4]
                        if Q.shape[1]<4 or Q.std()<8: continue
                        s2,qx,qy=ncc(frames[g],Q,int(round(p[0]))+a-1,int(round(p[0]))+a+1,int(round(p[1]))-1,int(round(p[1]))+1)
                        if s2>.8: ok=True; nx,ny=p; break
                if ok: hist.append((g,float(nx),float(ny))); run_[g]=(nx,ny); miss=0
                else:
                    miss+=1
                    if miss>3: break
                g+=sg
            l=hist[-1][0]; ends.append((l,sg,steady))
        if v in TICK:
            for q_,(l,sg,steady) in enumerate(ends):
                still=sum(1 for g in run_ if g+sg in run_ and (g-f)*sg>=0 and abs(run_[g][0]-run_[g+sg][0])<.01)>25
                if not steady or still: run_={g:p for g,p in run_.items() if (g-f)*sg<=3}; ends[q_]=((max if sg>0 else min)(run_),sg,True)
        ks=sorted(run_)
        for a,c in zip(ks,ks[1:]):
            for g in range(a+1,c): t=(g-a)/(c-a); run_[g]=tuple(run_[a][i]+(run_[c][i]-run_[a][i])*t for i in (0,1))
        me=[]
        def put(g,row): out[g].append(row); me.append((g,row))
        for g,(gx,gy) in run_.items(): put(g,[b,gx,gy,gx+iw,gy+ih])
        # a caption that springs in or fades: two more frames, a little larger
        for l,sg,steady in ends:
            for g in (l+sg,l+2*sg):
                if 0<=g<N:
                    gx,gy=run_[l]; e=0 if steady else ih*.12; put(g,[b,gx-e,gy-e,gx+iw+e,gy+ih+e])
        info.append((word,f,ks[0],ks[-1],bool(ends[0][2] or ends[1][2])))
        TR.append((re.sub(r'[^a-z*]','',word.lower()),{g:r[1:] for g,r in me},me))
    # the reader sometimes sets a slanted word beside its place: of two tracks of one word in the same frames the one most readings stand on is right
    R=[(d[0],re.sub(r'[^a-z*]','',d[2].lower()),(d[3]+d[5]/2)*W,(d[4]+d[6]/2)*H,d[5]*W) for d in L]
    def votes(t): return sum(1 for f,w,cx,cy,w_ in R if w==t[0] and f in t[1] and abs((t[1][f][0]+t[1][f][2])/2-cx)<3 and abs((t[1][f][1]+t[1][f][3])/2-cy)<3)
    VT=[votes(t) for t in TR]; gone=0
    for i in sorted(range(len(TR)),key=lambda i:VT[i]) if v not in ('s145','s146','s147','m190','s224','m122') else ():
        for j in range(len(TR)):
            if i==j or TR[i][0]!=TR[j][0] or VT[j]<5*max(1,VT[i]): continue
            for g,row in TR[i][2]:
                o=TR[j][1].get(g)
                if o and row in out[g] and abs(o[0]-row[1])<1.6*(o[2]-o[0]) and abs(o[1]-row[2])<1.2*(o[3]-o[1]): out[g].remove(row); gone+=1
    if gone: print(v,'beside the word',gone)
    json.dump({'size':[W,H],'n':N,'f':{g:[[r[0]]+[round(z,2) for z in r[1:]] for r in o] for g,o in enumerate(out) if o},'info':info},open('r_%s.json'%v,'w')); print(v,N,'frames, tracks',len(info),flush=True)
if __name__=='__main__':
    k,K=int(sys.argv[1]),int(sys.argv[2]); ids=sorted(D,key=lambda v:-int(V[v]['frames']) if V[v]['frames'].isdigit() else 0); 
    for v in ids[k::K]:
        if not os.path.exists('r_%s.json'%v) or len(sys.argv)>3: run(v)
