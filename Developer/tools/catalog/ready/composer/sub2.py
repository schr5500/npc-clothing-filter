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
def runsub(sex,src,dst,verbose=True):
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
    Q=[]  # queries: outfit, blocked garment, allowed mask, truth
    for s,v in wear.items():
        i=one(v,src)
        if v['sex']!=sex or not v['k'] or not i or not I[i]['g'] or not I[i]['model']: continue
        if src=='bra' and (one(v,'top') or one(v,'full')) or src=='briefs' and (one(v,'bottom') or one(v,'full')): continue
        b=I[i]['g'][4]; 
        if side=='F': h='L' if lev(sex,b,'L') else 'U'
        else: h=side
        l=lev(sex,b,h) if src==dst else max(lev(sex,b,h),3)
        if not l: continue
        ok=(LVc[h]<l)
        t=[j for j in OWNS[v['k']] if ok[j]]
        if t and ok.sum()>=12: Q.append((s,i,h,l,ok,t))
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
    XQ=mats([qrest(q) for q in Q],GR_,TV); XQ.update(mats([stok(q[0]) for q in Q],ST_[:8],TV)); GQ=mats([gtok(q[1]) for q in Q],GT)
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
    E_=np.array([I[q[1]]['g'][8] for q in Q],float)
    dist=np.zeros((n,m)); 
    for r in reg: d=E_[:,r][:,None]-np.minimum(EX[:,r],100)[None]; dist+=np.abs(d)+np.maximum(-d,0)
    av=lambda f,d:np.array([np.mean([num(i,f,d) for i in cand[c]]) for c in C]); mf,mw,mm_=av('formality',2.),av('warmth',1.5),av('means_score',0.)
    MS_={'destitute':-1.5,'low':-.8,'middle':0,'middle to high':.5,'high':1.1}
    qf=np.array([num(q[1],'formality',2.) for q in Q]); qw=np.array([num(q[1],'warmth',1.5) for q in Q]); qm=np.array([MS_.get(OT.get(q[0],{}).get('means',''),0.) for q in Q])
    fitc=np.array([CC(I[i]['fit'] for i in cand[c]).most_common(1)[0][0] for c in C]); fitq=np.array([I[q[1]]['fit'] for q in Q]); basec=np.array(bs); baseq=np.array([I[q[1]]['base'] for q in Q])
    KG=np.array([[kgap(side,I[q[1]]['g'][5],k) for k in KD] for q in Q],float)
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
    def modorder(te,gap):
        out=np.full((len(te),m),-1e9); rng=np.random.default_rng(3)
        for a,qi in enumerate(te):
            s,i,h,l,ok,t=Q[qi]; g=I[i]['g']; ctx,cs,kd=g[3],g[6],g[5]
            if ctx in(0,2,8):
                vote=[0]*10
                for j in wear[s]['ids']:
                    if j!=i and I[j]['g']: vote[I[j]['g'][3]%10]+=1 if I[j]['g'][3]==2 else 4
                vote[0]=0; b=[c for c in range(1,10) if vote[c] and c!=8 and (ctx!=2 or cs>>c&1)]
                if b: c=max(b,key=lambda c:(vote[c],-c)); ctx=c; cs|=1<<c
            o=[]
            for j in np.nonzero(ok)[0]:
                c2,cs2=CX[j],CXS[j]
                cg=(1 if ctx and c2!=ctx else 0) if ctx==0 or cs2>>ctx&1 else 2 if cs2&cs&~APART else 3
                def gp(ch): x,z=(lev(sex,g[4],ch),LVc[ch][j]); return max(x-z,0)+2*max(z-x,0)
                L_=sum(gp(ch) for ch in chains)+(cg==3); own=1<<c2
                ap=bool(own&APART) and (not(1<<ctx&APART and cs2>>ctx&1) if own&(1<<7|1<<9) else not cs2>>ctx&1)
                o.append((ap<<12|L_<<4|max(min(cg,2)-1,0)<<2|min(kgap(side,kd,KD[j]),3),dist[qi,j],j))
            o.sort(); near=0
            while near<len(o):
                if near and (o[near][0]>>12 or near>=8): break
                q0=o[near][0]
                while near<len(o) and o[near][0]==q0: near+=1
            for z,(q0,d,j) in enumerate(o):
                more=bin(int(bits[j])&~g[4]).count('1')
                out[a,j]=-((0,more,q0>>2,gap[a,j],(0 if q0&3==0 else .5)+rng.random()) if z<near else (1,0,0,0,0))[0]*1e6-(more*1e4+(q0>>2)*100+gap[a,j]*10+rng.random()*(1 if q0&3 else .5) if z<near else z)
        return out
    Z=collections.defaultdict(lambda:np.full((n,m),-1e9)); WT=[]
    for t in range(5):
        te=np.nonzero(fold==t)[0]; va=np.nonzero(fold==(t+1)%5)[0]
        if not len(te) or not len(va): continue
        Av,_=feats([f for f in range(5) if f not in(t,(t+1)%5)],va); At,gap=feats([f for f in range(5) if f!=t],te); al=list(range(len(NAMES))); b=fit(Av,va,al); WT.append(b)
        G_=[i for i,x in enumerate(NAMES) if x.startswith('g ')]; R_=[i for i,x in enumerate(NAMES) if x.startswith('rest')]; PP_=[NAMES.index('person tags'),NAMES.index('like people')]; X_=[NAMES.index('exposure closeness')]; OLD_=[i for i in al if NAMES[i] not in ST_ and NAMES[i] not in GAPS]; TAGS_=[i for i in al if i not in OLD_]
        Z['all signals'][te]=At@b; Z['popularity'][te]=At[:,:,0]; Z['mod rule'][te]=modorder(te,gap); Z['chance'][te]=np.random.default_rng(0).random((len(te),m)); Z['exposure closeness'][te]=At[:,:,NAMES.index('exposure closeness')]
        for nm_,u in (('old score',OLD_),('story tags only',TAGS_),('popularity+story tags',[0]+TAGS_),('without gaps',[i for i in al if NAMES[i] not in GAPS]),('without story lifts',[i for i in al if NAMES[i] not in ST_])): Z[nm_][te]=At[:,:,u]@fit(Av,va,u)
    pickle.dump(([(x[0],x[1],x[5]) for x in Q],C,OK,Z['all signals'].astype(np.float32),we,Z['popularity'].astype(np.float32)),open('C:/NPC-Work/tags/fix/z_%s_%s_%s.pkl'%(sex,src,dst),'wb'))
    W1=we/we.sum(); res={}; lab=lv[1][0]; kl=lv[0][0]
    for q,z in Z.items():
        z=np.where(OK,z,-1e12); o=np.argsort(-z,1,kind='stable')[:,:8]; r=np.zeros(5)
        for a in range(n):
            t=set(Q[a][5]); hit=[x in t for x in o[a]]; tt={lab[x] for x in t}; tk={kl[x] for x in t}; f=next((e for e,h in enumerate(hit) if h),None)
            r+=W1[a]*np.array([hit[0],any(hit),np.mean(hit),np.mean([lab[x] in tt for x in o[a]]),np.mean([kl[x] in tk for x in o[a]])])
        TOP8[sex,src,dst,q]=([(x[0],x[1]) for x in Q],[[C[j] for j in l] for l in o])
        res[q]=dict(zip(('first_right','one_of_8_right','right_in_8','same_type_in_8','same_kind_in_8'),r))
    return dict(sex=sex,src=src,dst=dst,outfits=n,wardrobes=len(nw),models=m,allowed=float(OK.sum(1).mean()),truth=float(np.mean([len(q[5]) for q in Q])),weights=dict(zip(NAMES,np.mean(WT,0).round(2).tolist()))),res
if __name__=='__main__':
    for a in sys.argv[1:]:
        t0=time.time(); sex,src,dst=a.split(':'); r=runsub(sex,src,dst)
        if not r: print(a,'too few'); continue
        pickle.dump((r,{k:v for k,v in TOP8.items() if k[:3]==(sex,src,dst) and k[3] in('all signals','old score','popularity')}),open('C:/NPC-Work/tags/fix/sub2_%s_%s_%s.pkl'%(sex,src,dst),'wb')); print(r[0],'%.0fs'%(time.time()-t0))
        for q,v in r[1].items(): print('  %-26s'%q,' '.join('%s %.1f'%(k,100*x) for k,x in v.items()))
