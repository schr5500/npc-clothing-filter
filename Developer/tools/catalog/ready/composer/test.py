"""ready substitutes against the shipped mod's own simulator, random allowed clothes and the designers' covered outfits"""
exec(open('C:/NPC-Work/tags/fix/jud.py').read().split("if __name__=='__main__'")[0])
import random
B,CL,V,fold=pickle.load(open(O+'judge.pkl','rb')); OUT=pickle.load(open(O+'out0.pkl','rb')); RD={}
for f in glob.glob(O+'ready_*.pkl'): RD.update(pickle.load(open(f,'rb')))
CELL={sx:{m:c for c,m in ST[sx]} for sx in(1,2)}; UPP=0x7fffff^0x601e6c
def judge_all(rows):
    """rows: (outfit, ids after) -> P(true class), rank<=1, rank<=3"""
    X=mat([toks(vis(i)) for _,i in rows]); P=np.zeros((len(rows),len(CL))); f=np.array([fold[OT[s]['wardrobe']] for s,_ in rows])
    for k in range(5):
        if (f==k).any(): q=X[f==k]@B[k]; q-=q.max(1,keepdims=True); e=np.exp(q); P[f==k]=e/e.sum(1,keepdims=True)
    y=np.array([CL.index(cls(OT[s])) for s,_ in rows]); r=(P>P[np.arange(len(y)),y][:,None]).sum(1); return r,y
def faults(s,new,off):
    o=OT[s]; f=[]; g=[GT[i] for i in new if i in GT]
    if not g: return f
    oldv=o['vivid']; pg=o['person_group']
    if o['poor'] and any(x['poor_ok']=='no' for x in g): f.append('poor person in clothes too good')
    if o['poor'] and any(x['designer_class']=='high' or x['condition']=='neat' or num(x,'formality',2)>=3 for x in g): f.append('poor person in expensive or dressy clothes')
    if (o['means_game_label']=='high' or o['means']=='high' and num(o,'means_conf',0)>=.75) and o['condition']=='clean' and any(x['condition'] in('unkempt','worn','ripped') for x in g): f.append('clean wealthy person in worn clothes')
    if not o['world'].startswith('uniform') and any(x['world'].startswith('uniform') for x in g): f.append('uniform on a civilian')
    if o['world'].startswith('uniform:') and pg not in('','service worker') and any(grp_ev(int(x['item'],16),pg)==0 for x in g): f.append('police or force member in clothes no colleague wears')
    if o['garment_occasion']=='business or formal' and any(x['occasion'] in('sport','swim','party') for x in g): f.append('office wear became sport, swim or party wear')
    if any(x['world']=='swim' for x in g) and guard(o,next(int(x['item'],16) for x in g if x['world']=='swim'))==1: f.append('swimwear away from water')
    if o['occasion'] in('night out','evening wear','party') and any(x['world'].startswith('uniform') or x['occasion'] in('workwear',) for x in g): f.append('night out in work clothes')
    if any(x['world'] in('sleep','costume','diving') for x in g) and o['world'] not in('sleep','costume','diving','patient','street poor'): f.append('nightwear, costume or diving suit on the street')
    if any(num(x,'formality',2)-num(o,'formality',2)>=2 or num(o,'formality',2)-num(x,'formality',2)>=2 for x in g): f.append('formality two or more steps off')
    if any(x['tone']=='vivid' for x in g) and oldv==0: f.append('loud colour where there was none')
    return f
if __name__=='__main__':
    rng=random.Random(7); smp=collections.defaultdict(list); vall={}
    for fn in sorted(glob.glob(OLD+'allsets/Vall/out[0-9]*.txt')):
        for l in open(fn):
            p=l.split()
            if p[2]!='R': continue
            s=int(p[0],16)
            if s not in RD or not OT[s]['street_crowd'] or not cls(OT[s]): continue
            sx=OUT[s][0]; c=CELL[sx].get(int(p[1],16)&SEXM[sx])
            if c in RD[s] and RD[s][c][0]: vall[s,c]=([int(x,16) for x in p[3].split(',')] if p[3]!='-' else [],[int(x,16) for x in p[4].split(',')] if p[4]!='-' else [],[tuple(int(y,16) for y in x.split(':')) for x in p[5].split(',')] if p[5]!='-' else [])
    SHV={}
    def rnd(s,c):
        sx=OUT[s][0]; m=dict(ST[sx])[c]; e=RD[s][c][0][0]; new=[]
        for i in e[0]:
            d='bottom' if GT[i]['role'] in('bottom','base bottom') else 'full' if GT[i]['role'] in('dress or full','suit or overalls') else 'top'
            SHV.get((sx,d)) or SHV.update({(sx,d):Shelf(sx,d)}); sh=SHV[sx,d]; k=np.nonzero(sh.bits&m==0)[0]
            if len(k)==0: return None
            new.append(sh.ids[rng.choice(list(k))])
        return new
    allc=sorted(vall); print('outfit x setting pairs compared',len(allc),'outfits',len({s for s,_ in allc}))
    for name,sel in(('all settings',lambda c:True),('strictest (0,0)',lambda c:c==(0,0)),('tank tops, shorts and less blocked (1,1)',lambda c:c==(1,1)),('swimwear level blocked (3,2)',lambda c:c==(3,2)))[int(sys.argv[1]):int(sys.argv[1])+1]:
        q=[x for x in allc if sel(x[1])]; 
        if not q: continue
        q=rng.sample(q,min(4000,len(q))); R=collections.defaultdict(list); Fl=collections.defaultdict(CC); N=CC(); W=CC(OT[s]['wardrobe'] for s,_ in q)
        for s,c in q:
            base=MEMB[s]; E=RD[s][c][0]; g,nw,_=vall[s,c]; e=E[0]; e8=rng.choice(E[:8]); r=rnd(s,c)
            for n,ids,new in(('designers, before',base,[]),('ready, first',[i for i in base if i not in e[2]]+list(e[0]),e[0]),('ready, any of 8',[i for i in base if i not in e8[2]]+list(e8[0]),e8[0]),('mod today',[i for i in base if i not in g]+nw,nw),('random allowed',[i for i in base if i not in e[2]]+r if r else base,r or [])):
                R[n].append((s,ids)); N[n]+=1; Fl[n].update(set(faults(s,new,[])))
        print('==',name,'cases',len(q))
        for n,rows in R.items():
            r,y=judge_all(rows); w=np.array([1/W[OT[s]['wardrobe']] for s,_ in rows]); w/=w.sum(); print('  %-18s judge first %.1f%% first three %.1f%%'%(n,100*(w*(r<1)).sum(),100*(w*(r<3)).sum()),'| three by people:',' '.join('%s %.0f'%(CL[k],100*np.average(r[y==k]<3,weights=w[y==k])) for k in range(len(CL)) if (y==k).sum()>20) if name in('all settings','strictest (0,0)') else '')
        # ceiling: designers' outfits that show nothing blocked
        ok=[]; cs=sorted({c for _,c in q}); cand_=[s for s in OT if s in OUT and cls(OT[s])]
        for s in rng.sample(cand_,4000):
            c=rng.choice(cs); m=dict(ST[OUT[s][0]])[c]
            if not OUT[s][6]&m: ok.append((s,MEMB[s]))
        r,y=judge_all(ok); ty=CC(cls(OT[s]) for s,_ in q); w=np.array([ty[CL[k]] for k in y],float); nn=CC(y.tolist()); w=np.array([ty[CL[k]]/nn[k] for k in y]); w/=w.sum(); print('  %-18s judge first %.1f%% first three %.1f%% (same mix of people, outfits already allowed)'%('designers, covered',100*(w*(r<1)).sum(),100*(w*(r<3)).sum()))
        ks=sorted({k for f in Fl.values() for k in f}); 
        for k in ks: print('  fault %-52s'%k,' '.join('%s %.2f%%'%(n,100*Fl[n][k]/N[n]) for n in R if n!='designers, before'))
