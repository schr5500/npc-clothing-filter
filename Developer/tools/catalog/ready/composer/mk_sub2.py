D='C:/NPC-Work/tags/'
s=open(D+'grammar/sub.py',encoding='utf-8').read()
import re
def rep(a,b,n=1):
    global s
    assert s.count(a)>=1,a[:60]; s=s.replace(a,b,n)
rep("LV={'F'","""GT_,PERC,_m=pickle.load(open('%sdefine/gt.pkl','rb')); OT=pickle.load(open('%sdefine/ot.pkl','rb'))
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
LV={'F'"""%(D,D))
rep("    def qrest(q):","    ss_t=[stok(s) for s in ss]; TR.update(mats(ss_t,ST_[:8])); TV.update({g:TR[g][1] for g in ST_[:8]})\n    def qrest(q):")
rep("XQ=mats([qrest(q) for q in Q],GR_,TV);","XQ=mats([qrest(q) for q in Q],GR_,TV); XQ.update(mats([stok(q[0]) for q in Q],ST_[:8],TV));")
rep("NAMES=['popularity']+['rest '+g for g in GR_[:-1]]+['person tags','like people']+GT+['exposure closeness']","NAMES=['popularity']+['rest '+g for g in GR_[:-1]]+['person tags','like people']+GT+['exposure closeness']+ST_[:8]+GAPS")
rep("    def feats(folds,te):","""    av=lambda f,d:np.array([np.mean([num(i,f,d) for i in cand[c]]) for c in C]); mf,mw,mm_=av('formality',2.),av('warmth',1.5),av('means_score',0.)
    MS_={'destitute':-1.5,'low':-.8,'middle':0,'middle to high':.5,'high':1.1}
    qf=np.array([num(q[1],'formality',2.) for q in Q]); qw=np.array([num(q[1],'warmth',1.5) for q in Q]); qm=np.array([MS_.get(OT.get(q[0],{}).get('means',''),0.) for q in Q])
    fitc=np.array([CC(I[i]['fit'] for i in cand[c]).most_common(1)[0][0] for c in C]); fitq=np.array([I[q[1]]['fit'] for q in Q]); basec=np.array(bs); baseq=np.array([I[q[1]]['base'] for q in Q])
    KG=np.array([[kgap(side,I[q[1]]['g'][5],k) for k in KD] for q in Q],float)
    ALLG=np.stack([-np.abs(qf[:,None]-mf[None]),-np.abs(qw[:,None]-mw[None])/2,-np.abs(qm[:,None]-mm_[None]),(fitq[:,None]==fitc[None])*1.,(baseq[:,None]==basec[None])*1.,-KG/2],2)
    def feats(folds,te):""")
rep("out.append(-dist[te]/100); return np.stack(out,2),gap[uq[te]]","""out.append(-dist[te]/100)
        for g in ST_[:8]:
            c=Counts(TR[g][0][tr],y[tr],w[tr],lv); T=XQ[g][0][te]; out.append(np.asarray(T@c.L.T)/np.sqrt(np.maximum(1,np.asarray(T.sum(1)).ravel()))[:,None])
        lab_=np.array([{'low':-1.,'high':1.3}.get(CC(GT_.get(i,{}).get('designer_class','') for i in cand[c]).most_common(1)[0][0],0.) for c in C]); sm=np.array([MSW.get(k,np.nan) for k in U]); ok_=tru&~np.isnan(sm)
        a_=(OWN[ok_]>0); mt=(a_*sm[ok_][:,None]).sum(0)+1.0*lab_*.5; mt=mt/(a_.sum(0)+1.0)
        for z in range(ALLG.shape[2]): out.append(ALLG[te][:,:,z] if z!=2 else -np.abs(qm[te][:,None]-mt[None]))
        return np.stack(out,2),gap[uq[te]]""")
rep("X_=[len(NAMES)-1]","X_=[NAMES.index('exposure closeness')]; OLD_=[i for i in al if NAMES[i] not in ST_ and NAMES[i] not in GAPS]; TAGS_=[i for i in al if i not in OLD_]")
a=s.index("        for nm_,u in (('blocked garment only'"); b=s.index("Z[nm_][te]=At[:,:,u]@fit(Av,va,u)",a)
s=s[:a]+"        for nm_,u in (('old score',OLD_),('story tags only',TAGS_),('popularity+story tags',[0]+TAGS_),('without gaps',[i for i in al if NAMES[i] not in GAPS]),('without story lifts',[i for i in al if NAMES[i] not in ST_])): "+s[b:]
rep("At[:,:,-1]","At[:,:,NAMES.index('exposure closeness')]")
a=s.index("if __name__=='__main__':",50) if s.count("if __name__=='__main__':")>1 else s.rindex("if __name__=='__main__':")
s=s[:s.rindex("if __name__=='__main__':")]+"""if __name__=='__main__':
    for a in sys.argv[1:]:
        t0=time.time(); sex,src,dst=a.split(':'); r=runsub(sex,src,dst)
        if not r: print(a,'too few'); continue
        pickle.dump((r,{k:v for k,v in TOP8.items() if k[:3]==(sex,src,dst) and k[3] in('all signals','old score','popularity')}),open('%sdefine/sub2_%%s_%%s_%%s.pkl'%%(sex,src,dst),'wb')); print(r[0],'%%.0fs'%%(time.time()-t0))
        for q,v in r[1].items(): print('  %%-26s'%%q,' '.join('%%s %%.1f'%%(k,100*x) for k,x in v.items()))
"""%D
rep("    W1=we/we.sum(); res={}","    pickle.dump(([(x[0],x[1],x[5]) for x in Q],C,OK,Z['all signals'].astype(np.float32),we,Z['popularity'].astype(np.float32)),open('%sdefine/z_%%s_%%s_%%s.pkl'%%(sex,src,dst),'wb'))\n    W1=we/we.sum(); res={}"%D)
open(D+'define/sub2.py','w',encoding='utf-8').write(s)
