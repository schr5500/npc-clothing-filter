"""outfits.csv: one row per designer outfit with all fields"""
import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
src=open('C:/NPC-Work/tags/fix/merge.py').read().split("SHELF=set(DONOR)")[0]; exec(src)
GT,PERC,_=pickle.load(open(O+'gt.pkl','rb')); MI=pickle.load(open(O+'means.pkl','rb')); res=[]; OT={}
ACC=[('shoes','shoes|boots|flipflops|sandal'),('hat','^hat|helmet|beanie'),('eyewear','shades|specs|goggles'),('watch','watch'),('necklace','necklace'),('bag','bag|backpack'),('belt','belt')]
for s in PO:
    r=PO[s]; o=OUT.get(s); mk=r['model_key']; ids=[]; worn_=[]
    base=dict(outfit='%08x'%s,wardrobe=r['wardrobe'],look=r['look'],model_key=mk,wearer=r['model'] or r['label'],wearer_src='' if not (r['model'] or r['label']) else 'model name' if r['model'] else 'catalogue label',sex=r['sex'],street_crowd=int(r['story_cast']=='0' and r['eligible']=='1'),story_cast=r['story_cast'])
    if o:
        sx,L,on,K,W,ask,wb,pr,un=o; base['sex']='FM'[sx-1]; ids=[i for i,_ in K if i in GT]; bd=[(i,w) for (i,_),w in zip(K,W) if i in G and 1<=(slot_of(i,w) or G[i][1])<=18]
    else: sx=0; bd=[]; wb=0
    sl={i:(slot_of(i,w) or G[i][1]) for i,w in bd}; part=lambda *q:[i for i,_ in bd if sl[i] in q]
    up,lo,fu,un_,ly,sw=part(1,2,3,14),part(4,5,6,11,15),part(7,13,17,16),part(8,9),part(10,18),part(12)
    vis=up+lo+fu+ly+sw or un_; g=[GT[i] for i in vis]
    fo=[int(x['formality']) for x in g if x['formality'] not in('',None)]; wa=[int(x['warmth']) for x in g if x['warmth'] not in('',None)]
    poor_=poor(r); grp_=group(r)
    me,mc,ms=r['means'],'',r['means_ev']
    if me and ms in('M','T'): mc,ms={'M':'0.95','T':'0.85'}[ms],{'M':'model name','T':'population tag'}[ms]
    elif mk in MI: m,c=MI[mk]; me,mc,ms=m,'%.2f'%min(.75,c),'inferred from clothes'
    else: me=ms=''
    if poor_: me='destitute' if r['means']=='destitute' else 'low'
    # world
    wi=CC(GT[i]['world'] for i in vis); unis=[w for w in wi if w.startswith('uniform')]; go=r['garment_occasion']
    if poor_: wo='street poor'
    elif go=='diving' or wi.get('diving'): wo='diving'
    elif r['person']=='medical' and r['occasion']=='patient' or r['occasion']=='patient': wo='patient'
    elif grp_ in('police','coast guard','fire service','military','prisoner','medical') and (r['uniform']=='1' or unis or go=='work'): wo='uniform:'+grp_
    elif r['uniform']=='1' or unis: wo='uniform:'+('security' if grp_=='security' else 'staff' if grp_ in('service worker','') else grp_)
    elif wi.get('costume') or r['occasion']=='costume': wo='costume'
    elif r['person']=='nudist' or r['occasion']=='nudist bathing': wo='nudist'
    elif r['person']=='stage dancer' or r['occasion']=='stage dancing': wo='stage'
    elif go=='swimming' or (not (up+lo+fu) and wi.get('swim')) : wo='swim'
    elif wi.get('sleep'): wo='sleep'
    elif not vis: wo='undressed'
    else: wo='ordinary'
    nb=sum(bool(wb&m) for _,m in ST[sx]) if sx else ''
    a,b=level(sx,wb) if sx else ('','')
    cols=[x['colour'] for x in g if x['colour']]; tn=CC(x['tone'] for x in g if x['tone'])
    acc={n:' '.join(sorted({re.sub(r'_.*','',GT[i]['model']) or GT[i]['type'] for i in ids if not GT[i]['is_body_garment'] and re.search(p,(GT[i]['model'] or GT[i]['type']))})) for n,p in ACC}
    occ=r['occasion'] or r['garment_occasion']; oev=r['occasion_ev'] or r['garment_occasion_ev']
    x=dict(base,person=r['person'],person_group=grp_,person_src=r['person_ev'],job=r['job'],place=r['place'],place_src=r['place_ev'],occasion=occ,occasion_src=oev,garment_occasion=go,means=me,means_conf=mc,means_src=ms,means_game_label=OD[s]['class'],age=r['age'],age_src=r['age_ev'],
     condition=r['condition'],wear_a_max=r['wear_a_max'],wear_b_max=r['wear_b_max'],grime=r['grime'],season=r['season'],time=r['time'],time_src=r['time_ev'],world=wo,poor=int(poor_),
     formality='%.1f'%(sum(fo)/len(fo)) if fo else '',warmth='%.1f'%(sum(wa)/len(wa)) if wa else '',colours=' '.join(cols),vivid=sum(1 for x in g if x['tone']=='vivid'),tone=tn.most_common(1)[0][0] if tn else '',patterned=sum(1 for x in g if x['pattern'] not in('','plain')),fabrics=' '.join(dict.fromkeys(x['fabric'] for x in g if x['fabric'])),fits=' '.join(dict.fromkeys(x['fit'] for x in g if x['fit'])),disheveled=r['disheveled_pieces'],
     structure='+'.join(n for n,l in(('top',up),('bottom',lo),('full',fu),('layer',ly),('swimsuit',sw),('bra',part(8)),('briefs',part(9))) if l),kinds=' '.join(dict.fromkeys(x['kind'].replace(' ','_') for x in g if x['kind'])),types=' '.join(x['type'] for x in g if x['type']),
     top=' '.join('%08x'%i for i in up),bottom=' '.join('%08x'%i for i in lo),full=' '.join('%08x'%i for i in fu+sw),under=' '.join('%08x'%i for i in un_),layer=' '.join('%08x'%i for i in ly),**acc,
     shown_bits='%x'%wb if sx else '',level_upper=a,level_lower=b,settings_blocked=nb,unmeasured=o[8] if o else '',game_labels=r['game_outfit_tags'],population_tags=r['population_tags'],sunburn=r['sunburn'])
    F=('person','place','occasion','means','age','condition','season','time','formality','colours'); x['known_story_fields']=sum(x[f] not in('',None) for f in F); res.append(x); OT[s]=x
cw=csv.DictWriter(open(O+'outfits.csv','w',newline='',encoding='utf-8'),list(res[0])); cw.writeheader(); cw.writerows(res); pickle.dump(OT,open(O+'ot.pkl','wb'))
st=[x for x in res if x['street_crowd']]; print(len(res),'street crowd',len(st)); k=lambda X,f:100*sum(x[f] not in('',None) for x in X)/len(X)
for f in res[0]: print('%-18s all %5.1f street %5.1f'%(f,k(res,f),k(st,f)),CC(str(x[f]) for x in res).most_common(16 if f in('world','person_group') else 7) if len({str(x[f]) for x in res})<260 else '')
n=[x['settings_blocked'] for x in res if x['settings_blocked']!='']; print('outfits some setting blocks',sum(v>0 for v in n),'outfit x setting pairs',sum(n),'of',20*len(n))
print('five story fields known',sum(all(x[f] for f in('person','occasion','means','age','condition')) for x in res),'street',sum(all(x[f] for f in('person','occasion','means','age','condition')) for x in st))
