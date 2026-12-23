import pickle,collections,glob
T=pickle.load(open('tags.pkl','rb')); O=[]
for f in glob.glob('a_*.pkl'): O+=pickle.load(open(f,'rb'))
pickle.dump(O,open('areas.pkl','wb')); V=lambda h:T[h][1]
import numpy as np
print(len(O)); 
h=collections.Counter((int(max(o[3][0],o[4][0])*10),) for o in O); print('largest covered part',sorted(h.items()))
whole=[o for o in O if min(o[3][0],o[4][0])>.8]; inn=[o for o in O if max(o[3][0],o[4][0])>.8 and min(o[3][0],o[4][0])<=.8]; part=[o for o in O if .1<max(o[3][0],o[4][0])<=.8]
for n,q in(('whole',whole),('inside',inn),('part',part)): print(n,len(q),'untagged/tagged',sum((V(o[0])==0)!=(V(o[1])==0) for o in q),'both, differ',sum(bool(V(o[0]) and V(o[1]) and V(o[0])!=V(o[1])) for o in q))
K='bdc60c14feef7808 c4527caaccde6f26 b417492aff689e6e 145b4743112fe2e3 35033519fa27d12d'.split()
for o in O:
    if o[0] in K and o[1] in K: print(o[0][:6],o[1][:6],o[2],[round(x,2) for x in o[3]],[round(x,2) for x in o[4]])
