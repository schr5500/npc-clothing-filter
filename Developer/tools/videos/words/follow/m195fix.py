"""m195fix.py : a blurred caption in the side panel, followed by eye. adds to r_m195.json (picture 960 x 540)"""
import json,numpy as np
r=json.load(open('old_m195.json')); K=[340,342,345,348,351,354,357,360,363,366,369,373,377]
cy=np.interp(range(340,378),K,[102,98,94,89,82,78,71,52,48,40,24,10,2]); x0=np.interp(range(340,378),K,[222,226,236,242,248,252,256,264,268,276,282,290,296])
for i,g in enumerate(range(340,378)):
    B=r['f'].setdefault(str(g),[]); y=cy[i]; B.append([1,(1520+x0[i])/2,max(0,y-28)/2,(1520+x0[i]+108)/2,(y+26)/2])
    if 343<=g<=365: B.append([1,(1520+np.interp(g,[343,365],[52,74]))/2,np.interp(g,[343,348,360,365],[206,200,182,172])/2,(1520+np.interp(g,[343,365],[116,138]))/2,np.interp(g,[343,348,360,365],[234,228,208,198])/2])
json.dump(r,open('r_m195.json','w'))
