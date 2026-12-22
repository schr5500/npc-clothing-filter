import sys; sys.path.insert(0,"C:/NPC-Work/tags/fix")
from guard import *; import os
R=list(csv.DictReader(open(O+'outfits.csv',encoding='utf-8'))); ch=0
for r in R:
    w=OT[int(r['outfit'],16)]['world']; ch+=r['world']!=w; r['world']=w
with open(O+'outfits.csv','w',newline='',encoding='utf-8') as f: cw=csv.DictWriter(f,list(R[0])); cw.writeheader(); cw.writerows(R)
pickle.dump(OT,open(O+'ot.pkl','wb')); print('worlds changed',ch,CC(r['world'] for r in R).most_common(12))
OUT=pickle.load(open(O+'out0.pkl','rb')); drop=0; n=ent=0; cnt=CC(); cells=0; none=0; nout=set(); st=CC()
f=open(O+'ready.csv','w',newline='',encoding='utf-8'); cw=csv.writer(f); cw.writerow(['outfit','sex','upper_allowed','lower_allowed','substitutes','rank','how','items','ways','taken_off','score','story_distance','guard'])
rows=0; size=0
for q in '012':
    p=O+'ready_%s.pkl'%q; RD=pickle.load(open(p,'rb'))
    for s,v in RD.items():
        if OUT[s][8]:
            for k in v:
                if v[k][0]: v[k]=([],v[k][1],v[k][2]); drop+=1
        seen={}
        for (t,b),(g,_,_) in sorted(v.items()):
            cells+=1; cnt[min(len(g),24)]+=1; none+=not g
            if not g: nout.add(s); st[OT[s]['street_crowd']]+=1
            for j,e in enumerate(g):
                seen.setdefault((e[0],e[1],e[2]),0)
                if j<4: cw.writerow(['%08x'%s,'FM'[OUT[s][0]-1],t,b,len(g),j+1,e[8],' '.join('%08x'%i for i in e[0]),' '.join('%08x'%i for i in e[1]),' '.join('%08x'%i for i in e[2]),e[4],e[5],e[7]]); rows+=1
        ent+=len(seen); size+=sum(2+3*len(k[0])+2+2 for k in seen)+sum(2*len(g) for g,_,_ in v.values())
    pickle.dump(RD,open(p,'wb'))
f.close()
print('dropped for unmeasured own piece',drop,'cells',cells,'none',none,'outfits',len(nout),'street cells',st,'full 24',cnt[24]/cells,'>=8',1-sum(cnt[i] for i in range(8))/cells,'distinct entries',ent,'rows',rows,'csv MB',os.path.getsize(O+'ready.csv')/1e6,'packed estimate MB',size/1e6)
