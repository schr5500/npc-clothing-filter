from guard import *; import glob,random
OUT=pickle.load(open(O+'out0.pkl','rb')); RD={}
for f in glob.glob(O+'ready_*.pkl'): RD.update(pickle.load(open(f,'rb')))
nm=lambda i:' '.join(x for x in(GT[i]['colour'],GT[i]['type'],'(worn look)' if GT[i]['condition'] in('unkempt','worn','ripped') else '') if x)
W=lambda *k:(lambda o:all(f(o) for f in k)); lv=lambda u,l:(lambda o:o['level_upper']==u and o['level_lower']==l); sx=lambda s:(lambda o:o['sex']==s); pr=lambda *p:(lambda o:o['person'] in p)
PICK=[('homeless man',W(pr('homeless'),sx('M'),lambda o:o['level_lower']>=1 and o['top'] and o['disheveled']!='0'),(0,0)),('homeless woman',W(pr('homeless'),sx('F'),lambda o:o['top'] and o['level_upper']>=2),(1,0)),('beach woman, bikini',W(sx('F'),lambda o:o['world']=='swim' and o['structure']=='bra+briefs' and o['place']=='beach'),(2,2)),('beach man, swim shorts',W(sx('M'),lambda o:o['world']=='swim' and o['place']=='beach' and o['structure']=='bottom'),(2,1)),
('nightlife, short dress',W(pr('clubber'),sx('F'),lambda o:o['full'] and o['structure'].startswith('full') and o['level_lower']>=2),(2,1)),('nightlife man',W(pr('clubber'),sx('M'),lambda o:o['top'] and o['level_upper']==1),(0,0)),('office woman',W(pr('office worker'),sx('F'),lambda o:o['top'] and o['settings_blocked'] and o['level_lower']>=1),(1,0)),('gym woman',W(pr('fitness crowd'),sx('F'),lambda o:o['level_upper'] in(3,4) and o['bottom']),(1,0)),
('police man',W(pr('police'),sx('M'),lambda o:o['world']=='uniform:police' and o['level_upper']==1),(0,0)),('elderly man',W(pr('retiree or senior'),sx('M'),lambda o:o['world']=='ordinary' and o['top'] and o['level_lower']>=1),(0,0)),('tourist woman',W(pr('tourist'),sx('F'),lambda o:o['world']=='ordinary' and o['top'] and o['bottom'] and o['level_lower']>=2),(1,0)),('trailer park woman',W(sx('F'),lambda o:o['place']=='trailer park' and o['top'] and o['bottom'] and o['level_upper']>=2),(1,1))]
UL=['elbows covered','bare elbows','bare shoulders','bare stomach','bra or bare chest']; LL=['knees covered','bare knees','bare thighs','swim briefs']
random.seed(11); rows=[]
for n,f,c in PICK:
    l=[s for s in RD if OT[s]['street_crowd'] and f(OT[s]) and c in RD[s] and len({GT[e[0][0]]['model'] for e in RD[s][c][0]})>=3]
    if not l: print(n,'none',c); continue
    s=random.choice(l); o=OT[s]; ids=[i for i in MEMB[s] if i in GT and GT[i]['is_body_garment']]; got=[]; seen=set()
    for e in RD[s][c][0]:
        k=tuple(GT[i]['model'] for i in e[0])
        if k[0] in {x[0] for x in seen}: continue
        seen.add(k); got.append(e)
        if len(got)==3: break
    print('##',n,'%08x'%s,o['wearer'],'|',o['person'],'/',o['place'] or 'place unknown','/',o['occasion'],'/',o['means'],o['means_conf'],'/',o['age'],'/',o['condition'],'/ formality',o['formality'],'| allowed:',UL[c[0]],'+',LL[c[1]]); print('   wears:',', '.join('%s %08x'%(nm(i),i) for i in ids),'+',o['shoes'],o['hat'])
    r=dict(example=n,outfit='%08x'%s,wearer=o['wearer'],person=o['person'],place=o['place'],occasion=o['occasion'],means=o['means'],means_conf=o['means_conf'],age=o['age'],condition=o['condition'],world=o['world'],wears=', '.join('%s %08x'%(nm(i),i) for i in ids),allowed=UL[c[0]]+' + '+LL[c[1]])
    for j,e in enumerate(got):
        why=[]
        for i in e[0]:
            g=GT[i]; pg=PERC.get(i,{}).get('group',{}); off=[x for x in e[2] if x in G]
            z=next((x for x in off if GT[x]['role'][:3]==g['role'][:3]),off[0] if off else None); w=[]
            if z: w+=['same '+k for k in('kind','colour','fabric') if GT[z][k] and GT[z][k]==g[k]]
            if pg.get(o['person_group']): w.append('worn by %d %s models'%(pg[o['person_group']],o['person_group']))
            if o['poor']: w.append('poor: '+g['poor_ok'])
            w.append('%s, formality %s'%(g['setting'],g['formality'])); why.append(' ; '.join(w))
        t='%s: %s'%(e[8],' + '.join('%s %08x'%(nm(i),i) for i in e[0])); r['substitute_%d'%(j+1)]=t; r['why_%d'%(j+1)]=' || '.join(why)+' ; distance %.1f'%e[5]; print('   %d.'%(j+1),t,'|',r['why_%d'%(j+1)],'| score',e[4])
    rows.append(r)
w=csv.DictWriter(open(O+'examples.csv','w',newline='',encoding='utf-8'),list(rows[0])); w.writeheader(); w.writerows(rows)
