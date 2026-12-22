"""ev.py SUB : first pick and any of the first 8, judged by the clothes-only judge and by plain story faults"""
import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
T_=open('C:/NPC-Work/tags/fix/jud.py',encoding='utf-8').read().split("if __name__=='__main__'")[0]; exec(T_)
import sys; B,CL,V,fold=pickle.load(open(O+'judge.pkl','rb')); X_=open('C:/NPC-Work/tags/fix/test.py',encoding='utf-8').read()
import random
exec("def judge_all"+X_.split("def judge_all")[1].split("if __name__=='__main__'")[0])
RD={}
for f in glob.glob(O+sys.argv[1]+'/ready_*.pkl'): RD.update(pickle.load(open(f,'rb')))
rng=random.Random(5); cs=[(s,c) for s in RD for c in RD[s] if RD[s][c][0] and OT[s]['street_crowd'] and cls(OT[s])]; q=rng.sample(cs,min(9000,len(cs))); W=CC(OT[s]['wardrobe'] for s,_ in q)
high=lambda ids:any(GT[i]['designer_class']=='high' for i in ids if i in GT); ROUGH=('unkempt','worn','ripped','distressed')
print('#',sys.argv[1],'outfits',len(RD),'cells',len(cs),'empty',sum(not RD[s][c][0] for s in RD for c in RD[s]),'under 8:',sum(len(RD[s][c][0])<8 for s,c in cs))
for name,pick in(('first',lambda E:E[0]),('any of 8',lambda E:rng.choice(E[:8])),('any of 24',lambda E:rng.choice(E))):
    rows=[];F=CC();N=CC();cut=collections.defaultdict(CC);dist=[]
    for s,c in q:
        o=OT[s]; e=pick(RD[s][c][0]); base=MEMB[s]; rows.append((s,[i for i in base if i not in e[2]]+list(e[0]))); g=[GT[i] for i in e[0]]; N['all']+=1; F.update(set(faults(s,e[0],[]))); dist.append(e[5])
        if o['means_game_label']=='low': N['low']+=1; F['HIGH on low']+=high(e[0]) and not high(base)
        if o['condition'] in('dirty and worn','well worn'): N['worn']+=1; F['WORN gets rough']+=any(x['condition'] in ROUGH for x in g); F['WORN gets neat/high']+=any(x['condition']=='neat' or x['designer_class']=='high' for x in g)
        if o['garment_occasion']=='sport': N['sport']+=1; F['SPORT left with none']+=not any(GT[i]['occasion']=='sport' or 'sport' in GT[i]['settings'] for i in rows[-1][1] if i in GT)
        if o['world'].startswith('uniform:') and o['person_group'] in('police','security'): N['force']+=1; F['FORCE no uniform left']+=not any(GT[i]['world'].startswith('uniform') for i in rows[-1][1] if i in GT)
        for x in g:
            if x['role']=='top': cut[o['sex'],c][x['model']]+=1
    r,y=judge_all(rows); w=np.array([1/W[OT[s]['wardrobe']] for s,_ in rows]); w/=w.sum()
    top=[max(v.values())/sum(v.values()) for v in cut.values() if sum(v.values())>150]
    print('%-9s judge 1st %.1f in3 %.1f | distance %.2f | commonest top cut %.0f%%'%(name,100*(w*(r<1)).sum(),100*(w*(r<3)).sum(),np.mean(dist),100*np.mean(top)),' '.join('%s %.1f'%(k,100*F[k]/N[n]) for k,n in(('HIGH on low','low'),('WORN gets rough','worn'),('WORN gets neat/high','worn'),('SPORT left with none','sport'),('FORCE no uniform left','force'))))
    print('          ',' | '.join('%s %.2f'%(k,100*v/N['all']) for k,v in sorted(F.items()) if k[:4].upper()!=k[:4]))
