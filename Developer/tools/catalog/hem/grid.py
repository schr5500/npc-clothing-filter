"""grid.py OUT : a dense set of points on the front of a woman's stomach (one per cm of height, 13 columns 2 cm apart, the outer ones at her sides), and which of them each garment model reaches with its own vertices.
The body model has a row of vertices only every 3.5 cm there, so a strip between a short top and the trousers fell between them."""
import sys;sys.dont_write_bytecode=True
from trim import *
XS=np.arange(.035,.166,.01); YS=np.arange(-.12,.121,.02); GX,GY=[a.ravel() for a in np.meshgrid(XS,YS,indexing='ij')]
GRID={}
def grid(code):
    """the grid on the surface of this body, with what each view sees of it"""
    if code not in GRID:
        meas2.use('fr1'); wide=lambda S:np.percentile(np.abs(S[(np.abs(S[:,0]-.1)<.04)&(S[:,2]<.02)&(np.abs(S[:,1])<.26),1]),96)
        w=wide(vis.bodysamples('f')[0]); meas2.use(code); B=meas2.orient.BODY['f'][0]; k=wide(vis.bodysamples('f')[0])/w
        F=B[(B[:,2]<.0)&(np.abs(B[:,1])<.2*k)]; P2=np.stack([GX,GY*k],1); d,i=cKDTree(F[:,:2]).query(P2,6); h=1/(d+.004); z=(F[i,2]*h).sum(1)/h.sum(1); S=np.column_stack([P2,z])
        v=np.zeros((len(vis.VIEWS),len(S)),bool)
        for n,R in enumerate(vis.VIEWS):
            g,e=vis.lookup(vis.zbuf(B,R,.012),S,R); v[n]=e<=g+.012
        GRID[code]=(S,v,k)
    return GRID[code]
def work(f):
    m=re.search(r'_(f)([a-z])1_',f)
    if not m: return f,None,'not a woman'
    code='f'+m[2]+'1'; n=meas2.files(f)
    if not n: return f,None,'nomesh'
    try:
        S,v,k=grid(code); meas2.use(code); P=get(n)
        if P is None: return f,None,'undecodable'
        M,t,score,how=vis.orientation(P,'f'); P=P@M.T+t
        keep=vis.SAMPLES['f']; vis.SAMPLES['f']=(S,v)
        try: frac,_=vis.hidden(P,'f')
        finally: vis.SAMPLES['f']=keep
        seen=frac>=.5
        ta,da=armparam(P,'f'); arm=(ta>.08)&(da<.12)&(np.abs(P[:,1])>.17*k)&(P[:,0]>-.1)
        F=P[~arm&(P[:,2]<.02)&(np.abs(P[:,1])<.2*k)]
        c=np.zeros(len(GX),bool)
        for y in YS:
            for wd in(.024,.036):
                q=F[np.abs(F[:,1]-y*k)<wd,0]
                if len(q)>2: break
            if len(q)>2: j=GY==y; c[j]=(GX[j]>=q.min()-.003)&(GX[j]<=q.max()+.003)
        r=c.reshape(len(XS),len(YS)); e=np.pad(r,((0,0),(1,1)),'reflect'); c=(r|(e[:,:-2]&e[:,2:])).ravel() # a column between two that reach
        a=(c&seen).reshape(len(XS),len(YS)) # a single point between two covered ones is a gap in the model's vertices, not skin
        for _ in range(2):
            h=np.pad(a,1,'edge'); a=a|(h[1:-1,:-2]&h[1:-1,2:]&r.any(1)[:,None])|(h[:-2,1:-1]&h[2:,1:-1])
        return f,dict(c=a.ravel(),reach=c,seen=seen,score=float(score)),'ok'
    except Exception as e: return f,None,'err:%r'%e
if __name__=='__main__':
    T,IT=pickle.load(open(sys.argv[1]+'trim.pkl','rb')); names=sorted({n for n,_ in IT.values() if re.search('_f[^kic]1_',n)}); t=time.time()
    with Pool(10) as p: R=p.map(work,names,chunksize=4)
    print('%.0fs'%(time.time()-t),len(names),collections.Counter(s for *_,s in R).most_common(5))
    meas2.use('fr1'); S=vis.SAMPLES['f'][0]; fr=np.flatnonzero(S[:,2]<.02); near=[fr[np.argsort((S[fr,0]-x)**2+(S[fr,1]-y)**2)[:3]] for x,y in zip(GX,GY)]
    pickle.dump(({f:o for f,o,_ in R if o},IT,np.array(near),len(S),(GX,GY)),open(sys.argv[1]+'grid.pkl','wb'))
