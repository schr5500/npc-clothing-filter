"""Substitute test. A garment of a held-out outfit is blocked at its own exposure level; every more covered model of the game is ranked.
Right = what the designers put on the same person in his other outfits, among the allowed. python -I sub.py SEX SRC DST"""
exec(open('model.py').read().split("if __name__=='__main__'")[0])
GT_,PERC,_m=pickle.load(open('C:/NPC-Work/tags/fix/gt.pkl','rb')); OT=pickle.load(open('C:/NPC-Work/tags/fix/ot.pkl','rb'))
ST_=['s person','s place','s occasion','s means','s age','s condition','s time','s world','s form','s look']
def stok(s):
    x=OT.get(s,{}); o=collections.defaultdict(list); f=lambda g,*v: o[g].extend(str(q) for q in v if q not in('',None))
    f('s person',x.get('person'),'g:'+x.get('person_group',''),'j:'+x.get('job','')); f('s place',x.get('place')); f('s occasion',x.get('occasion'),'go:'+x.get('garment_occasion','')); f('s means',x.get('means'),'lab:'+x.get('means_game_label',''))
    f('s age',x.get('age')); f('s condition',x.get('condition'),'gr:'+str(x.get('grime')),'dis:'+str(int(x.get('disheveled') or 0)>0)); f('s time',x.get('time'),'se:'+x.get('season','')); f('s world',x.get('world'))
    return o
def num(i,f,d):
    v=GT_.get(i,{}).get(f,''); 
    try: return float(v)
    except (TypeError,ValueError): return d
MSW={}
for x_ in OT.values():
    if x_['means_src'] in('model name','population tag') and x_['model_key']: MSW[int(x_['model_key'],16)]={'destitute':-1.5,'low':-.8,'middle':0,'high':1.1}[x_['means']]
GAPS=['gap formality','gap warmth','gap means','gap fit','gap type','gap kind']
LV={'F':[1<<4,1|1<<13|1<<14,1<<1,1<<20,1<<2,1<<3,1<<5|1<<21,1<<6|1<<7],'M':[1<<15,1<<8|1<<17|1<<19,1<<18,1<<16,1<<9,1<<10,1<<11|1<<22,1<<12]}
def lev(sex,bits,ch):
    a,b=(0,4) if ch=='U' else (4,7)
    return next((k-a+1 for k in range(b-1,a-1,-1) if bits&LV[sex][k]),0)
AL_={'U':{0:[[22,23],[25,24,30,33],[28,26]],21:[[24,22],[26,23],[25]],22:[[22,33,23],[30,25],[28,24]],23:[[23],[22,25],[24,28,30]],24:[[24,26],[23,25],[22,27]],25:[[25],[27,23,28],[26,30,31]],26:[[26,24],[25,31],[23,27]],27:[[27],[25,28],[29,26]],28:[[28],[30,27,29],[25,31]],29:[[29],[28,30],[27]],30:[[30],[28,29,22],[25,23]],31:[[31],[28,25],[27,26]],32:[[32],[27,28],[29,25]],34:[[34],[25],[28]]},
 'L':{0:[[2,3,4,7],[9,5],[8,12,11]],2:[[2,4],[3,9],[8,11]],3:[[3],[2,11,12],[4,9]],4:[[4],[8,9,2],[3,7,12]],5:[[5,7],[6],[4,9,12]],6:[[6],[5,7],[10,9]],7:[[7],[5,6,9],[8,4]],8:[[8],[9],[10,12,11]],9:[[9],[8,10],[11,4]],10:[[10],[9,6],[8]],11:[[11,12],[9,3],[8]],12:[[12],[11,8],[9]],13:[[13],[9],[8,10]],14:[[14],[11],[9]]},
 'F':{40:[[40],[41,42],[43]],41:[[41],[40],[43,42]],42:[[42],[40,43],[41]],43:[[43],[42,40],[41]]}}
ALIAS={20:0,46:0,47:0,1:0,50:0,33:22,49:26,48:32,44:34}
def kgap(side,w,g):
    if g==w and g: return 0
    w=ALIAS.get(w,w); return next((n for n,l in enumerate(AL_[side].get(w,[])) if g in l),3)
APART=1<<5|1<<7|1<<8|1<<9
def gtok(i):
    x=I[i]; o=collections.defaultdict(list); o['g kind']=[x['kind']]; o['g cut']=[x['base'],x['base']+'|'+x['fit'],'fit:'+x['fit']]+['w:'+x['waist']]*bool(x['waist'])+['l:'+x['len']]; o['g model']=[x['model']]
    o['g fabric']=['f:'+x['f']]+['pat:'+p for p in x['unk'].get('0d59b0ca',())]; o['g style']=['s:'+s for s in x['sty']+x['sty2']]; o['g colour']=['c:'+x['c']]; o['g setting']=[x['set']]+['~'+s for s in (x['ctx'] or ('','','',''))[2].split()]; return o
GT=['g kind','g cut','g model','g fabric','g style','g colour','g setting']
TOP8={}
src_is=lambda i,d:I[i]['role']==d
def prod(sex,srcs,dst,part=0,of=1):
    ss,C,ci,cand,cut,bs,kind=data(sex,dst); m=len(C); side={'top':'U','bottom':'L','full':'F'}[dst]
    cid=[max(cand[c],key=lambda i:I[i]['n']) for c in C]; g_of=lambda i:I[i]['g']
    keepC=[j for j in range(m) if g_of(cid[j])]; bits=np.array([g_of(i)[4] if g_of(i) else -1 for i in cid]); EX=np.array([g_of(i)[8] if g_of(i) else (100,)*11 for i in cid],float); KD=[g_of(i)[5] if g_of(i) else 0 for i in cid]
    CX=[g_of(i)[3] if g_of(i) else 0 for i in cid]; CXS=[g_of(i)[6] if g_of(i) else 0 for i in cid]
    chains='U' if side=='U' else 'L' if side=='L' else 'UL'
    LVc={h:np.array([lev(sex,b,h) if b>=0 else 9 for b in bits]) for h in 'UL'}
    lv=[onehot(kind),onehot([a+'/'+b for a,b in zip(kind,bs)]),onehot([a+'/'+b for a,b in zip(kind,cut)]),(np.arange(m),m)]
    # wardrobe -> models of the target place
    OWNS=collections.defaultdict(CC)
    for s in ss: OWNS[wear[s]['k']][ci[I[one(wear[s],dst)]['model']]]+=1
    Q=[]; allk=sorted(wear)[part::of]
    for s in allk:
        v=wear[s]
        if v['sex']!=sex or not v['k']: continue
        i=next((x for x in (one(v,r) for r in srcs) if x and I[x]['g'] and I[x]['model']),0)
        t=[]
        if i:
            gb=I[i]['g'][4]; h=side if side!='F' else ('L' if lev(sex,gb,'L') else 'U'); l=lev(sex,gb,h) if src_is(i,dst) else max(lev(sex,gb,h),3)
            t=[j for j in OWNS[v['k']] if LVc[h][j]<l]
        Q.append((s,i,'',0,np.ones(m,bool),t))
    n=len(Q)
    if n<40: print(sex,src,dst,'too few',n); return
    nw=CC(wear[q[0]]['k'] for q in Q); we=np.array([1/nw[wear[q[0]]['k']] for q in Q]); fold=np.array([FOLD[wear[q[0]]['k']] for q in Q])
    # token matrices: rest of outfit (from all outfits of the target place) and the blocked garment
    def mats(rows,groups,voc=None):
        out={}; 
        for g in groups:
            vc=voc[g] if voc else {}; ii=[];jj=[]
            for a,t in enumerate(rows):
                for x in set(t[g]):
                    if voc and x not in vc: continue
                    ii.append(a); jj.append(vc.setdefault(x,len(vc)))
            out[g]=(sp.csr_matrix((np.ones(len(ii)),(ii,jj)),(len(rows),max(1,len(vc)))),vc)
        return out
    TR=mats([rest_tokens(wear[s],dst) for s in ss],GR_); TV={g:TR[g][1] for g in GR_}
    y=np.array([ci[I[one(wear[s],dst)]['model']] for s in ss]); kk=[wear[s]['k'] for s in ss]; na=CC(kk); w=np.array([na[k]**-.5 for k in kk]); foldA=np.array([FOLD[k] for k in kk])
    ss_t=[stok(s) for s in ss]; TR.update(mats(ss_t,ST_[:8])); TV.update({g:TR[g][1] for g in ST_[:8]})
    def qrest(q):
        v=dict(wear[q[0]]); v['ids']=[i for i in v['ids'] if i!=q[1]]; return rest_tokens(v,dst)
    XQ=mats([qrest(q) for q in Q],GR_,TV); XQ.update(mats([stok(q[0]) for q in Q],ST_[:8],TV)); GQ=mats([gtok(q[1]) if q[1] else {g:[] for g in GT} for q in Q],GT)
    U=sorted(set(kk)|{wear[q[0]]['k'] for q in Q}); ui={k:j for j,k in enumerate(U)}; vt={}; ii=[];jj=[]
    for k in U:
        for t in PT_[k]: ii.append(ui[k]); jj.append(vt.setdefault(t,len(vt)))
    F=sp.csr_matrix((np.ones(len(ii)),(ii,jj)),(len(U),len(vt))); F=F@sp.diags(np.log((len(U)+1)/(np.asarray(F.sum(0)).ravel()+.5))); nr=np.sqrt(np.asarray(F.multiply(F).sum(1)).ravel()); nr[nr==0]=1; F=sp.diags(1/nr)@F; SIM=(F@F.T).toarray(); UF=np.array([FOLD[k] for k in U])
    OWN=np.zeros((len(U),m)); 
    for k,c in OWNS.items():
        for j,x in c.items(): OWN[ui[k],j]=x/sum(c.values())
    reg=[0,1,2,3,4,5,6] if side=='U' else [7,8,9,10] if side=='L' else list(range(11))
    NAMES=['popularity']+['rest '+g for g in GR_[:-1]]+['person tags','like people']+GT+['exposure closeness']+ST_[:8]+GAPS
    uq=np.array([ui[wear[q[0]]['k']] for q in Q]); OK=np.stack([q[4] for q in Q])
    # rows blocked garment -> truth
    pr=[(a,j) for a,q in enumerate(Q) for j in q[5]]; pa=np.array([a for a,_ in pr]); py=np.array([j for _,j in pr]); pw=np.array([we[a]/len(Q[a][5])**.5 for a,_ in pr])
    E_=np.array([(I[q[1]]['g'][8] if q[1] else (100,)*11) for q in Q],float)
    dist=np.zeros((n,m)); 
    for r in reg: d=E_[:,r][:,None]-np.minimum(EX[:,r],100)[None]; dist+=np.abs(d)+np.maximum(-d,0)
    av=lambda f,d:np.array([np.mean([num(i,f,d) for i in cand[c]]) for c in C]); mf,mw,mm_=av('formality',2.),av('warmth',1.5),av('means_score',0.)
    MS_={'destitute':-1.5,'low':-.8,'middle':0,'middle to high':.5,'high':1.1}
    qf=np.array([num(q[1],'formality',2.) for q in Q]); qw=np.array([num(q[1],'warmth',1.5) for q in Q]); qm=np.array([MS_.get(OT.get(q[0],{}).get('means',''),0.) for q in Q])
    fitc=np.array([CC(I[i]['fit'] for i in cand[c]).most_common(1)[0][0] for c in C]); fitq=np.array([(I[q[1]]['fit'] if q[1] else '') for q in Q]); basec=np.array(bs); baseq=np.array([(I[q[1]]['base'] if q[1] else '') for q in Q])
    KG=np.array([[kgap(side,(I[q[1]]['g'][5] if q[1] else 0),k) for k in KD] for q in Q],float)
    ALLG=np.stack([-np.abs(qf[:,None]-mf[None]),-np.abs(qw[:,None]-mw[None])/2,-np.abs(qm[:,None]-mm_[None]),(fitq[:,None]==fitc[None])*1.,(baseq[:,None]==basec[None])*1.,-KG/2],2)
    def feats(folds,te):
        tr=np.nonzero(np.isin(foldA,folds))[0]; pop=np.zeros(m); tru=np.isin(UF,folds); pop=(OWN[tru]>0).sum(0).astype(float)
        fam=np.bincount(lv[1][0],pop)/np.bincount(lv[1][0]); f=fam[lv[1][0]]; out=[np.tile(np.log(pop+.3*f/(f.max()+1)+.1),(len(te),1))]
        for g in GR_:
            c=Counts(TR[g][0][tr],y[tr],w[tr],lv); T=XQ[g][0][te]; out.append(np.asarray(T@c.L.T)/np.sqrt(np.maximum(1,np.asarray(T.sum(1)).ravel()))[:,None])
        near=np.zeros((len(U),m)); gap=np.full((len(U),m),2.); S=SIM.copy(); S[:,~tru]=-1; S[:,OWN.sum(1)==0]=-1
        for u in np.unique(uq[te]):
            o=np.argsort(-S[u])[:40]; o=o[S[u][o]>.02]
            if len(o):
                z=S[u][o]**2; b=(z[:,None]*OWN[o]).sum(0)/z.sum(); bb=np.bincount(lv[1][0],b); near[u]=np.log(.7*b+.25*bb[lv[1][0]]/np.bincount(lv[1][0])[lv[1][0]]+.05/m)-np.log(1/m)
                gap[u][(OWN[o]>0).any(0)]=1; gap[u][(OWN[o[:10]]>0).any(0)]=0
        out.append(near[uq[te]]); q=np.isin(fold[pa],folds)
        for g in GT:
            c=Counts(GQ[g][0][pa[q]],py[q],pw[q],lv); T=GQ[g][0][te]; out.append(np.asarray(T@c.L.T)/np.sqrt(np.maximum(1,np.asarray(T.sum(1)).ravel()))[:,None])
        out.append(-dist[te]/100)
        for g in ST_[:8]:
            c=Counts(TR[g][0][tr],y[tr],w[tr],lv); T=XQ[g][0][te]; out.append(np.asarray(T@c.L.T)/np.sqrt(np.maximum(1,np.asarray(T.sum(1)).ravel()))[:,None])
        lab_=np.array([{'low':-1.,'high':1.3}.get(CC(GT_.get(i,{}).get('designer_class','') for i in cand[c]).most_common(1)[0][0],0.) for c in C]); sm=np.array([MSW.get(k,np.nan) for k in U]); ok_=tru&~np.isnan(sm)
        a_=(OWN[ok_]>0); mt=(a_*sm[ok_][:,None]).sum(0)+1.0*lab_*.5; mt=mt/(a_.sum(0)+1.0)
        for z in range(ALLG.shape[2]): out.append(ALLG[te][:,:,z] if z!=2 else -np.abs(qm[te][:,None]-mt[None]))
        return np.stack(out,2),gap[uq[te]]
    def fit(A,te,use):
        A=A[:,:,use]; ok=OK[te]; ix={a:b for b,a in enumerate(te)}; sel=[z for z in range(len(pr)) if pa[z] in ix]; r=np.array([ix[pa[z]] for z in sel]); yy=py[sel]; ww=pw[sel]/pw[sel].sum(); rw=np.bincount(r,ww,minlength=len(te))
        def f(b):
            Z=np.where(ok,A@b,-1e9); Z=Z-Z.max(1,keepdims=True); E=np.exp(Z); S_=E.sum(1,keepdims=True); E/=S_
            lp=Z[r,yy]-np.log(S_[r,0]); G_=np.einsum('ij,ijk->ik',E,A)
            return -(ww*lp).sum()+.002*(b*b).sum(), -((ww[:,None]*A[r,yy]).sum(0)-(rw[:,None]*G_).sum(0))+.004*b
        return minimize(f,np.full(A.shape[2],.2),jac=True,method='L-BFGS-B',bounds=[(0,None)]*A.shape[2],options=dict(maxiter=60)).x
    import glob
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
    D_='C:/NPC-Work/tags/fix/'
    for a in sys.argv[1:]:
        t0=time.time(); sex,srcs,dst=a.split(':'); r=prod(sex,srcs.split(','),dst); pickle.dump(r,open(D_+'prod_%s_%s.pkl'%(sex,dst),'wb')); print(a,r[3].shape,'%.0fs'%(time.time()-t0))
