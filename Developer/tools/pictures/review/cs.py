import json,sys; from sheet import *
L=json.load(open('cand.json')); M=[(p,'%d %s'%(i,','.join(x.split('<')[0] for x in w)[:28])) for i,(p,w) in enumerate(L)]
for s in range(0,len(M),20): sheet(M[s:s+20],'c%02d.jpg'%(s//20),5,4,400,300)
