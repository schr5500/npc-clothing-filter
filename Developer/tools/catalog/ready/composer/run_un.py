import sys; sys.path.insert(0,"C:/NPC-Work/tags/fix")
from guard import *; load_extra()
OUT=pickle.load(open(O+'out0.pkl','rb')); c=CC(); S=CC()
for q in '012':
    RD=pickle.load(open(O+'ready_%s.pkl'%q,'rb'))
    for s in RD:
        un0=OUT[s][8]
        if un0: S['outfits with an unmeasured piece as worn']+=1; S['their cells']+=len(RD[s]); c[tuple('%08x %s'%(x[0] if isinstance(x,tuple) else x,GT.get(x[0] if isinstance(x,tuple) else x,{}).get('type')) for x in (un0 if hasattr(un0,'__iter__') else [un0]))]+=1
print(S,c.most_common(8))
