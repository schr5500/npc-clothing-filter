import sys; sys.path.insert(0,"C:/NPC-Work/tags/fix")
from guard import *; import glob
RD={}
for f in glob.glob(O+'ready_*.pkl'): RD.update(pickle.load(open(f,'rb')))
a=CC();b=CC();rf=CC();S=set();gd=CC();how=CC();lw=CC();lost=CC();cell=CC();tot=CC()
for s,v in RD.items():
    for c,(g,t,r) in v.items():
        tot[c]+=1
        if len(g)<8: lw[OT[s]['world']]+=1
        if not g: a[OT[s]['world'],OT[s]['street_crowd']]+=1; S.add(s); rf.update(r); b[OT[s]['wardrobe']]+=1; cell[c]+=1
        else:
            gd[g[0][7]]+=1; how[g[0][8]]+=1; lost[g[0][6]]+=1
print('none',sum(a.values()),'outfits',len(S),a.most_common(12)); print(rf); print(len(b),b.most_common(8)); print(cell.most_common(8)); print('under 8',lw.most_common(10)); print('first guard',gd,'how',how,'lost',lost.most_common(5)); print('MB',sum(__import__('os').path.getsize(f) for f in glob.glob(O+'ready_*.pkl'))/1e6)
v=[c for v in RD.values() for c in v.values()][5]; print(v[0][0])
