"""garments.csv, outfits.csv, fields.csv: the merged tag tables. python -I merge.py"""
import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
from eng import *; import math
load_extra(); dd=collections.defaultdict
rows=lambda f:list(csv.DictReader(open(f,encoding='utf-8-sig')))
LK={int(r['item'],16):r for r in rows(T+'looks/garments.csv')}; ND={int(r['item'],16):r for r in rows(T+'names/garments_decoded.csv')}
WB={int(r['garment'],16):r for r in rows(T+'people/garments_worn_by.csv')}; CX={int(r['item'],16):r for r in rows(A+'Catalog/contexts-v1.csv')}
OD={int(r['set'],16):r for r in rows(T+'names/outfits_decoded.csv')}; PO={int(r['outfit'],16):r for r in rows(T+'people/outfits.csv')}
OUT=pickle.load(open(O+'out0.pkl','rb')); I,wear,people,SX=pickle.load(open(T+'grammar/feat.pkl','rb')); FM=CC(g[9] for g in G.values())
POOR={'homeless','addict','unstable street person'}
def poor(r): return r['person'] in POOR and r['means'] in('destitute','','low','low to middle') or r['means']=='destitute'
def group(r):
    p=r['person']
    if p.startswith('gang') or p in('mafia','criminal'): return 'gang'
    if p in('police','police tactical unit','security','coast guard','fire service','military','medical','prisoner'): return {'police tactical unit':'police'}.get(p,p)
    if p in POOR: return 'street poor'
    return p
MV={'destitute':-2,'low':-1,'middle':0,'middle to high':.7,'high':1.5}
# ---- who wears each garment, by distinct model (a wardrobe of 40 outfits must not count 40 times)
UP=LV[1]; per=dd(lambda:dd(set)); mm={}
members={}
for s,(sx,L,on,K,W,ask,wb,pr,un) in OUT.items():
    r=PO[s]; ids=[i for i,_ in K]; members[s]=ids; mk=r['model_key']
    if not mk: continue
    ex=r['means'] if r['means_ev'] in('M','T') else ''
    for i in set(ids):
        for f,v in(('group',group(r)),('place',r['place']),('occ',r['occasion'] if r['occasion_ev'] in('M','T','L') else ''),('means',ex),('age',r['age']),('time',r['time']),('street','street' if r['story_cast']=='0' else 'story'),('job',r['job']),('uni',r['uniform'])):
            if v: per[i][f].add((v,mk))
        per[i]['all'].add(mk)
        if poor(r): per[i]['poor'].add(mk)
cnt=lambda i,f:CC(v for v,_ in per[i][f]) if i in per else CC()
model_of=lambda i:(LK.get(i,{}).get('model') or ND.get(i,{}).get('file') or '').replace('invisible_','')
mbase=lambda i:re.sub(r'^(player_story000_\d\d_|cs_[a-z]+_)','',model_of(i))
MM=dd(CC); MA=dd(set)
for i in per:
    f=mbase(i)
    for v,mk in per[i]['means']: MA[f].add((v,mk))
NEUT={'black','white','grey','navy','khaki','beige','cream','brown','dark_blue','silver','heather_grey','tan','light_grey','dark_grey','charcoal'}
fam=lambda c:'' if not c else 'neutral dark' if c in('black','navy','dark_blue','dark_grey','charcoal','brown') else 'neutral light' if c in NEUT else 'warm' if c in('red','orange','yellow','pink','maroon','gold') else 'cool' if c in('blue','green','purple','teal','olive','light_blue','turquoise') else 'other'
UNIT=re.compile('shirtduty|pantsduty|shirttactical|pantstactical|armor|scrubs|turnout|hivis|boilersuit|flightsuit|coatmedical|firefight|pantswork$')
POORSTY=('unkempt','worn','ripped','distressed')
def wtag(i):
    """world a garment belongs to: clothes of their own are given only inside it"""
    c=CX.get(i,{}); l=LK.get(i,{}); t=l.get('type',''); st=c.get('setting','')
    if 'scuba' in t or 'wetsuit' in t: return 'diving'
    if st=='costume' or l.get('occasion')=='costume': return 'costume'
    if st=='sleep' or 'pajama' in t or 'pyjama' in t: return 'sleep'
    if UNIT.search(t) or l.get('occasion')=='uniform_work' or st=='work' and t not in('pantscargo','shortscargo','tshirtpolo'):
        g=cnt(i,'group'); g.pop('',0); return 'uniform:'+(g.most_common(1)[0][0].replace('service worker','staff') if g else 'unknown')
    if st=='underwear' or l.get('occasion')=='intimate_home': return 'underwear'
    if st=='beach' and c.get('kind') in('bra','briefs','swimsuit','swim shorts'): return 'swim'
    return 'ordinary'
SHELF=set(DONOR); gr=[]; GT={}
sh=lambda c,n=5:' '.join('%s:%d'%(k.replace(' ','_'),v) for k,v in c.most_common(n))
ROLE={1:'top',2:'top',3:'top',4:'bottom',5:'bottom',6:'bottom',11:'bottom',7:'dress or full',13:'suit or overalls',8:'bra',9:'briefs',10:'layer',18:'layer',12:'swimsuit',14:'base top',15:'base bottom',16:'lingerie',17:'full'}
for i in sorted(set(LK)|set(ND)):
    l=LK.get(i,{}); n=ND.get(i,{}); g=G.get(i); c=CX.get(i,{}); al=len(per[i]['all']) if i in per else 0; nout=int(WB[i]['outfits']) if i in WB else 0
    body=i in G; flags=set(n.get('flags','').split('|'))-{''}; sexc=g[0] if g else 0
    way=DONOR[i][0] if i in DONOR else COMMON; wn=worn(i,way) if g else None
    lu=ll=''; cover=''; exps=[]
    if g and wn and wn[2] is not None and sexc in(1,2):
        lu,ll=level(sexc,wn[4]); exps=list(wn[5])
        sl=wn[0]
        if sl in(1,2,3,8,14): ll=''
        elif sl in(4,5,6,9,11,15): lu=''
        elif sl in(10,18,0): lu=ll=''
    # means of the garment
    ms=cnt(i,'means'); mf=CC(v for v,_ in MA[mbase(i)]) if mbase(i) else CC(); cl=n.get('class','')
    ev=[]; 
    if ms: ev.append((sum(MV[k]*v for k,v in ms.items() if k in MV),sum(v for k,v in ms.items() if k in MV),1.0))
    if mf: ev.append((sum(MV[k]*v for k,v in mf.items() if k in MV),sum(v for k,v in mf.items() if k in MV),.35))
    num=sum(a*w for a,b,w in ev); den=sum(b*w for a,b,w in ev)
    pri={'low':-.35,'high':1.1}.get(cl,0); pw=1.5 if cl else .7
    fo=int(l['formality']) if l.get('formality') else None
    score=(num+pri*pw)/(den+pw) if (den or cl) else None
    cond=l.get('condition') or ('unkempt' if n.get('disheveled_file')=='1' else '')
    if score is None: ml,mc,msr='','',''
    else:
        if cl=='high' and score>-.2: ml='high'
        elif score>=.75: ml='high'
        elif score<=-.6 or cond in('unkempt','worn','ripped') and cl!='high' and score<0: ml='low'
        else: ml='middle'
        mc='%.2f'%min(.95,.35+.12*min(4,den)+(.2 if cl else 0)); msr='+'.join(x for x,y in(('wearers',bool(ms)),('model_wearers',bool(mf)),('designer_class',bool(cl)),('condition',cond in POORSTY)) if y)
    # may a destitute person wear it
    dst=len(per[i]['poor']) if i in per else 0; w=wtag(i) if body else ''
    hi=ms.get('high',0)
    if not body: pk=''
    elif dst: pk='worn_by_poor'
    elif cl=='high' or cond=='neat' or w!='ordinary' and w!='swim' or l.get('occasion') in('party','evening','business','smart_casual','costume','uniform_work') or (fo or 0)>2 or ml=='high': pk='no'
    elif cond in('unkempt','worn','ripped'): pk='fits'
    elif cl=='low' and ml!='high' and not hi and l.get('type','') and l.get('tone')!='vivid' : pk='plain_low'
    else: pk='no'
    col=l.get('colour') or n.get('colour','')
    x=dict(item='%08x'%i,role=ROLE.get(g[1],'other') if g else {'head':'head','footwear':'shoes'}.get(n.get('region',''),'accessory'),is_body_garment=int(body),sex={1:'F',2:'M'}.get(sexc,l.get('sex','')),slot=g[1] if g else '',child=l.get('child','0'),
     model=mbase(i),family=g[9] if g else '',can_be_given=int(i in SHELF and bool(wn) and wn[2] is not None and not wn[1]&(SHEER|PROXY) and i not in CHILD) if body else 0,way='%08x'%way if body else '',owner_set='%08x'%DONOR[i][1] if i in DONOR else '',
     level_upper=lu,level_lower=ll,exposure='/'.join(map(str,exps)),exposed_bits='%x'%wn[4] if wn else '',exposure_src='' if not wn else 'measured' if wn[2] is not None and not wn[1]&PROXY else 'estimated' if wn[1]&PROXY else 'unknown',sheer=int(bool(wn and wn[1]&SHEER)) if body else '',open_front=int(bool(wn and wn[1]&OPEN)) if body else '',designer_coverage=' '.join(sorted(f for f in flags if f.startswith(('covered_','exposed_')))),
     type=l.get('type') or n.get('style',''),kind=c.get('kind',''),style=l.get('style') or n.get('style',''),substyle=n.get('substyle',''),fit=l.get('fit',''),waist=l.get('waist',''),length=l.get('length',''),sleeve=l.get('sleeve',''),neckline=l.get('neckline',''),worn_as=l.get('worn_as',''),layer=l.get('layer') or n.get('layer',''),
     colour=col,colour_conf=l.get('colour_conf') or ('1.0' if n.get('colour') else ''),colour_family=fam(col),hex=l.get('hex',''),colour2=l.get('colour2') or n.get('second_colour',''),tone=l.get('tone') or {'dark_colored':'dark','light_colored':'light','bright_colored':'vivid'}.get(n.get('tone',''),''),
     pattern=l.get('pattern') or n.get('design',''),pattern_known=int(l.get('pattern_src','') not in('','no_marker')) if l else int(bool(n.get('design'))),print_design=l.get('print_design',''),
     fabric=l.get('fabric') or (n.get('fabric','') if n.get('fabric') else ''),fabric_conf=l.get('fabric_conf',''),warmth=l.get('warmth',''),season=l.get('season',''),
     setting=c.get('setting',''),settings=c.get('suits',''),occasion=l.get('occasion',''),formality=l.get('formality',''),world=w,
     designer_class=cl,means=ml,means_conf=mc,means_src=msr,means_score='' if score is None else '%.2f'%score,poor_ok=pk,
     condition=cond,condition_src=l.get('condition_src',''),wear_share=WB[i]['wear_a_share'] if i in WB else '',
     oddness=' '.join(sorted(flags&{'weird_item','weird_hair','sexy_item','camouflage','body_armor','life_vest','scuba_gear','active_wear'})),
     worn_outfits=nout,worn_models=al,wearers=sh(cnt(i,'group')),places=sh(cnt(i,'place')),occasions_worn=sh(cnt(i,'occ')),ages=sh(cnt(i,'age')),times=sh(cnt(i,'time')),jobs=sh(cnt(i,'job'),4),worn_by_poor=dst,worn_by_high=hi)
    GT[i]=x; gr.append(x)
cw=csv.DictWriter(open(O+'garments.csv','w',newline='',encoding='utf-8'),list(gr[0])); cw.writeheader(); cw.writerows(gr)
pickle.dump((GT,{i:{f:CC(v for v,_ in per[i][f]) for f in per[i] if f not in('all','poor')} for i in per},members),open(O+'gt.pkl','wb'))
b=[x for x in gr if x['is_body_garment'] and x['child']!='1' and int(x['item'],16) in P]; bw=[x for x in b if x['worn_models']]; ac=[x for x in gr if not x['is_body_garment']]
print('rows',len(gr),'body adult',len(b),'worn',len(bw),'accessories',len(ac),'can be given',CC((x['sex'],x['role']) for x in b if x['can_be_given']))
for f in gr[0]:
    if f in('item','role','is_body_garment'): continue
    k=lambda X:100*sum(x[f] not in('',None) for x in X)/max(1,len(X)); print('%-18s body %5.1f worn %5.1f acc %5.1f'%(f,k(b),k(bw),k(ac)), CC(str(x[f]) for x in bw).most_common(6) if len(set(str(x[f]) for x in bw))<300 else '')
