"""prod_<sex>_<dst>.pkl: for every outfit and place on the body, a log score of every model, trained on all designer outfits.
Uses sub2.py's features; weights = mean of the held-out fits of the case (src,dst) nearest to it."""
D='C:/NPC-Work/tags/'
s=open(D+'define/sub2.py',encoding='utf-8').read(); s=s[:s.rindex("if __name__=='__main__':")]
def rep(a,b):
    global s
    assert a in s,a[:70]; s=s.replace(a,b,1)
rep("TOP8={}","TOP8={}\nsrc_is=lambda i,d:I[i]['role']==d")
rep("def runsub(sex,src,dst,verbose=True):","def prod(sex,srcs,dst,part=0,of=1):")
a=s.index("    Q=[]  # queries"); b=s.index("    n=len(Q)",a)
s=s[:a]+"""    Q=[]; allk=sorted(wear)[part::of]
    for s in allk:
        v=wear[s]
        if v['sex']!=sex or not v['k']: continue
        i=next((x for x in (one(v,r) for r in srcs) if x and I[x]['g'] and I[x]['model']),0)
        t=[]
        if i:
            gb=I[i]['g'][4]; h=side if side!='F' else ('L' if lev(sex,gb,'L') else 'U'); l=lev(sex,gb,h) if src_is(i,dst) else max(lev(sex,gb,h),3)
            t=[j for j in OWNS[v['k']] if LVc[h][j]<l]
        Q.append((s,i,'',0,np.ones(m,bool),t))
"""+s[b:]
rep("GQ=mats([gtok(q[1]) for q in Q],GT)","GQ=mats([gtok(q[1]) if q[1] else {g:[] for g in GT} for q in Q],GT)")
s=s.replace("I[q[1]]['g'][8]","(I[q[1]]['g'][8] if q[1] else (100,)*11)").replace("I[q[1]]['fit']","(I[q[1]]['fit'] if q[1] else '')").replace("I[q[1]]['base']","(I[q[1]]['base'] if q[1] else '')").replace("I[q[1]]['g'][5]","(I[q[1]]['g'][5] if q[1] else 0)")
b=s.index("    def modorder(te,gap):")
s=s[:b]+"""    import glob
    wt=[pickle.load(open(D_+'sub2_%s_%s_%s.pkl'%(sex,r,dst),'rb'))[0][0] for r in srcs if glob.glob(D_+'sub2_%s_%s_%s.pkl'%(sex,r,dst))]
    b0=wt[0]['weights']; b=np.array([b0[x] for x in NAMES]); isg=np.array([x.startswith('g ') or x=='exposure closeness' or x.startswith('gap') for x in NAMES])
    # lifts from the blocked garment need pairs blocked -> other outfit of the person: rebuilt from all test-B pairs
    Z=np.zeros((n,m),np.float32)
    for a in range(0,n,1500):
        te=np.arange(a,min(n,a+1500)); A_,gap=feats([0,1,2,3,4],te); bb=b.copy(); z=A_@bb
        no=np.array([Q[t][1]==0 for t in te]); 
        if no.any(): z[no]=A_[no]@(b*~isg)
        Z[te]=z
    return [q[0] for q in Q],[q[1] for q in Q],C,Z,b0
if __name__=='__main__':
    D_='@D@define/'
    for a in sys.argv[1:]:
        t0=time.time(); sex,srcs,dst=a.split(':'); r=prod(sex,srcs.split(','),dst); pickle.dump(r,open(D_+'prod_%s_%s.pkl'%(sex,dst),'wb')); print(a,r[3].shape,'%.0fs'%(time.time()-t0))
""".replace('@D@',D)
open(D+'define/prod.py','w',encoding='utf-8').write(s)
