"""Candidates per body and place as arrays; the story distance (steps) between an outfit's blocked garment and each candidate."""
from guard import *; import numpy as np
ALIKE={'U':{0:[[22,23],[25,24,30,33],[28,26]],21:[[24,22],[26,23],[25]],22:[[22,33,23],[30,25],[28,24]],23:[[23],[22,25],[24,28,30]],24:[[24,26],[23,25],[22,27]],25:[[25],[27,23,28],[26,30,31]],26:[[26,24],[25,31],[23,27]],27:[[27],[25,28],[29,26]],28:[[28],[30,27,29],[25,31]],29:[[29],[28,30],[27]],30:[[30],[28,29,22],[25,23]],31:[[31],[28,25],[27,26]],32:[[32],[27,28],[29,25]],34:[[34],[25],[28]],40:[[30,33,22],[23,28],[25,29]]},
 'L':{0:[[2,3,4,7],[9,5],[8,12,11]],2:[[2,4],[3,9],[8,11]],3:[[3],[2,11,12],[4,9]],4:[[4],[8,9,2],[3,7,12]],5:[[5,7],[6],[4,9,12]],6:[[6],[5,7],[10,9]],7:[[7],[5,6,9],[8,4]],8:[[8],[9],[10,12,11]],9:[[9],[8,10],[11,4]],10:[[10],[9,6],[8]],11:[[11,12],[9,3],[8]],12:[[12],[11,8],[9]],13:[[13],[9],[8,10]],14:[[14],[11],[9]],40:[[7,5,6],[10],[9]]},
 'F':{40:[[40],[41,42],[43]],41:[[41],[40],[43,42]],42:[[42],[40,43],[41]],43:[[43],[42,40],[41]],47:[[47],[43],[41]]}}
AL={20:0,46:0,47:0,1:0,50:0,33:22,48:32,44:34,41:40,42:40,43:40}
def kgap(side,w,g):
    if g==w and g: return 0
    if side!='F': w={49:26 if side=='U' else 11,48:32 if side=='U' else 13,44:34 if side=='U' else 14}.get(w,AL.get(w,w))
    return next((n for n,l in enumerate(ALIKE[side].get(w,[])) if g in l),3)
KSTEP=np.array([0,.5,1.,2.])
OCCB={'swimming':1,'everyday':2,'night out':3,'business or formal':4,'work':5,'sport':6,'sleep or home':7,'undressed':8,'costume':9,'diving':1,'elegant dress':4,'beach, pool or boat day':1,'party':3,'nudist bathing':1,'evening wear':4,'stage dancing':3,'funeral':4}
MN={'destitute':0,'low':0,'middle':1,'high':2}
I_G=None
FE=pickle.load(open(T+'grammar/feat.pkl','rb')); FI=FE[0]
class Shelf:
    def __init__(s,sex,dst):
        sl={'top':(1,2,3,14),'bottom':(4,5,6,11,15),'full':(7,13),'swimsuit':(12,),'bra':(8,),'briefs':(9,),'layer':(10,18)}[dst]; s.side={'top':'U','bra':'U','bottom':'L','briefs':'L'}.get(dst,'F')
        ids=[]
        for i,(w,own) in DONOR.items():
            x=worn(i,w)
            if x and x[2] is not None and x[3]==sex and not x[1]&(SHEER|PROXY) and x[0] in sl and i not in CHILD and i in GT: ids.append(i)
        s.ids=sorted(ids); s.a=np.array(s.ids); s.way=[DONOR[i][0] for i in s.ids]; s.w=[worn(i,DONOR[i][0]) for i in s.ids]; s.bits=np.array([x[4] for x in s.w],np.int64); s.exp=np.array([x[5] for x in s.w],float)
        s.kd=np.array([G[i][7] for i in s.ids]); s.ctx=np.array([G[i][3] for i in s.ids]); s.cxs=np.array([G[i][8] for i in s.ids]); s.fam=np.array([G[i][9] for i in s.ids])
        g=[GT[i] for i in s.ids]; f=lambda k,d:np.array([num(x,k,d) for x in g]); s.form=f('formality',2.); s.warm=f('warmth',1.5); s.mean=np.array([MN.get(x['means'],1) for x in g]); s.mconf=f('means_conf',0.)
        s.col=np.array([x['colour'] or '?' for x in g]); s.cf=np.array([x['colour_family'] or '?' for x in g]); s.viv=np.array([x['tone']=='vivid' for x in g]); s.pat=np.array([x['pattern'] not in('','plain') for x in g]); s.rough=np.array([x['condition'] in('unkempt','worn','ripped','distressed') for x in g]); s.fab=np.array([x['fabric'] or '?' for x in g]); s.fit=np.array([x['fit'] or '?' for x in g]); s.typ=np.array([x['type'] or '?' for x in g])
        s.hex=np.array([[int(x['hex'][k:k+2],16) for k in(0,2,4)] if len(x['hex'])==6 else [np.nan]*3 for x in g],float); s.pop=f('worn_models',0.); s.model=[FI[i]['model'] if i in FI else '' for i in s.ids]
        s.oc=np.array([x['occasion'] for x in g]); s.lu=np.array([level(sex,int(b))[0] for b in s.bits]); s.ll=np.array([level(sex,int(b))[1] for b in s.bits]); s.kinds=[kind(i,w) for i,w in zip(s.ids,s.way)]; s.gc={}
        s.garm=g
    def guard(s,o):
        k=(o['_hi'],o['condition'],o['world'],o['person_group'],o['job'],o['poor'],o['means'],o['means_conf'] if o['means'] in('high','low') else '',o['means_game_label'],o['condition'] in('clean',''),o['garment_occasion'],o['occasion'],o['place'] in WATER,o['age']=='old',o['vivid']==0,o['season'])
        if k not in s.gc: s.gc[k]=np.array([guard(o,i) for i in s.ids],np.int8)
        return s.gc[k]
def want(o,g0,rest):
    """setting of what comes off: its own; a plain street piece takes the setting of the rest"""
    x=G.get(g0); c=x[3] if x else 0
    if c in(0,2,8):
        v=[0]*10
        for j in rest:
            if j in G and G[j][3]: v[G[j][3]%10]+=1 if G[j][3]==2 else 4
        v[8]=0; suits=x[8] if x and c==2 else 1023; b=[k for k in range(1,10) if v[k] and suits>>k&1]
        if b: c=max(b,key=lambda k:(v[k],-k))
        elif not c or c==8: c=OCCB.get(o['garment_occasion']) or OCCB.get(o['occasion']) or 2
    return c
def steps(sh,o,g0,rest,parts=False):
    x=GT.get(g0,{}) if g0 else {}; k0=G[g0][7] if g0 in G else 0; ctx=want(o,g0,rest)
    kt=np.array([KSTEP[kgap(sh.side,k0,k)] for k in range(64)]); a=kt[np.minimum(sh.kd,63)]
    b=np.where(sh.ctx==ctx,0,np.where(sh.cxs>>ctx&1,.5,1.5))
    mo=MN.get(o['means'],1); d=np.abs(sh.mean-mo); c=np.where(d==0,0,np.where(d==1,.5,2.))*min(1,num(o,'means_conf',.5)/.75)
    f0=num(x,'formality',num(o,'formality',2.)) if x else num(o,'formality',2.); f0=max(f0,1.) if x.get('occasion') in('swim','intimate_home') else f0
    e=.5*np.maximum(0,np.abs(sh.form-f0)-.5); h=.25*np.maximum(0,np.abs(sh.warm-num(x,'warmth',1.5))-1)
    r=o['condition'] in('well worn','dirty and worn') or int(o['disheveled'] or 0)>0; r0=x.get('condition') in('unkempt','worn','ripped','distressed'); q=np.where(sh.rough==(r0 or r),0,np.where(sh.rough,1.,.5 if o['poor'] or r0 else .25))
    cl=x.get('colour','') ; cf=x.get('colour_family',''); cc=np.where(sh.col==cl,0,np.where(sh.cf==cf,.25,.5)) if cl else np.zeros(len(sh.a))
    v0=x.get('tone')=='vivid'; vv=np.where(sh.viv&(not v0),.5,0); p=np.where(sh.pat==(x.get('pattern','') not in('','plain')),0,.25) if x else 0
    t=dict(kind=a,setting=b,means=c,formality=e,warmth=h,condition=q,colour=cc,vivid=vv,pattern=p); s=sum(t.values())
    return (s,t) if parts else s
