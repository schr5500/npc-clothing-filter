"""What may never be given, whatever the score (kept in their world). guard(o,i,own) -> 0 ok, 1 only for want of anything better, 2 never.
own: evidence of the outfit's own wardrobe is left out when calibrating."""
import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
from eng import *
GT,PERC,MEMB=pickle.load(open(O+'gt.pkl','rb')); OT=pickle.load(open(O+'ot.pkl','rb'))
UNG={'police','security','coast guard','fire service','military','medical','prisoner','service worker',''}
WATER=('beach','water, boat or marina','yacht','beach club','fishing water','oceanarium','hotel')
for x in OT.values():
    x['_hi']=any(GT[int(h,16)]['designer_class']=='high' for f in('top','bottom','full','layer') for h in x[f].split() if int(h,16) in GT)
    w=x['world']
    if w.startswith('uniform:') and x['person_group'] not in UNG: x['world']='swim' if x['garment_occasion']=='swimming' else 'ordinary'
num=lambda x,f,d: float(x[f]) if x.get(f) not in('',None) else d
def grp_ev(i,g,own=False):
    c=PERC.get(i,{}).get('group',{}).get(g,0); return c-(1 if own else 0)
def famof(w): return w.split(':')[-1]
PLAINK={'polo','t-shirt','work trousers','casual trousers','dress trousers','work shirt','dress shirt','casual shirt','track trousers','jeans','sport t-shirt','jacket','sweatshirt','blouse','pencil skirt','loose skirt','day dress'}
def guard(o,i,own=False):
    g=GT[i]; gw=g['world']; ow=o['world']; pg=o['person_group']; bad=0
    if gw.startswith('uniform'):
        if not ow.startswith('uniform'): return 2
        e=grp_ev(i,pg,own) if pg else 0; j=PERC.get(i,{}).get('job',{}).get(o['job'],0)-(1 if own else 0) if o['job'] else 0
        if pg in('police','fire service','military','prisoner','medical','coast guard','security'): return 0 if e>0 else 1 if famof(gw)==pg else 2
        # staff: the same job first, other staff's work clothes only for want of better, never a police or medical uniform
        if j>0: return 0
        return 1 if famof(gw) in('staff','unknown') else 2
    if gw in('costume','diving','sleep'): 
        if gw!=ow and not(gw=='sleep' and ow in('street poor','patient')) : return 2
    if gw=='underwear' and ow not in('stage','nudist','undressed','underwear','sleep','patient'): return 2
    if gw=='swim' and not(ow in('swim','nudist','diving','stage') or o['place'] in WATER or 'beach' in o['occasion'] or 'swim' in o['occasion'] or o['garment_occasion']=='swimming' or o['person_group'] in('sugarbaby','tourist') or 'party' in o['occasion'] and o['season']=='hot'): bad=1
    if ow.startswith('uniform'):
        # plain clothes on somebody in uniform: only staff, and only plain ones
        if pg in('police','fire service','military','prisoner','medical','coast guard','security'):
            if grp_ev(i,pg,own)<=0: return 2 if g['colour_family'] not in('neutral dark','neutral light') or g['pattern'] not in('','plain') or g['kind'] not in PLAINK else 1
        elif grp_ev(i,pg or 'service worker',own)<=0 and (g['tone']=='vivid' and o['vivid']==0 or g['kind'] not in PLAINK or g['occasion'] in('party','evening','swim')): bad=max(bad,1)
    if g['designer_class']=='high' and o['means_game_label']=='low' and not o.get('_hi'): return 2
    if g['condition']=='neat' and o['condition'] in('well worn','dirty and worn') and o['garment_occasion']!='business or formal': bad=1
    if o['world']=='stage' and g['occasion'] in('street','workwear') and g['kind'] in('sweatshirt','track trousers','casual trousers','work trousers','jacket'): bad=1
    if o['poor']:
        p=g['poor_ok']
        if p=='worn_by_poor' and own and g['worn_by_poor']<=1: p='plain_low' if g['designer_class']!='high' and g['condition']!='neat' else 'no'
        if p=='no': return 2
        if p=='plain_low': bad=1
    else:
        if (o['means']=='high' and num(o,'means_conf',0)>=.75 or o['means_game_label']=='high'):
            if g['condition'] in('unkempt','worn','ripped') : return 2 if o['condition'] in('clean','') else max(bad,1)
            if g['means']=='low' and num(g,'means_conf',0)>=.7: bad=1
        if o['means'] in('low',) and num(o,'means_conf',0)>=.7 and g['means']=='high' and num(g,'means_conf',0)>=.6 and g['designer_class']=='high': return 2
        if g['condition'] in('unkempt','ripped','worn') and o['garment_occasion']=='business or formal': return 2
    if o['garment_occasion']=='business or formal' and g['occasion'] in('swim','sport','party','costume'): return 2
    if g['occasion'] in('party','evening') and o['age']=='old' and not PERC.get(i,{}).get('age',{}).get('old',0)-(1 if own else 0)>0: bad=max(bad,1)
    return bad
if __name__=='__main__':
    c=CC(); w=collections.defaultdict(CC); ex=collections.defaultdict(list)
    for s,o in OT.items():
        if o['settings_blocked']=='' : continue
        for f in('top','bottom','full'):
            for h in o[f].split():
                i=int(h,16); r=guard(o,i,True); st=o['street_crowd']; c[st,r]+=1; w[o['world'] if st else 'story'][r]+=1
                if r==2 and st: ex[o['world']].append((h,GT[i]['type'],GT[i]['world'],GT[i]['poor_ok'],GT[i]['condition'],o['person'],o['garment_occasion'],o['means']))
    for st in(1,0): n=sum(c[st,r] for r in range(3)); print('street' if st else 'story',n,'ok %.1f second %.1f refused %.1f'%tuple(100*c[st,r]/n for r in range(3)))
    for k,v in sorted(w.items(),key=lambda t:-sum(t[1].values())): n=sum(v.values()); print('  %-24s %6d refused %5.1f%% second %5.1f%%'%(k,n,100*v[2]/n,100*v[1]/n), CC(e[1]+'/'+e[2] for e in ex[k]).most_common(5) if v[2]/n>.03 else '')
