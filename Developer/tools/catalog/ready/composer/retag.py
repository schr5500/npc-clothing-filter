"""tag corrections after the costume critic (40 outfits judged by hand)"""
import pickle,collections
O='C:/NPC-Work/tags/fix/'; D=O.replace('/fix/','/define/')
GT,PERC,MEMB=pickle.load(open(D+'gt.pkl','rb')); OT=pickle.load(open(D+'ot.pkl','rb')); c=collections.Counter()
for i,x in GT.items():
    if x['role']=='base top' or x['type'].startswith('basetop'):
        if x['kind']=='sport t-shirt': c['base top']+=1; x['kind']='base top'
        if x['occasion']=='sport' and 'sexy' in (x['designer_class'] or '')+(x['substyle'] or '')+(x['style'] or ''): x['occasion']='party'; c['base top party']+=1
    if x['type'].startswith('skirtpencil') and x['fabric'] in('jersey','cotton_jersey','knit','swim_stretch','spandex') and x['length'] in('short','mini','thigh',''): x['occasion']='street'; x['formality']='2'; x['condition']='ordinary' if x['condition']=='neat' else x['condition']; x['kind']='loose skirt'; c['jersey skirt']+=1
    if x['condition']=='neat' and x['designer_class']=='low': x['condition']='ordinary'; c['neat low']+=1
for s,o in OT.items():
    w=o['wearer'].lower(); lab=o['means_game_label']
    if 'shabby' in w and not o['poor']: o['poor']=1; o['means']='low'; o['world']='street poor'; c['shabby']+=1
    if o['means']=='high' and o['means_src']!='model name' and (lab=='low' or o['person_group'] in('service worker','police','security','fire service','medical','coast guard','military','prisoner') and lab!='high'): o['means']='middle'; o['means_conf']='0.5'; c['not rich: '+(o['person_group'] or '-')]+=1
    if any(k in w for k in('tennis','golfer_','activewear','jogger','gym','fitness')) and o['garment_occasion'] in('everyday','') and o['occasion']=='sport': o['garment_occasion']='sport'; c['sport']+=1
print(c.most_common(30)); pickle.dump((GT,PERC,MEMB),open(O+'gt.pkl','wb')); pickle.dump(OT,open(O+'ot.pkl','wb'))
