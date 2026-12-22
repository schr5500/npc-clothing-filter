from cand import *
print('garments that can be given and models, by what they show at most (allowed level); ordinary world only')
for sx in(1,2):
    for dst in('top','bottom','full','swimsuit','bra','briefs'):
        sh=Shelf(sx,dst); o=np.array([g['world'] in('ordinary',) or dst in('swimsuit','bra','briefs') and g['world'] in('swim','underwear') for g in sh.garm]); r=[]
        for t in(range(5) if dst in('top','full','bra','swimsuit') else range(4)):
            ok=(sh.lu<=t if dst!='bottom' and dst!='briefs' else sh.ll<=t)&o; 
            if dst=='full': ok&=(sh.ll<=min(t,3))
            r.append('%d/%d'%(ok.sum(),len(set(sh.fam[ok]))))
        poor=[('%d/%d'%((q:=(np.array([g['poor_ok'] in p for g in sh.garm])&((sh.lu if sh.side!='L' else sh.ll)<=0))).sum(),len(set(sh.fam[q])))) for p in(('worn_by_poor',),('worn_by_poor','fits'))]
        print('FM'[sx-1],dst,len(sh.a),'items/models at level<=0,1,2..:',' '.join(r),'| fully covering for the poor (worn by poor, +worn look)',poor)
    for g in('police','security','fire service','military','prisoner','coast guard','medical','service worker'):
        c=[]
        for dst in('top','bottom','full'):
            sh=Shelf(sx,dst); q=np.array([x['world'].startswith('uniform') and grp_ev(int(x['item'],16),g)>0 for x in sh.garm]); a0=(sh.lu if dst!='bottom' else sh.ll)==0; c.append('%s %d/%d, covering %d/%d'%(dst,q.sum(),len(set(sh.fam[q])),(q&a0).sum(),len(set(sh.fam[q&a0]))))
        print('   uniform',g,'; '.join(c))
