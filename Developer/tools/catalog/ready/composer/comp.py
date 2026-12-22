"""Ready substitutes ahead of time. python -I comp.py PART OF [seconds]  -> ready_PART.pkl
entry: (given items, given ways, items taken off, bits shown after the conflict check and way pass, score, steps, pieces lost, how)"""
import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
from cand import *; import time,os
load_extra(); K=24; LAMB=float(os.environ.get('LAMB','1')); WZ=float(os.environ.get('WZ','.6')); MCP=float(os.environ.get('MCP','.7')); LOWER=0x601e6c; UPP=0x7fffff^LOWER
OUT=pickle.load(open(O+'out0.pkl','rb')); I=FI; WE=FE[1]
def lsm(z): z=z-z.max(); return z-np.log(np.exp(z).sum())
PR={}
def prod(sx,dst):
    if (sx,dst) not in PR:
        try: ss,g0,C,Z,_=pickle.load(open(O+'prod_%s_%s.pkl'%('FM'[sx-1],dst),'rb')); PR[sx,dst]=({s:n for n,s in enumerate(ss)},{c:j for j,c in enumerate(C)},Z)
        except FileNotFoundError: PR[sx,dst]=None
    return PR[sx,dst]
SHV={}
def shelf(sx,dst):
    if (sx,dst) not in SHV:
        sh=Shelf(sx,dst); p=prod(sx,dst); sh.mj=np.array([p[1].get(m,-1) for m in sh.model]) if p else np.full(len(sh.a),-1); SHV[sx,dst]=sh
    return SHV[sx,dst]
LAYR=pickle.load(open(O+'lay.pkl','rb'))
class LayerShelf(Shelf):
    def __init__(s,sex):
        keep=dict(DONOR); DONOR.clear(); DONOR.update({i:v for (i,x),v in LAYR.items() if x==sex and i in GT}); s.sex=sex
        try: Shelf.__init__(s,sex,'layer')
        finally: DONOR.clear(); DONOR.update(keep)
        s.mj=np.full(len(s.a),-1); s.side='U'; s.pg=collections.defaultdict(lambda:np.zeros(len(s.a)))
        for n,i in enumerate(s.ids):
            for g,c in PERC.get(i,{}).get('group',{}).items(): s.pg[g][n]=c
def lrank(sx,o):
    if (sx,'layer') not in SHV: SHV[sx,'layer']=LayerShelf(sx)
    sh=SHV[sx,'layer']; gd=sh.guard(o); mo=MN.get(o['means'],1); d=np.abs(sh.mean-mo); g=sh.pg[o['person_group']]
    z=np.log(g+.15*sh.pop/(1+.1*sh.pop)+.03); z=lsm(z)+(2. if o['poor'] else 1.)     # as likely as a top of the same popularity
    f=num(o,'formality',2.); S=.75+np.where(d==0,0,np.where(d==1,.5,2.))+.5*np.maximum(0,np.abs(sh.form-f)-.5)+np.where(sh.warm>=3,.75 if o['season']=='hot' or o['place'] in WATER else .25,0)+np.where(sh.viv&(o['vivid']>0),.5,0)
    S=S+np.where(sh.rough,0 if o['poor'] else .5,0)
    if o['garment_occasion']=='sport': S=S+np.where(np.isin(sh.oc,['sport']),0,.75)
    return sh,z-LAMB*far(S)-3.*(gd==1),S,gd
# pairs the designers make: top model x bottom model, backed off to kinds
PM=CC(); PA=CC(); PB=CC(); KM=CC(); KA=CC(); KB=CC(); PN=0; seenp=set()
for s,v in WE.items():
    t=[i for i in v['ids'] if I[i]['role']=='top' and I[i]['model']][:1]; b=[i for i in v['ids'] if I[i]['role']=='bottom' and I[i]['model']][:1]
    if t and b:
        a,c=I[t[0]]['model'],I[b[0]]['model']; ka,kc=I[t[0]]['kind'],I[b[0]]['kind']; q=(v['k'],a,c)
        if q in seenp: continue
        seenp.add(q); sx=v['sex']; PN+=1; PM[a,c]+=1; PA[a]+=1; PB[c]+=1; KM[sx,ka,kc]+=1; KA[sx,ka]+=1; KB[sx,kc]+=1
KS={sx:sum(v for (a,b),v in KA.items() if a==sx) for sx in 'FM'}
import functools
@functools.lru_cache(None)
def plift(sx,a,c,ka,kc):
    kl=(KM[sx,ka,kc]+1)/(KA[sx,ka]*KB[sx,kc]/max(1,KS[sx])+1); e=PA[a]*PB[c]/max(1,KS[sx]); return float(np.log((PM[a,c]+3*kl)/(e+3)))
far=lambda S:S+2*np.maximum(0,S-2.5)
def rank(sx,dst,s,o,g0,rest):
    """score of every candidate for this place: (score, steps, guard)"""
    sh=shelf(sx,dst); S=steps(sh,o,g0,rest); gd=sh.guard(o); p=prod(sx,dst)
    if p and s in p[0]:
        z=lsm(p[2][p[0][s]].astype(float)); lo=np.percentile(z,15); z=np.where(sh.mj>=0,z[sh.mj],lo)
    else: z=np.log(sh.pop+.5)-np.log((sh.pop+.5).sum())
    # colleagues' and the same job's own clothes first
    ev=S*0; pg=o['person_group']
    if o['world'].startswith('uniform'): ev=jobs(sh,pg,o['job'])
    return WZ*z-LAMB*far(S)-3.*(gd==1)+ev,S,gd
JB={}
def jobs(sh,pg,job):
    k=(id(sh),pg,job)
    if k not in JB:
        a=[]
        for i in sh.ids:
            e=PERC.get(i,{}); u=GT[i]['world'].startswith('uniform'); g=e.get('group',{}).get(pg,0) if pg else 0; j=e.get('job',{}).get(job,0) if job else 0
            a.append((1.5 if u and g else 0)+(.75 if g else 0)+(1. if j else 0))
        JB[k]=np.array(a)
    return JB[k]
def check(sx,L,off,give):
    """the finished list as the game treats it -> (bits, lost, unmeasured) or None when a given piece comes off"""
    rows=[(i,w,l) for i,w,l in L if i not in off]; n=len(rows); rows+=[(i,w,None) for i,w in give]
    on=stay([kind(i,w) for i,w,_ in rows],[l for *_,l in rows])
    if not all(on[n:]): return None
    lost=sum(1 for (i,w,_),x in zip(rows[:n],on) if not x and (slot_of(i,w) not in(8,9)))
    keep=[(i,w) for (i,w,_),x in zip(rows,on) if x]; W=waypass(keep); ws=[worn(i,w) for (i,_),w in zip(keep,W) if i in G]
    b,_,_,_,_,un=judge(sx,ws); return b,lost,un,any(x and x[1]&128 for x in ws)
def compose(s):
    o=OT[s]; sx,L,on,K0,W0,ask,wb,pres,unk=OUT[s]; ids=[i for i,_ in K0]; L=[(i,w,l) for (i,w,l),x in zip(L,on) if x]
    sl={i:(slot_of(i,w) or G[i][1]) for i,w in K0 if i in G}; bits_of={i:worn(i,w) for (i,_),w in zip(K0,W0) if i in G}
    rv=lambda i:(sum(min(100,e) for e in bits_of[i][5]))
    U=[i for i in sl if sl[i] in(1,2,3,14)]; B=[i for i in sl if sl[i] in(4,5,6,11,15)]; F7=[i for i in sl if sl[i]==7]; F12=[i for i in sl if sl[i] in(12,13,16,17)]; BR=[i for i in sl if sl[i]==8]; BF=[i for i in sl if sl[i]==9]
    had=any(x and x[1]&128 for x in bits_of.values()); kept_un=unk; pool={}; order_={}; ver={}; RK={}
    def rk(dst,g0,off):
        k=(dst,g0)
        if k not in RK: RK[k]=rank(sx,dst,s,o,g0,[i for i in ids if i not in off])
        return RK[k]
    def ck(off,give):
        k=(off,give)
        if k not in ver: ver[k]=check(sx,L,off,give)
        return ver[k]
    cells={}
    for (t,b),m in ST[sx]:
        bad=wb&m
        if not bad: continue
        up,lo=bool(bad&UPP),bool(bad&LOWER)
        if F7: up=lo=True
        elif F12: up,lo=up or not U,lo or not B
        need=had or lo and not B and not F7 and not F12
        key=(m,up,lo); lu,ll=level(sx,wb); du,dl=min(lu,t),min(ll,b); plans=[]
        def lst(dst,g0,off,mask,n,lv=True,extra=0.):
            sh=shelf(sx,dst); q,S,gd=rk(dst,g0,off); ok=(sh.bits&mask==0)&(gd<2)
            for z in range(1):
                if not ok.any(): return []
            pen=np.zeros(len(sh.a))
            if lv:
                if sh.side!='L': pen+=.6*np.maximum(0,du-sh.lu)
                if sh.side!='U': pen+=.6*np.maximum(0,dl-sh.ll)
            v=np.where(ok,q-pen,-1e9); k_=min(n,int(ok.sum())); a=np.argpartition(-v,k_-1)[:k_]; a=a[np.argsort(-v[a],kind='stable')]
            return [(float(v[x])+extra,float(S[x]),int(gd[x]),sh,int(x)) for x in a]
        cu=(max(U,key=rv) if U else max(F7+F12,key=rv) if F7+F12 else BR[0] if BR else 0); cb=(max(B,key=rv) if B else max(F7+F12,key=rv) if F7+F12 else BF[0] if BF else 0)
        offU=frozenset(U+(F7+F12 if up else [])); offB=frozenset(B+(F7+F12 if lo else [])); swimmy=False
        def single(side,dst,c0,off,how,extra=0.):
            for v,S,gd,sh,x in lst(dst,c0,off,m,160,extra=extra): plans.append((v,S,gd,off,((sh.ids[x],sh.way[x]),),how))
        LY=[i for i in sl if sl[i] in(10,18)]; armour=any(GT[i]['oddness'] or GT[i]['world']!='ordinary' for i in LY)
        def layers(n):
            if 1 or armour or o['world'].startswith('uniform:') or not(U or F7) : return []
            sh,q,S,gd=lrank(sx,o); ok=(gd<2)&(sh.bits&LV[sx][0]==0); v=np.where(ok,q-1.2*(t>0)-.6*(t>1),-1e9); a=np.argsort(-v,kind='stable')[:min(n,int(ok.sum()))]; return [(float(v[x]),float(S[x]),int(gd[x]),sh,int(x)) for x in a]
        if up and not (F7 and wb&m&LOWER) and t<4:
            offl=frozenset(LY)
            if not (bad&LOWER):
                for v,S,gd,sh,x in layers(60): plans.append((v,S,gd,offl,((sh.ids[x],sh.way[x]),),'layer added' if not LY else 'layer changed'))
            elif not F7:
                for v,S,gd,sh,x in layers(14):
                    for v2,S2,gd2,sh2,x2 in lst('bottom',cb,offB,m,14):
                        if sh.viv[x] and sh2.viv[x2] and o['vivid']<2: continue
                        plans.append(((v+v2)/2-.1,(S+S2)/2,max(gd,gd2),offl|offB,((sh.ids[x],sh.way[x]),(sh2.ids[x2],sh2.way[x2])),'layer and bottom'))
        if up and lo:
            if F7 or any(sl[i]==13 for i in F12):
                f0=(F7+F12)[0]; off=offU|offB
                for v,S,gd,sh,x in lst('full',f0,off,m,120): plans.append((v,S,gd,off,((sh.ids[x],sh.way[x]),),'one piece'))
            if sx==1 and swimmy and (BR or BF or any(sl[i]==12 for i in F12) or not U):
                off=frozenset(U+B+F7+F12+BR+BF)
                for v,S,gd,sh,x in lst('swimsuit',([i for i in F12 if sl[i]==12] or BR or BF or [0])[0],off,m,60,extra=1.): plans.append((v,S,gd,off,((sh.ids[x],sh.way[x]),),'swimsuit'))
            off=offU|offB; a=lst('top',cu,off,m,60); c=lst('bottom',cb,off,m,60); base=-2. if F7 else 0.
            def spread(l,n):
                cnt=CC(); r=[]
                for e in l:
                    f=e[3].model[e[4]] or e[3].fam[e[4]]
                    if cnt[f]<2: cnt[f]+=1; r.append(e)
                    if len(r)==n: break
                return r
            sxl='FM'[sx-1]
            for v,S,gd,sh,x in spread(a,22):
                for v2,S2,gd2,sh2,x2 in spread(c,22):
                    if sh.viv[x] and sh2.viv[x2] and o['vivid']<2: continue
                    pl=plift(sxl,sh.model[x],sh2.model[x2],I.get(sh.ids[x],{}).get('kind',''),I.get(sh2.ids[x2],{}).get('kind',''))
                    if pl<-1.6: continue
                    plans.append(((v+v2)/2+.6*pl+base,(S+S2)/2,max(gd,gd2),off,((sh.ids[x],sh.way[x]),(sh2.ids[x2],sh2.way[x2])),'top and bottom'))
        elif up:
            if len(U)>1:
                for i in sorted(U,key=rv):
                    kb=judge(sx,[bits_of[j] for j in sl if j!=i and j in bits_of])[0]; mk=m&kb; off=frozenset([i])
                    for v,S,gd,sh,x in lst('top',i,off,mk,40,extra=2.):
                        if kgap('U',G[i][7],int(sh.kd[x]))<=1: plans.append((v,S,gd,off,((sh.ids[x],sh.way[x]),),'one layer'))
            if not U and not F12 and sx==1 and not m&(1<<20): single('U','bra',BR[0] if BR else 0,frozenset(BR),'bare half')
            single('U','top',cu,offU,'top')
            if sx==1 and swimmy and not U and not B and BR and not m&(1<<21):
                off=frozenset(BR+BF+F12)
                for v,S,gd,sh,x in lst('swimsuit',BR[0],off,m,60,extra=1.5): plans.append((v,S,gd,off,((sh.ids[x],sh.way[x]),),'swimsuit'))
        else:
            if not B and not F12 and not m&(1<<21 if sx==1 else 1<<22): single('L','briefs',BF[0] if BF else 0,frozenset(BF),'bare half')
            single('L','bottom',cb,offB,'bottom')
        plans.sort(key=lambda p:-p[0]); got=[]; mc=CC(); cc=CC(); tried=0; ref=CC()
        # best first; a model or colour already on the list steps back, so the list is broad
        import heapq
        hp=[(-p[0],n) for n,p in enumerate(plans)]; heapq.heapify(hp); cost={}
        while hp and len(got)<K and tried<700:
            v,n=heapq.heappop(hp); p=plans[n]; gv=p[4]
            fs=[G[i][9] or i for i,_ in gv]; cs=[(G[i][9] or i,GT[i]['colour']) for i,_ in gv]; pn=MCP*sum(mc[f] for f in fs)/len(fs)+.8*sum(cc[c] for c in cs)/len(cs)
            if pn-cost.get(n,0)>1e-6: cost[n]=pn; heapq.heappush(hp,(-(p[0]-pn),n)); continue
            tried+=1; r=ck(p[3],gv)
            if r is None: ref['a given piece would come off']+=1; continue
            nb,lost,un,hd=r
            if need and not hd: ref['nothing hides the lower body']+=1; continue
            if nb&m: ref['shows blocked']+=1; continue
            if un>kept_un: ref['unmeasured']+=1; continue
            if nb&~wb: ref['bares something new']+=1; continue
            if lost and len(got)+len(hp)>40: ref['takes off something kept']+=1; continue
            for f in fs: mc[f]+=1
            for c in cs: cc[c]+=1
            got.append((tuple(i for i,_ in gv),tuple(w for _,w in gv),tuple(sorted(p[3]&set(ids))),nb,round(p[0],2),round(p[1],2),lost,p[2],p[5]))
        cells[t,b]=(got,tried,dict(ref))
    return cells
if __name__=='__main__':
    me,of=int(sys.argv[1]),int(sys.argv[2]); lim=float(sys.argv[3]) if len(sys.argv)>3 else 80; f=O+os.environ.get('SUB','')+'ready_%d.pkl'%me
    try: R_=pickle.load(open(f,'rb'))
    except FileNotFoundError: R_={}
    ev=int(os.environ.get('EVERY','1')); t0=time.time(); todo=[s for s in sorted(OUT) if OT[s]['settings_blocked'] and OT[s]['wardrobe'].lower() not in('e472b687','ae2449ef')][::ev][me::of]; n=0
    for s in todo:
        if s in R_: continue
        if time.time()-t0>lim: break
        R_[s]=compose(s); n+=1
    pickle.dump(R_,open(f,'wb')); print(me,'done',len(R_),'of',len(todo),'this run',n,'%.0fs'%(time.time()-t0))
